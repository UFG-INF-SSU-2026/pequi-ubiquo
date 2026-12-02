import os
from pathlib import Path
import secrets
import socket
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from unittest import TestCase, main
from unittest.mock import patch
from uuid import uuid4

import psycopg

import alpha


class DatabaseStartup(TestCase):
    def test_reused_volume_accepts_new_credentials_and_keeps_existing_data(self):
        with TemporaryDirectory() as directory:
            config = Path(directory)
            env = os.environ.copy()
            env["TOWER_POSTGRES_PASSWORD_FILE"] = (config / "postgres-password").as_posix()
            with socket.socket() as listener:
                listener.bind(("127.0.0.1", 0))
                env["TOWER_POSTGRES_PORT"] = str(listener.getsockname()[1])
            compose = ("docker", "compose", "-p", "tower-startup-test-" + uuid4().hex)

            def credentials(*, admin=True):
                if admin:
                    (config / "postgres-password").write_text(secrets.token_hex(32), encoding="ascii")
                app = secrets.token_hex(32)
                (config / "app-password").write_text(app, encoding="ascii")
                env["TOWER_DATABASE_URL"] = f"postgresql://tower_app:{app}@127.0.0.1:{env['TOWER_POSTGRES_PORT']}/tower"

            def docker(*args):
                subprocess.run([*compose, *args], env=env, cwd=alpha.ROOT, check=True, timeout=120)

            credentials()
            with patch.object(alpha, "CONFIG", config), patch.object(alpha, "COMPOSE", compose):
                alpha.prepare_images(compose, alpha.ROOT, env)
                try:
                    docker("up", "-d", "--wait")
                    deadline = monotonic() + 20
                    while True:
                        try:
                            with psycopg.connect(host="127.0.0.1", port=env["TOWER_POSTGRES_PORT"], user="postgres",
                                                 password=(config / "postgres-password").read_text(encoding="ascii"),
                                                 dbname="tower", connect_timeout=2):
                                break
                        except psycopg.OperationalError:
                            if monotonic() >= deadline:
                                raise
                            sleep(.5)
                    alpha.prepare_database(env)
                    with psycopg.connect(env["TOWER_DATABASE_URL"]) as conn:
                        conn.execute("CREATE TABLE startup_probe (value text)")
                        conn.execute("INSERT INTO startup_probe VALUES ('dados anteriores')")

                    for admin in (True, False):
                        with self.subTest(admin_changed=admin):
                            credentials(admin=admin)
                            if admin:
                                docker("up", "-d", "--wait", "--force-recreate")
                            alpha.prepare_database(env)
                            with psycopg.connect(env["TOWER_DATABASE_URL"]) as conn:
                                self.assertEqual(conn.execute("SELECT value FROM startup_probe").fetchone(),
                                                 ("dados anteriores",))
                finally:
                    docker("down", "--volumes")

    def test_password_recovery_requires_the_managed_postgres_port(self):
        failure = psycopg.OperationalError('password authentication failed for user "postgres"')
        with (patch.object(psycopg, "connect", side_effect=failure),
              patch.object(alpha.subprocess, "check_output", return_value="127.0.0.1:55433\n"),
              patch.object(alpha.subprocess, "run") as recovery):
            with self.assertRaisesRegex(RuntimeError, "porta configurada"):
                alpha.connect_database({"TOWER_POSTGRES_PORT": "55432"}, "postgres", "fixture")
        recovery.assert_not_called()


if __name__ == "__main__":
    main()
