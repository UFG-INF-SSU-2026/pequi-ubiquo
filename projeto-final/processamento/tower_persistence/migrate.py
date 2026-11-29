import hashlib
import os
from pathlib import Path

import psycopg


def migrate(dsn: str) -> list[str]:
    migrations = Path(__file__).with_name("migrations")
    applied = []
    with psycopg.connect(dsn) as conn:
        # Serialize schema updates even if two processes boot together.
        conn.execute("SELECT pg_advisory_xact_lock(744356223)")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS schema_migrations (
                   version text PRIMARY KEY,
                   sha256 text NOT NULL,
                   applied_at timestamptz NOT NULL DEFAULT now()
               )"""
        )
        versions = dict(conn.execute("SELECT version, sha256 FROM schema_migrations").fetchall())
        for path in sorted(migrations.glob("*.sql")):
            body = path.read_bytes()
            checksum = hashlib.sha256(body.replace(b"\r\n", b"\n")).hexdigest()
            if path.name in versions:
                if versions[path.name] != checksum:
                    raise RuntimeError(f"Migração aplicada foi alterada: {path.name}")
                continue
            conn.execute(body.decode("utf-8"))
            conn.execute("INSERT INTO schema_migrations (version, sha256) VALUES (%s, %s)",
                         (path.name, checksum))
            applied.append(path.name)
    return applied


if __name__ == "__main__":
    database_url = os.environ.get("TOWER_DATABASE_URL")
    if not database_url:
        raise SystemExit("Defina TOWER_DATABASE_URL antes de executar as migrações")
    applied = migrate(database_url)
    print("Migrações aplicadas:", ", ".join(applied) or "nenhuma pendente")
