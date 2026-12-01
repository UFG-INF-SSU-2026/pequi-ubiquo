from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import sys
import unittest
from unittest.mock import patch

from tower_minutes import web


class MinutesWebConfigurationTests(unittest.TestCase):
    def test_catalog_uses_configured_pdf_directory(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {
            "TOWER_DATABASE_URL": "postgresql://catalog-test",
            "TOWER_MINUTES_DIR": directory,
        }), patch.object(sys, "argv", ["tower_minutes.web"]), patch.object(web, "catalog_server") as server:
            with redirect_stdout(StringIO()):
                web.main()
            repository, _ = server.call_args.args
            self.assertEqual(repository.directory, Path(directory))
