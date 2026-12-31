import unittest

from app.portable_names import comparison_key, portable_name, portable_path


class PortableNamesTests(unittest.TestCase):
    def test_safe_names_are_preserved(self):
        self.assertEqual(portable_path("Season 1/episode.mkv"), "Season 1/episode.mkv")

    def test_unsafe_names_are_deterministic_and_distinct(self):
        for name in ("CON.txt", "a:b.mkv", "a?b.mkv", "trailing. ", "é" * 160 + ".mkv"):
            result = portable_name(name)
            self.assertEqual(result, portable_name(name))
            self.assertLessEqual(len(result.encode("utf-8")), 200)
            self.assertFalse(any(c in result for c in '<>:"/\\|?*'))
            self.assertFalse(result.endswith((" ", ".")))
        self.assertNotEqual(portable_name("a:b.mkv"), portable_name("a?b.mkv"))
        self.assertTrue(portable_name("a:b.mkv").endswith(".mkv"))

    def test_unsafe_paths_rejected(self):
        for path in ("../file", "/absolute", "a/../file", "a\\b"):
            with self.assertRaises(ValueError):
                portable_path(path)

    def test_comparison_handles_case_and_unicode(self):
        self.assertEqual(comparison_key("CAFÉ"), comparison_key("cafe\u0301"))
