import os
import unittest
from unittest.mock import patch

from app.config import load_settings


class ConfigTests(unittest.TestCase):
    def test_local_defaults(self):
        with patch.dict(os.environ, {}, clear=True):
            s = load_settings()
        self.assertEqual(s.database_path, "./medcheck.sqlite3")
        self.assertTrue(s.history_enabled)

    def test_vercel_defaults_use_tmp_and_hide_history(self):
        with patch.dict(os.environ, {"VERCEL": "1"}, clear=True):
            s = load_settings()
        self.assertEqual(s.database_path, "/tmp/medcheck.sqlite3")
        self.assertFalse(s.history_enabled)

    def test_history_can_be_switched_on_explicitly(self):
        with patch.dict(os.environ, {"VERCEL": "1", "HISTORY_ENABLED": "true"}, clear=True):
            self.assertTrue(load_settings().history_enabled)

    def test_multiple_cors_origins(self):
        with patch.dict(os.environ, {"CORS_ORIGINS": "https://a.vercel.app, http://localhost:3000"}, clear=True):
            self.assertEqual(load_settings().cors_origins, ("https://a.vercel.app", "http://localhost:3000"))


if __name__ == "__main__":
    unittest.main()


class LoadDotenvTests(unittest.TestCase):
    def test_reads_values_and_real_env_wins(self):
        import os, tempfile
        from app.config import load_dotenv
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, ".env")
            with open(f, "w", encoding="utf-8") as fh:
                fh.write("# comment\nDOTENV_TEST_A=\"one\"\nDOTENV_TEST_B=two\nDOTENV_TEST_EMPTY=\n")
            os.environ["DOTENV_TEST_B"] = "real"
            try:
                load_dotenv(f)
                self.assertEqual(os.environ["DOTENV_TEST_A"], "one")
                self.assertEqual(os.environ["DOTENV_TEST_B"], "real")
                self.assertNotIn("DOTENV_TEST_EMPTY", os.environ)
            finally:
                for k in ("DOTENV_TEST_A", "DOTENV_TEST_B"):
                    os.environ.pop(k, None)
        load_dotenv(os.path.join("nonexistent", ".env"))  # missing file is fine
