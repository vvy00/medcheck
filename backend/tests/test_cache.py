import time
import unittest

from app.cache import Store


class StoreTests(unittest.TestCase):
    def test_roundtrip_and_none_is_distinguishable_from_miss(self):
        s = Store(":memory:")
        self.assertEqual(s.cache_lookup("k"), (False, None))
        s.cache_set("k", None)
        self.assertEqual(s.cache_lookup("k"), (True, None))
        s.cache_set("k", {"a": 1})
        self.assertEqual(s.cache_get("k"), {"a": 1})

    def test_expiry(self):
        s = Store(":memory:", ttl_seconds=-1)
        s.cache_set("k", 1)
        self.assertEqual(s.cache_lookup("k"), (False, None))

    def test_unwritable_path_falls_back_to_memory(self):
        s = Store("/this/folder/does/not/exist/x.sqlite3")
        s.cache_set("k", 1)
        self.assertEqual(s.cache_get("k"), 1)

    def test_history_newest_first(self):
        s = Store(":memory:")
        s.save_history({"n": 1}, {"r": 1})
        s.save_history({"n": 2}, {"r": 2})
        self.assertEqual([h["request"]["n"] for h in s.recent_history()], [2, 1])


if __name__ == "__main__":
    unittest.main()
