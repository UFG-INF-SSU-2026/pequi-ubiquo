import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import uuid4

import psycopg
from cryptography.hazmat.primitives import hashes
from psycopg.rows import dict_row

from tower_minutes.access import history_key
from tower_persistence.store import Store

from .credentials import fingerprint_key, pem


class Rejected(Exception):
    def __init__(self, status: int, code: str):
        super().__init__(code)
        self.status = status
        self.code = code


class Ingress:
    def __init__(self, dsn, secret, authority, sync_broker, amqps_uri, *, multichannel=False, capture_block_seconds=6):
        if len(secret) < 32:
            raise ValueError("A chave do ingresso deve ter pelo menos 32 bytes")
        self.dsn = dsn
        self.secret = secret
        self.authority = authority
        self.sync_broker = sync_broker
        self.amqps_uri = amqps_uri
        self.multichannel = multichannel
        if not 1 <= capture_block_seconds <= 6:
            raise ValueError("TOWER_CAPTURE_BLOCK_SECONDS deve estar entre 1 e 6")
        self.capture_block_samples = 16_000 * capture_block_seconds

    def _connect(self):
        return psycopg.connect(self.dsn, row_factory=dict_row)

    def _digest(self, purpose, value):
        return hmac.digest(self.secret, (purpose + ":" + value).encode(), "sha256")

    def _join_key(self, room_id):
        return self._digest("join", room_id)[:16].hex()

    def new_pairing_code(self):
        code = f"{secrets.randbelow(1_000_000):06d}"
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO pairing_code (singleton, code_digest, expires_at)
                   VALUES (true, %s, clock_timestamp() + interval '5 minutes')
                   ON CONFLICT (singleton) DO UPDATE
                   SET code_digest = EXCLUDED.code_digest, expires_at = EXCLUDED.expires_at,
                       failures = 0, consumed_at = NULL""",
                (self._digest("pair", code),),
            )
            conn.execute("""UPDATE paired_coordinators SET revoked_at = clock_timestamp()
                            WHERE room_id IS NULL AND revoked_at IS NULL""")
        return code

    def redeem(self, code, profile, key):
        names = (profile.given_name, profile.family_name) if profile else (None, None)
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM pairing_code WHERE singleton FOR UPDATE").fetchone()
            now = datetime.now(timezone.utc)
            if not row or row["consumed_at"] or row["expires_at"] <= now:
                raise Rejected(403, "PAIRING_UNAVAILABLE")
            if row["failures"] >= 5:
                raise Rejected(429, "PAIRING_LOCKED")
            if hmac.compare_digest(row["code_digest"], self._digest("pair", code)):
                identifier = uuid4().hex
                cert = self.authority.issue("tower-https-" + identifier, key, now)
                conn.execute(
                    """INSERT INTO paired_coordinators
                       (coordinator_id, certificate_fingerprint, key_fingerprint, given_name, family_name, expires_at)
                       VALUES (%s, %s, %s, %s, %s, %s)""",
                    (identifier, cert.fingerprint(hashes.SHA256()).hex(), fingerprint_key(key),
                     *names, cert.not_valid_after_utc),
                )
                conn.execute("UPDATE pairing_code SET consumed_at = %s WHERE singleton", (now,))
                return {
                    "coordinator_id": identifier, "client_certificate_pem": pem(cert),
                    "certificate_chain_pem": self.authority.chain_pem(),
                    "expires_at": cert.not_valid_after_utc.isoformat(),
                }
            conn.execute("UPDATE pairing_code SET failures = failures + 1 WHERE singleton")
        raise Rejected(403, "PAIRING_UNAVAILABLE")

    @staticmethod
    def _request_fingerprint(profile, key_fingerprint, role, title=None, duration=None):
        names = [profile.given_name, profile.family_name] if profile else [None, None]
        values = [*names, key_fingerprint, role, title]
        if profile is None:
            values.append(duration)
        return sha256(json.dumps(values, ensure_ascii=False).encode()).hexdigest()

    def _enroll(self, conn, room, device, key, key_fingerprint, request_id, request_fingerprint, notice):
        now = datetime.now(timezone.utc)
        cert = self.authority.issue("tower-device-" + device, key, now)
        conn.execute(
            """INSERT INTO client_certificates
               (issuer_fingerprint, serial, device_id, fingerprint, valid_from, valid_until)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (self.authority.certificate.fingerprint(hashes.SHA256()).hex(), str(cert.serial_number),
             device, cert.fingerprint(hashes.SHA256()).hex(), cert.not_valid_before_utc, cert.not_valid_after_utc),
        )
        conn.execute(
            """INSERT INTO ingress_enrollments
               (room_id, device_id, key_fingerprint, request_id, request_fingerprint, certificate_pem,
                expires_at, capture_notice_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (room, device, key_fingerprint, request_id, request_fingerprint, pem(cert),
             cert.not_valid_after_utc, now if notice else None),
        )

    @staticmethod
    def _replay(conn, room_id, request_id, key_fingerprint, request_fingerprint):
        matches = conn.execute(
            """SELECT e.device_id, e.request_fingerprint, e.expires_at, d.revoked_at
               FROM ingress_enrollments e JOIN devices d USING (room_id, device_id)
               WHERE e.room_id = %s AND (e.request_id = %s OR e.key_fingerprint = %s)""",
            (room_id, request_id, key_fingerprint),
        ).fetchall()
        if not matches:
            return None
        if len(matches) != 1 or matches[0]["request_fingerprint"] != request_fingerprint:
            raise Rejected(409, "REQUEST_CONFLICT")
        entry = matches[0]
        if entry["revoked_at"] or entry["expires_at"] <= datetime.now(timezone.utc):
            raise Rejected(403, "DEVICE_UNAVAILABLE")
        return entry["device_id"]

    def create_room(self, certificate_fingerprint, request_id, profile, key, title=None, *, duration=None):
        if not certificate_fingerprint:
            raise Rejected(401, "PAIRING_REQUIRED")
        key_fingerprint = fingerprint_key(key)
        signature = self._request_fingerprint(profile, key_fingerprint, "COORDINATOR", title, duration)
        names = (profile.given_name, profile.family_name) if profile else (None, None)
        with self._connect() as conn:
            coordinator = conn.execute(
                """SELECT * FROM paired_coordinators
                   WHERE certificate_fingerprint = %s FOR UPDATE""", (certificate_fingerprint,),
            ).fetchone()
            now = datetime.now(timezone.utc)
            if (not coordinator or coordinator["revoked_at"] or coordinator["expires_at"] <= now
                    or coordinator["key_fingerprint"] != key_fingerprint
                    or (coordinator["given_name"], coordinator["family_name"]) !=
                    names):
                raise Rejected(403, "PAIRING_UNAVAILABLE")
            room_id = coordinator["room_id"]
            if room_id:
                device_id = self._replay(conn, room_id, request_id, key_fingerprint, signature)
                if not device_id:
                    raise Rejected(409, "ROOM_ALREADY_CREATED")
            else:
                room_id, participant_id, device_id = (uuid4().hex for _ in range(3))
                Store.insert_room(conn, room_id, participant_id, device_id, profile)
                conn.execute(
                    """INSERT INTO room_ingress (room_id, title, join_expires_at)
                       VALUES (%s, %s, %s)""", (room_id, title, now + timedelta(hours=12)),
                )
                self._enroll(conn, room_id, device_id, key, key_fingerprint, request_id, signature, True)
                if profile is None:
                    self._create_sensor_room(conn, room_id, device_id, duration)
                conn.execute("UPDATE paired_coordinators SET room_id = %s WHERE coordinator_id = %s",
                             (room_id, coordinator["coordinator_id"]))
            join_code = self._join_key(room_id) if profile else conn.execute(
                "SELECT join_code FROM sensor_rooms WHERE room_id=%s", (room_id,),
            ).fetchone()["join_code"]
        response = self._publish_authorization(room_id, device_id)
        response.update(join_key=join_code, history_key=history_key(self.secret, room_id),
                        state=response.pop("room_state"))
        return response

    def _create_sensor_room(self, conn, room_id, device_id, duration):
        for _ in range(32):
            code = f"{secrets.randbelow(1_000_000):06d}"
            inserted = conn.execute(
                """INSERT INTO sensor_rooms (room_id, host_device_id, join_code, duration_seconds, multichannel,
                                           capture_block_samples)
                   VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (join_code) DO NOTHING""",
                (room_id, device_id, code, duration, self.multichannel, self.capture_block_samples),
            )
            if inserted.rowcount:
                return
        raise Rejected(503, "CODE_UNAVAILABLE")

    def join_by_code(self, code, request_id, key):
        with self._connect() as conn:
            room = conn.execute("SELECT room_id FROM sensor_rooms WHERE join_code=%s", (code,)).fetchone()
        if room is None:
            raise Rejected(403, "JOIN_UNAVAILABLE")
        return self.join(room["room_id"], code, request_id, None, key)

    def join(self, room_id, join_key, request_id, profile, key):
        key_fingerprint = fingerprint_key(key)
        signature = self._request_fingerprint(profile, key_fingerprint, "PARTICIPANT")
        with self._connect() as conn:
            room = conn.execute(
                """SELECT r.state, i.join_expires_at, s.room_id IS NOT NULL AS sensor_room, s.join_code
                   FROM rooms r JOIN room_ingress i USING (room_id) LEFT JOIN sensor_rooms s USING (room_id)
                   WHERE r.room_id = %s FOR UPDATE OF r""", (room_id,),
            ).fetchone()
            states = {"WAITING", "ACTIVE", "PAUSED"} if profile is None else {"WAITING"}
            if (not room or room["sensor_room"] != (profile is None) or room["state"] not in states
                    or room["join_expires_at"] <= datetime.now(timezone.utc)):
                raise Rejected(403, "JOIN_UNAVAILABLE")
            expected = self._join_key(room_id) if profile else room["join_code"]
            if not expected or not hmac.compare_digest(join_key.encode(), expected.encode()):
                raise Rejected(403, "JOIN_UNAVAILABLE")
            device_id = self._replay(conn, room_id, request_id, key_fingerprint, signature)
            if not device_id:
                participant_id, device_id = uuid4().hex, uuid4().hex
                Store.insert_participant(conn, room_id, participant_id, device_id, profile)
                self._enroll(conn, room_id, device_id, key, key_fingerprint, request_id, signature, True)
        response = self._publish_authorization(room_id, device_id)
        response.pop("room_state")
        response.pop("join_expires_at")
        return response

    def _sync_broker(self, conn, room_id):
        entries = conn.execute(
            """SELECT device_id, (revoked_at IS NOT NULL OR expires_at <= clock_timestamp()) AS revoked,
                      broker_revoked_at
               FROM ingress_enrollments JOIN devices USING (room_id, device_id)
               WHERE room_id = %s ORDER BY device_id""", (room_id,),
        ).fetchall()
        active = [row["device_id"] for row in entries if not row["revoked"]]
        revoked = [row["device_id"] for row in entries if row["revoked"] and not row["broker_revoked_at"]]
        try:
            self.sync_broker({
                "room_id": room_id, "device_ids": active, "revoked_device_ids": revoked,
            })
        except (OSError, RuntimeError):
            raise Rejected(503, "BROKER_UNAVAILABLE") from None
        if active:
            conn.execute(
                """UPDATE ingress_enrollments SET broker_provisioned_at=clock_timestamp()
                   WHERE device_id=ANY(%s) AND broker_provisioned_at IS NULL""", (active,),
            )
        if revoked:
            conn.execute(
                "UPDATE ingress_enrollments SET broker_revoked_at = clock_timestamp() WHERE device_id = ANY(%s)",
                (revoked,),
            )

    def _publish_authorization(self, room_id, device_id):
        with self._connect() as conn:
            conn.execute("SELECT 1 FROM rooms WHERE room_id = %s FOR UPDATE", (room_id,))
            entry = conn.execute(
                """SELECT d.participant_id, d.revoked_at, e.certificate_pem, e.expires_at, r.state,
                          r.coordinator_participant_id, i.join_expires_at, s.room_id IS NOT NULL AS sensor_room
                   FROM devices d JOIN ingress_enrollments e USING (room_id, device_id)
                   JOIN rooms r USING (room_id) JOIN room_ingress i USING (room_id)
                   LEFT JOIN sensor_rooms s USING (room_id)
                   WHERE d.room_id = %s AND d.device_id = %s""", (room_id, device_id),
            ).fetchone()
            if (not entry or entry["revoked_at"] or entry["expires_at"] <= datetime.now(timezone.utc)
                    or entry["state"] not in ({"WAITING", "ACTIVE", "PAUSED"} if entry["sensor_room"] else {"WAITING"})):
                raise Rejected(403, "DEVICE_UNAVAILABLE")
            self._sync_broker(conn, room_id)
        return {
            "room_id": room_id, "participant_id": entry["participant_id"], "device_id": device_id,
            "role": "COORDINATOR" if entry["coordinator_participant_id"] == entry["participant_id"] else "PARTICIPANT",
            "room_state": entry["state"], "join_expires_at": entry["join_expires_at"].isoformat(),
            "client_certificate_pem": entry["certificate_pem"], "certificate_chain_pem": self.authority.chain_pem(),
            "certificate_expires_at": entry["expires_at"].isoformat(), "amqps_uri": self.amqps_uri, "vhost": room_id,
        }

    def revoke(self, room_id, device_id):
        with self._connect() as conn:
            conn.execute("SELECT 1 FROM rooms WHERE room_id = %s FOR UPDATE", (room_id,))
            affected = conn.execute(
                """UPDATE devices SET revoked_at = COALESCE(revoked_at, clock_timestamp())
                   WHERE room_id = %s AND device_id = %s""", (room_id, device_id),
            )
            if not affected.rowcount:
                raise Rejected(404, "DEVICE_UNKNOWN")
            conn.execute("""UPDATE client_certificates SET revoked_at = COALESCE(revoked_at, clock_timestamp())
                            WHERE device_id = %s""", (device_id,))
        with self._connect() as conn:
            conn.execute("SELECT 1 FROM rooms WHERE room_id = %s FOR UPDATE", (room_id,))
            self._sync_broker(conn, room_id)

    def reconcile_revocations(self):
        with self._connect() as conn:
            rooms = conn.execute(
                """SELECT DISTINCT room_id FROM ingress_enrollments JOIN devices USING (room_id, device_id)
                   WHERE broker_revoked_at IS NULL AND (revoked_at IS NOT NULL OR expires_at <= clock_timestamp())"""
            ).fetchall()
        for room in rooms:
            room_id = room["room_id"]
            try:
                with self._connect() as conn:
                    conn.execute("SELECT 1 FROM rooms WHERE room_id = %s FOR UPDATE", (room_id,))
                    self._sync_broker(conn, room_id)
            except Rejected:
                continue
