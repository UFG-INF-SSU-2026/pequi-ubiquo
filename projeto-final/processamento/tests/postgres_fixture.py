import os
import secrets
import subprocess
import time
import unittest
from uuid import uuid4

import psycopg
from psycopg.conninfo import make_conninfo

from tower_persistence.migrate import migrate


def docker(*args, **kwargs):
    result = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=120, **kwargs)
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    return result.stdout.strip()


class PostgresFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.container = "tower-pg-test-" + uuid4().hex
        cls.password = secrets.token_hex(24)
        docker("run", "--rm", "--detach", "--pull=never", "--name", cls.container,
               "-p", "127.0.0.1::5432", "-e", "POSTGRES_PASSWORD", "-e", "POSTGRES_DB=tower",
               "postgres:18.7", env={**os.environ, "POSTGRES_PASSWORD": cls.password})
        cls.addClassCleanup(docker, "stop", cls.container)
        cls.wait_for_db()
        migrate(cls.dsn)

    @classmethod
    def wait_for_db(cls):
        port = docker("port", cls.container, "5432/tcp").rsplit(":", 1)[1]
        cls.dsn = make_conninfo(host="127.0.0.1", port=port, user="postgres",
                                dbname="tower", password=cls.password, connect_timeout=2)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                with psycopg.connect(cls.dsn):
                    return
            except psycopg.OperationalError:
                time.sleep(1)
        raise RuntimeError("PostgreSQL não ficou disponível\n" + docker("logs", cls.container))
