"""Offline checks for the profile card and contribution SVG renderers."""
import unittest
from xml.etree import ElementTree
from refresh_profile import stat_cards, snake_svg


class ProfileTests(unittest.TestCase):
    def test_cards(self):
        data = [{"language": "Kotlin", "stargazers_count": 1, "forks_count": 0},
                {"language": "Kotlin", "stargazers_count": 2, "forks_count": 1},
                {"language": "TypeScript", "stargazers_count": 0, "forks_count": 0}]
        stats, langs = stat_cards(data)
        for value in (stats, langs):
            ElementTree.fromstring(value)
        self.assertIn("Kotlin", langs)
        self.assertIn("TypeScript", langs)

    def test_snake(self):
        sample = {"totalContributions": 3, "weeks": [{"contributionDays": [
            {"date": "2026-01-04", "weekday": 0, "contributionCount": 3},
            {"date": "2026-01-05", "weekday": 1, "contributionCount": 0}]}]}
        svg = snake_svg(sample)
        ElementTree.fromstring(svg)
        self.assertIn("animateMotion", svg)
        self.assertIn("2026-01-04: 3 contributions", svg)

    def test_empty_calendar(self):
        with self.assertRaises(ValueError):
            snake_svg({"weeks": [], "totalContributions": 0})


if __name__ == "__main__":
    unittest.main()
