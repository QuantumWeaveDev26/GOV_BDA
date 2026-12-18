"""Browser smoke tests for the KAVACH web pages.

These load every page in headless Chromium and fail on any JavaScript error or
missing asset, so a broken script can't ship unnoticed. They also walk the
sample-order review and the Kannada interface.

Requires Playwright (pip install -r requirements-browser.txt, then
`python -m playwright install chromium`). Skipped when Playwright is not
installed. Set KAVACH_BROWSER to use an existing Chrome/Chromium executable.
"""
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from register import Register
from server import ReviewServer

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - depends on optional dependency
    sync_playwright = None

PAGES = ("/", "/register", "/alerts", "/oversight", "/oversight#public")
SAMPLE = ROOT / "fixtures" / "sample-order.pdf"


@unittest.skipIf(sync_playwright is None, "Playwright is not installed")
class BrowserSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.server = ReviewServer(("127.0.0.1", 0), Register(Path(cls.directory.name) / "demo.sqlite3"))
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.playwright = sync_playwright().start()
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("KAVACH_BROWSER"):
            options["executable_path"] = os.environ["KAVACH_BROWSER"]
        cls.browser = cls.playwright.chromium.launch(**options)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.thread.join(timeout=5)
        cls.server.server_close()
        cls.directory.cleanup()

    def open(self, language="en", viewport=(1440, 900)):
        context = self.browser.new_context(viewport={"width": viewport[0], "height": viewport[1]})
        self.addCleanup(context.close)
        # Keep the test local: block anything that isn't this server.
        context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(self.base)
                      else route.abort())
        if language == "kn":
            context.add_init_script("try { localStorage.setItem('bda-language', 'kn'); } catch (e) {}")
        page = context.new_page()
        problems = []
        page.on("pageerror", lambda error: problems.append(f"JavaScript error: {error}"))
        page.on("response", lambda response: problems.append(f"{response.status} {response.url}")
                if response.url.startswith(self.base) and response.status >= 400 else None)
        return page, problems

    def test_every_page_loads_without_errors_in_both_languages(self):
        for language in ("en", "kn"):
            for path in PAGES:
                with self.subTest(language=language, path=path):
                    page, problems = self.open(language)
                    page.goto(self.base + path)
                    page.wait_for_load_state("networkidle")
                    self.assertEqual([], problems)
                    self.assertEqual(language, page.evaluate("document.documentElement.lang"))

    def test_try_sample_order_lists_four_candidates(self):
        page, problems = self.open()
        page.goto(self.base + "/")
        page.get_by_role("button", name="Try sample order").click()
        page.locator("#results").wait_for(state="visible", timeout=30000)
        self.assertEqual(4, page.locator("#queue > li").count())
        self.assertIn("sample-order.pdf", page.locator("#results").inner_text())
        self.assertEqual([], problems)

    def test_uploaded_pdf_is_reviewed(self):
        page, problems = self.open()
        page.goto(self.base + "/")
        page.set_input_files("#upload", str(SAMPLE))
        page.locator("#results").wait_for(state="visible", timeout=30000)
        self.assertIn("4 candidates", page.locator("#results").inner_text())
        self.assertEqual([], problems)

    def test_kannada_interface_translates_home_page(self):
        page, problems = self.open("kn")
        page.goto(self.base + "/")
        page.wait_for_load_state("networkidle")
        self.assertIn("ನ್ಯಾಯಾಲಯದ ಆದೇಶ ಪರಿಶೀಲನೆ", page.locator("h1").inner_text())
        self.assertIn("ಮಾದರಿ ಆದೇಶ ಪ್ರಯತ್ನಿಸಿ", page.locator("#try-sample").inner_text())
        self.assertIn("ನಿಗಾದಲ್ಲಿರುವ", page.locator("#home-telemetry").inner_text())
        self.assertTrue(page.evaluate("document.fonts.check('16px \"KAVACH Kannada\"', 'ಕನ್ನಡ')"))
        self.assertEqual([], problems)

    def test_empty_dashboard_points_to_review(self):
        page, problems = self.open()
        page.goto(self.base + "/oversight#verified")
        page.locator("#empty").wait_for(state="visible")
        self.assertIn("No directions registered yet", page.locator("#empty").inner_text())
        self.assertEqual("/", page.locator("#empty a").get_attribute("href"))
        self.assertEqual([], problems)

    def test_phone_layout_has_no_horizontal_scroll(self):
        for path in ("/", "/register", "/oversight"):
            with self.subTest(path=path):
                page, problems = self.open(viewport=(390, 844))
                page.goto(self.base + path)
                page.wait_for_load_state("networkidle")
                overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                self.assertLessEqual(overflow, 1)
                self.assertEqual([], problems)


if __name__ == "__main__":
    unittest.main()
