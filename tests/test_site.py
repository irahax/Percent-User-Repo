import json
import unittest
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


class AssetParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.references = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        for key in ("href", "src"):
            value = values.get(key, "")
            if value and not value.startswith(("https://", "http://", "#", "mailto:", "data:")):
                self.references.append(value)


class WebsiteTests(unittest.TestCase):
    def test_all_html_pages_exist_and_have_metadata(self):
        pages = sorted(SITE.glob("*.html"))
        self.assertGreaterEqual(len(pages), 6)
        for page in pages:
            content = page.read_text(encoding="utf-8")
            self.assertIn("<title>", content, page.name)
            self.assertIn('name="viewport"', content, page.name)
            self.assertIn("assets/styles.css", content, page.name)

    def test_local_assets_resolve(self):
        for page in SITE.glob("*.html"):
            parser = AssetParser()
            parser.feed(page.read_text(encoding="utf-8"))
            for reference in parser.references:
                target = (SITE / reference).resolve()
                self.assertTrue(target.is_relative_to(SITE.resolve()), f"{page.name}: path escapes site")
                # The generated JSON index is created as part of the site build.
                if reference == "data/index.json":
                    continue
                self.assertTrue(target.exists(), f"{page.name}: missing {reference}")

    def test_schema_files_are_valid_json(self):
        for path in (ROOT / "schemas").glob("*.json"):
            document = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(document.get("$schema"), "https://json-schema.org/draft/2020-12/schema")

    def test_robot_rules_exist(self):
        self.assertTrue((SITE / "robots.txt").is_file())


if __name__ == "__main__":
    unittest.main()
