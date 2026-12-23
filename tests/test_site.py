import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import generate_site as site  # noqa: E402


class SiteTest(unittest.TestCase):
    def test_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "build"
            site.generate(out)
            _, books = site.load()
            sitemap = (out / "sitemap.xml").read_text("utf-8")
            public = (out / "README.md").read_text("utf-8")
            for book in books:
                text = (out / "books" / book["id"] / "index.html").read_text("utf-8")
                self.assertNotIn("@@", text)
                self.assertIn('<div class="novel">', text)
                self.assertEqual(bool(book.get("draft")), "noindex" in text)
                self.assertEqual(not book.get("draft"), site.href(book) in sitemap)
                self.assertEqual(not book.get("draft"), site.href(book) in public)

    def test_storage_is_separate_from_textbooks(self):
        # github.io は別リポジトリのサイトとも同じオリジンなので、鍵が重なると記録が混ざる。
        for name in ("reading-progress.js", "drive-sync.js"):
            source = (ROOT / "docs" / "assets" / name).read_text("utf-8")
            self.assertNotIn("genai-textbooks", source)
            self.assertNotIn("'genai-drive-", source)

    def test_ruby_and_dialogue(self):
        self.assertIn("<ruby>灰<rp>（</rp><rt>はい</rt>", site.convert_ruby("｜灰《はい》"))
        self.assertIn('<p class="talk">「', site.wrap_novel("<p>「はい」</p>"))


if __name__ == "__main__":
    unittest.main()
