"""Unit tests for the pure helpers in wrapped.py (standard library only).

Run:  python -m unittest discover -s tests
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wrapped  # noqa: E402


class ParseMessage(unittest.TestCase):
    def test_conventional_type_and_scope(self):
        m = wrapped.parse_message("feat(dashboard): key figures on real data\n\nbody")
        self.assertEqual(m["type"], "feat")
        self.assertEqual(m["scope"], "dashboard")

    def test_breaking_bang_and_no_scope(self):
        m = wrapped.parse_message("fix!: drop the old endpoint")
        self.assertEqual((m["type"], m["scope"]), ("fix", None))

    def test_unknown_prefix_is_not_a_type(self):
        self.assertIsNone(wrapped.parse_message("Phase 2: rollout")["type"])
        self.assertIsNone(wrapped.parse_message("hello: world")["type"])
        self.assertIsNone(wrapped.parse_message("Merge pull request #12 from x/y")["type"])

    def test_type_is_case_insensitive(self):
        self.assertEqual(wrapped.parse_message("Docs: readme")["type"], "docs")

    def test_one_character_headline(self):
        self.assertEqual(wrapped.parse_message("a")["one_char"], "a")
        self.assertEqual(wrapped.parse_message("  A \n\nmore text")["one_char"], "A")
        self.assertEqual(wrapped.parse_message("ab")["one_char"], "")
        self.assertEqual(wrapped.parse_message("")["one_char"], "")

    def test_coauthors_drop_emails_and_dedupe(self):
        msg = ("feat: x\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n"
               "co-authored-by: Jane Doe <jane@example.com>\n"
               "Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>")
        self.assertEqual(wrapped.parse_message(msg)["coauthors"], ["Claude Opus 5.5", "Jane Doe"])

    def test_coauthor_without_email(self):
        self.assertEqual(wrapped.parse_message("x\n\nCo-authored-by: Bob")["coauthors"], ["Bob"])

    def test_never_returns_email_anywhere(self):
        m = wrapped.parse_message("x\n\nCo-authored-by: <ghost@example.com>")
        self.assertNotIn("@", json.dumps(m))


class IsAi(unittest.TestCase):
    def test_known_assistants(self):
        for n in ("Claude Sonnet 5.5", "GitHub Copilot", "copilot-swe-agent[bot]", "Cursor Agent", "Devin AI", "aider (gpt-4o)", "Gemini Code Assist"):
            self.assertTrue(wrapped.is_ai(n), n)

    def test_humans(self):
        for n in ("Jane Doe", "Claudette Smith", "Marcus Aider-Jones"):
            self.assertFalse(wrapped.is_ai(n), n)


class LinesQuery(unittest.TestCase):
    def test_builds_aliases_and_maps_back(self):
        items = [("me/app", "a" * 40), ("me/app", "b" * 40), ("org/api", "c" * 40)]
        q, index = wrapped.lines_query(items)
        self.assertIn('repository(owner: "me", name: "app")', q)
        self.assertIn('object(oid: "' + "c" * 40 + '")', q)
        self.assertEqual(len(index), 3)
        self.assertEqual(sorted(index.values()), sorted(items))

    def test_rejects_bad_oid_and_escapes_names(self):
        q, index = wrapped.lines_query([('me/a"b', "z" * 40), ('me/x"y', "d" * 40)])
        self.assertEqual(len(index), 1)            # the non-hex oid is dropped
        self.assertIn('name: "x\\"y"', q)           # quotes stay inside the string literal


class Payload(unittest.TestCase):
    def setUp(self):
        self.data = wrapped.demo_data(2026)

    def test_demo_is_deterministic(self):
        self.assertEqual(json.dumps(self.data, sort_keys=True), json.dumps(wrapped.demo_data(2026), sort_keys=True))

    def test_shape(self):
        d = self.data
        for key in ("login", "year", "generated", "repos", "commits", "prs", "types", "scopes", "coauthors", "calendar", "years", "newRepos"):
            self.assertIn(key, d)
        nrepos = len(d["repos"])
        for c in d["commits"]:
            self.assertEqual(len(c), 9)
            self.assertTrue(0 <= c[0] < nrepos)
            self.assertTrue(c[1].startswith("2026-"))
        for p in d["prs"]:
            self.assertEqual(len(p), 6)

    def test_no_emails_in_payload(self):
        self.assertNotRegex(json.dumps(self.data), r"[\w.+-]+@[\w-]+\.[\w.]+")

    def test_embed_escapes_every_angle_bracket(self):
        html = wrapped.embed("<script>/*__DATA__*/null</script>", {"x": "</script><!--<b>"}, fonts_css="")
        self.assertNotIn("</script><", html)
        self.assertNotIn("<!--", html)
        self.assertIn("\\u003c/script>", html)

    def test_embed_data_cannot_reach_the_font_slot(self):
        tpl = "<style>/*__FONTS__*/</style><script>/*__DATA__*/null</script>"
        html = wrapped.embed(tpl, {"t": "/*__FONTS__*/"}, fonts_css="FONTCSS")
        self.assertEqual(html.count("FONTCSS"), 1)
        self.assertIn('"t":"/*__FONTS__*/"', html)


if __name__ == "__main__":
    unittest.main()
