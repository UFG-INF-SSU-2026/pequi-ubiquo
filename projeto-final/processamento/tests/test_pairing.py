import secrets
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest

import psycopg
from certificate_fixture import client_csr, test_authority
from postgres_fixture import PostgresFixture
from tower_ingress.credentials import fingerprint_pem, parse_csr
from tower_ingress.service import Ingress, Rejected
from tower_persistence.profile import Profile


class PairingTests(PostgresFixture):
    def setUp(self):
        self.authority = test_authority()
        self.grants = []
        self.service = Ingress(
            self.dsn, secrets.token_bytes(32), self.authority,
            self.grants.append, "amqps://broker.example.test:5671",
        )
        self.profile = Profile("Maria Eduarda", "Oliveira Costa")
        self.csr = parse_csr(client_csr())

    def test_pairing_accepts_exactly_one_concurrent_request(self):
        code = self.service.new_pairing_code()
        gate = Barrier(2)

        def redeem():
            gate.wait(timeout=5)
            try:
                return self.service.redeem(code, self.profile, self.csr)
            except Rejected as error:
                return error.status

        with ThreadPoolExecutor(max_workers=2) as pool:
            answers = list(pool.map(lambda _: redeem(), range(2)))
        self.assertEqual(sum(isinstance(answer, dict) for answer in answers), 1)
        self.assertIn(403, answers)

    def test_expiry_and_attempt_limit_require_new_code(self):
        code = self.service.new_pairing_code()
        with psycopg.connect(self.dsn) as conn:
            conn.execute("UPDATE pairing_code SET expires_at = now() - interval '1 second'")
        with self.assertRaises(Rejected) as expired:
            self.service.redeem(code, self.profile, self.csr)
        self.assertEqual(expired.exception.status, 403)

        code = self.service.new_pairing_code()
        wrong = "000000" if code != "000000" else "000001"
        for _ in range(5):
            with self.assertRaises(Rejected):
                self.service.redeem(wrong, self.profile, self.csr)
        with self.assertRaises(Rejected) as locked:
            self.service.redeem(code, self.profile, self.csr)
        self.assertEqual(locked.exception.status, 429)

    def test_room_join_retries_have_one_identity_and_revoke_removes_access(self):
        paired = self.service.redeem(self.service.new_pairing_code(), self.profile, self.csr)
        cert = fingerprint_pem(paired["client_certificate_pem"])
        room = self.service.create_room(cert, "create-1", self.profile, self.csr)
        self.assertEqual(room, self.service.create_room(cert, "create-1", self.profile, self.csr))
        participant = parse_csr(client_csr())
        with self.assertRaises(Rejected):
            self.service.join(room["room_id"], "wrong-key", "join-1", self.profile, participant)
        joined = self.service.join(room["room_id"], room["join_key"], "join-1", self.profile, participant)
        self.assertEqual(joined, self.service.join(
            room["room_id"], room["join_key"], "join-1", self.profile, participant,
        ))
        self.assertEqual(joined["role"], "PARTICIPANT")
        self.assertEqual(room["role"], "COORDINATOR")
        self.assertEqual(self.grants[-1]["device_ids"], sorted([room["device_id"], joined["device_id"]]))
        with self.assertRaises(Rejected):
            self.service.create_room(fingerprint_pem(joined["client_certificate_pem"]),
                                     "forbidden", self.profile, participant)
        self.service.revoke(room["room_id"], joined["device_id"])
        self.assertEqual(self.grants[-1]["revoked_device_ids"], [joined["device_id"]])
        with self.assertRaises(Rejected):
            self.service.join(room["room_id"], room["join_key"], "join-1", self.profile, participant)

    def test_reissue_pairing_disables_unclaimed_credential(self):
        paired = self.service.redeem(self.service.new_pairing_code(), self.profile, self.csr)
        self.service.new_pairing_code()
        with self.assertRaises(Rejected) as revoked:
            self.service.create_room(fingerprint_pem(paired["client_certificate_pem"]),
                                     "create-2", self.profile, self.csr)
        self.assertEqual(revoked.exception.status, 403)

    def test_revocation_is_retried_if_broker_is_unavailable(self):
        paired = self.service.redeem(self.service.new_pairing_code(), self.profile, self.csr)
        room = self.service.create_room(fingerprint_pem(paired["client_certificate_pem"]),
                                        "create-retry", self.profile, self.csr)
        key = parse_csr(client_csr())
        joined = self.service.join(room["room_id"], room["join_key"], "join-retry", self.profile, key)

        def unavailable(_change):
            raise ConnectionError("broker de teste indisponível")

        self.service.sync_broker = unavailable
        with self.assertRaises(Rejected) as failure:
            self.service.revoke(room["room_id"], joined["device_id"])
        self.assertEqual(failure.exception.status, 503)
        self.service.sync_broker = self.grants.append
        self.service.reconcile_revocations()
        self.assertEqual(self.grants[-1]["revoked_device_ids"], [joined["device_id"]])
        with self.assertRaises(Rejected):
            self.service.join(room["room_id"], room["join_key"], "join-retry", self.profile, key)
