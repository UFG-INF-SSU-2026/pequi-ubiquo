import unittest

from tower_persistence.profile import Profile


class ProfileTests(unittest.TestCase):
    def test_preserves_compound_given_name_and_family_name(self):
        profile = Profile("  Ana  Luísa ", " da Costa  Lima ")
        self.assertEqual(profile.given_name, "Ana Luísa")
        self.assertEqual(profile.family_name, "da Costa Lima")
        self.assertEqual(profile.full_name, "Ana Luísa da Costa Lima")
        self.assertEqual(profile.normalized_name, "ana luisa da costa lima")

    def test_requires_both_fields(self):
        for given, family in [("", "Silva"), ("Maria", " \t "), (None, "Silva")]:
            with self.subTest(given=given, family=family):
                with self.assertRaises(ValueError):
                    Profile(given, family)
