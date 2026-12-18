"""End-to-end browser tests for the full KAVACH workflow.

Demo mode: review the sample order -> project and verify dates -> register
directions -> record actions in the case register -> link a contempt petition
-> open the case report -> acknowledge alerts -> check the compliance overview,
brief and CSV export -> check the register in Kannada.

Pilot mode (sign-in with MFA): reviewer registers and assigns work; officer sees
only their own directions and records progress; commissioner gets totals only;
panel advocate is read-only; reused authenticator codes and signed-out sessions
are refused.

Requires Playwright; skipped when it is not installed (see test_browser.py).
Dates are relative to today in India Standard Time so the test never goes stale.
"""
import os
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pilot_access import PilotAccounts, PilotSessions
from register import Register
from server import ReviewServer

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - optional dependency
    sync_playwright = None

IST = timezone(timedelta(hours=5, minutes=30))
TODAY = datetime.now(IST).date()
SOON = (TODAY + timedelta(days=3)).isoformat()
LATER = (TODAY + timedelta(days=40)).isoformat()
PAST = (TODAY - timedelta(days=5)).isoformat()
PASSWORD = "synthetic end-to-end test password"


def launch(playwright):
    options = {"args": ["--no-sandbox"]}
    if os.environ.get("KAVACH_BROWSER"):
        options["executable_path"] = os.environ["KAVACH_BROWSER"]
    return playwright.chromium.launch(**options)


class BrowserCase(unittest.TestCase):
    """Starts a server in-process and a headless browser for the test class."""

    server_options = {}

    @classmethod
    def make_server(cls, directory):
        return ReviewServer(("127.0.0.1", 0), Register(directory / "demo.sqlite3"))

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.server = cls.make_server(Path(cls.directory.name))
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.playwright = sync_playwright().start()
        cls.browser = launch(cls.playwright)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.thread.join(timeout=5)
        cls.server.server_close()
        cls.directory.cleanup()

    def page(self, language="en"):
        context = self.browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        self.addCleanup(context.close)
        context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(self.base)
                      else route.abort())
        if language == "kn":
            context.add_init_script("try { localStorage.setItem('bda-language', 'kn'); } catch (e) {}")
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual([], errors, "JavaScript errors in the page"))
        return page

    @staticmethod
    def review(page, index, decision, date=None, note=""):
        page.locator("#queue > li").nth(index).locator("button").click()
        page.select_option("#decision", decision)
        if date:
            page.fill("#verified-date", date)
        if note:
            page.fill("#note", note)
        page.get_by_role("button", name="Save review").click()
        page.locator("#review-status").filter(has_text="Recorded").wait_for()

    @staticmethod
    def register(page, case, wing, officer, basis):
        page.fill("#case-reference", case)
        if not page.input_value("#reviewer"):
            page.fill("#reviewer", "Test Reviewer")
        page.fill("#wing", wing)
        page.fill("#officer", officer)
        page.fill("#deadline-basis", basis)
        page.get_by_role("button", name="Register direction").click()
        page.locator("#register-status").filter(has_text="saved").wait_for()

    @staticmethod
    def action(page, label, note, evidence=""):
        page.select_option("#action", label=label)
        if not page.input_value("#actor"):
            page.fill("#actor", "Test Reviewer")
        page.fill("#action-note", note)
        if evidence:
            page.fill("#action-evidence", evidence)
        page.get_by_role("button", name="Save action").click()
        page.locator("#record-state").filter(has_text="Action saved").wait_for()


@unittest.skipIf(sync_playwright is None, "Playwright is not installed")
class DemoWorkflowTests(BrowserCase):
    def test_full_workflow_from_order_to_oversight(self):
        page = self.page()
        page.goto(self.base + "/")
        page.get_by_role("button", name="Try sample order").click()
        page.locator("#results").wait_for(state="visible")
        self.assertEqual(4, page.locator("#queue > li").count())

        # D01: relative deadline, projected from a verified starting date
        page.locator("#queue > li").nth(0).locator("button").click()
        trigger = (TODAY - timedelta(weeks=6) + timedelta(days=3)).isoformat()
        page.fill("#preview-trigger", trigger)
        page.get_by_role("button", name="Preview date").click()
        page.get_by_role("button", name="Use projected date").click()
        self.assertEqual(SOON, page.input_value("#verified-date"))
        self.review(page, 0, "verified", note="Certified copy received")
        self.register(page, "WP 100/2026", "Legal Cell", "officer-one", "Six weeks from certified copy")

        self.review(page, 1, "verified", LATER)
        self.register(page, "WP 100/2026", "Estate Management", "officer-two", "Fixed date in order")
        self.review(page, 2, "needs_context", note="Conditional on records being unavailable")
        self.assertTrue(page.locator("#register-panel").is_hidden())
        self.review(page, 3, "verified", PAST)
        self.register(page, "WP 200/2025", "Town Planning", "officer-one", "Date from Legal Cell memo")
        self.assertIn("4 reviewed", page.locator("#summary").inner_text())

        with page.expect_download() as download:
            page.get_by_role("button", name="Export review JSON").click()
        self.assertTrue(download.value.suggested_filename.endswith(".json"))

        # Case register
        page.goto(self.base + "/register")
        page.locator("#queue-count").filter(has_text="3 of 3").wait_for()
        page.goto(self.base + "/register#direction-1")
        page.locator("#detail-title").filter(has_text="WP 100/2026").wait_for()
        self.action(page, "Record progress", "File pulled from Estate section")
        self.assertIn("In progress", page.locator("#record-state").inner_text())

        page.fill("#related-number", "CCC 7/2026")
        page.select_option("#related-kind", "contempt")
        page.fill("#related-source", "Contempt notice")
        if not page.input_value("#link-reviewer"):
            page.fill("#link-reviewer", "Test Reviewer")
        page.get_by_role("button", name="Verify case link").click()
        page.locator("#case-links").filter(has_text="CCC 7/2026").wait_for()

        report = page.request.get(self.base + page.locator("#case-report").get_attribute("href"))
        self.assertEqual(200, report.status)
        self.assertIn("Case compliance report", report.text())

        # Completion needs a supporting reference
        page.goto(self.base + "/register#direction-2")
        page.locator("#detail-title").filter(has_text="WP 100/2026").wait_for()
        page.select_option("#action", label="Mark completed")
        self.assertTrue(page.locator("#action-evidence").evaluate("element => element.required"))
        self.action(page, "Mark completed", "Documents provided", "Memo EM/2027/3")
        self.assertIn("Completed", page.locator("#record-state").inner_text())

        page.goto(self.base + "/register")
        with page.expect_download() as download:
            page.click("#export-csv")
        self.assertTrue(download.value.suggested_filename.endswith(".csv"))
        self.assertEqual(200, page.request.get(self.base + "/api/calendar.ics").status)

        # Alerts: one due soon and one overdue for officer-one, plus the overdue escalation
        page.goto(self.base + "/alerts")
        page.locator("#alert-count").filter(has_text="3 of 3").wait_for()
        page.get_by_role("button", name="Acknowledge").first.click()
        page.locator("#alert-count").filter(has_text="2 of 3").wait_for()

        # Home cards follow the register
        page.goto(self.base + "/")
        page.locator("#stat-alerts").filter(has_text="2").wait_for()
        self.assertEqual("2", page.locator("#stat-total").inner_text())
        self.assertEqual("2 active BDA wings", page.locator("#stat-wings").inner_text())

        # Compliance overview and brief
        overview = page.request.get(self.base + "/api/oversight").json()["totals"]
        self.assertEqual((3, 2, 1, 1, 1), (overview["total"], overview["open"], overview["overdue"],
                                            overview["due_soon"], overview["closed"]))
        self.assertEqual(1, overview["open_linked_contempt"])
        page.goto(self.base + "/oversight#verified")
        page.get_by_role("button", name="Generate compliance brief").click()
        brief = page.locator("main").filter(has_text="not legal advice")
        brief.wait_for()
        text = brief.inner_text()
        self.assertIn("1 open direction(s) carry", text)
        self.assertNotIn("Estate Management (0 overdue", text)

        # Register in Kannada: interface words translate, case data stays as entered
        kannada = self.page("kn")
        kannada.goto(self.base + "/register")
        kannada.locator("#queue-count").filter(has_text="3").wait_for()
        table = kannada.locator("#table-container").inner_text()
        self.assertIn("ಗಡುವು ಮೀರಿದೆ", table)
        self.assertIn("WP 200/2025", table)
        self.assertNotIn("Overdue", table)

    def test_scanned_bilingual_sample_reads_kannada(self):
        page = self.page()
        page.goto(self.base + "/")
        page.get_by_role("button", name="Try scanned Kannada sample").click()
        page.locator("#results").wait_for(state="visible", timeout=60000)
        queue = page.locator("#queue").inner_text()
        self.assertEqual(2, page.locator("#queue > li").count())
        self.assertIn("ಬೆಂಗಳೂರು ಅಭಿವೃದ್ಧಿ ಪ್ರಾಧಿಕಾರ", queue)


@unittest.skipIf(sync_playwright is None, "Playwright is not installed")
class PilotWorkflowTests(BrowserCase):
    USERS = (("legal-reviewer", "reviewer", None), ("officer-one", "officer", None),
             ("officer-two", "officer", None), ("commissioner", "commissioner", None),
             ("tp-head", "wing_head", "Town Planning"), ("advocate-a", "panel_advocate", None))

    @classmethod
    def make_server(cls, directory):
        import pyotp
        path = directory / "pilot.sqlite3"
        cls.accounts = PilotAccounts(path)
        cls.secrets = {}
        for username, role, wing in cls.USERS:
            cls.accounts.add(username, role, PASSWORD, wing=wing)
            secret = pyotp.random_base32()
            cls.accounts.enroll(username, secret, pyotp.TOTP(secret).now())
            cls.secrets[username] = secret
        # Enrollment consumes the current authenticator step; let each account sign in straight away.
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("UPDATE mfa SET last_step = last_step - 1")
        return ReviewServer(("127.0.0.1", 0), Register(path),
                            pilot=PilotSessions(cls.accounts, require_mfa=True), source_dir=directory / "orders")

    def sign_in(self, username, code=None):
        import pyotp
        page = self.page()
        for attempt in range(2):
            page.goto(self.base + "/signin")
            page.fill("#username", username)
            page.fill("#password", PASSWORD)
            page.fill("#code", code or pyotp.TOTP(self.secrets[username]).now())
            page.click("button.auth-submit")
            try:
                page.wait_for_url(lambda url: "/signin" not in url, timeout=5000)
                return page
            except Exception:
                if code or attempt:
                    return page
                time.sleep(31 - time.time() % 30)  # the code rolled over mid-request; use the next one
        return page

    def test_roles_mfa_and_access_limits(self):
        import pyotp
        reviewer = self.sign_in("legal-reviewer")
        self.assertTrue(reviewer.url.endswith("/register"))
        used = pyotp.TOTP(self.secrets["legal-reviewer"]).now()
        replay = self.sign_in("legal-reviewer", code=used)
        self.assertTrue(replay.url.endswith("/signin"), "a reused authenticator code must be refused")

        reviewer.goto(self.base + "/")
        reviewer.get_by_role("button", name="Try sample order").click()
        reviewer.locator("#results").wait_for(state="visible")
        self.review(reviewer, 0, "verified", SOON)
        self.register(reviewer, "WP 501/2026", "Town Planning", "officer-one", "Six weeks from certified copy")
        self.review(reviewer, 1, "verified", LATER)
        self.register(reviewer, "WP 501/2026", "Estate Management", "officer-two", "Fixed date in order")
        self.review(reviewer, 3, "verified", PAST)
        reviewer.fill("#case-reference", "WP 777/2025")
        reviewer.fill("#wing", "Legal Cell")
        reviewer.fill("#officer", "not-an-account")
        reviewer.fill("#deadline-basis", "Memo")
        reviewer.get_by_role("button", name="Register direction").click()
        reviewer.locator("#register-status").filter(has_text="active officer account").wait_for()

        reviewer.goto(self.base + "/register#direction-1")
        reviewer.locator("#detail-title").filter(has_text="WP 501/2026").wait_for()
        reviewer.select_option("#grant-advocate", "advocate-a")
        reviewer.fill("#grant-reference", "Panel appointment PA/2026/9")
        reviewer.get_by_role("button", name="Grant access").click()
        reviewer.locator("#advocate-status").filter(has_text="granted").wait_for()

        officer = self.sign_in("officer-one")
        officer.locator("#queue-count").filter(has_text="1 of 1").wait_for()
        self.assertEqual(404, officer.request.get(self.base + "/api/register/2").status)
        self.assertEqual(403, officer.request.get(self.base + "/sample.pdf").status)
        officer.goto(self.base + "/register#direction-1")
        officer.locator("#detail-title").filter(has_text="WP 501/2026").wait_for()
        self.assertEqual(["Record progress"], officer.locator("#action option").all_inner_texts())
        officer.fill("#action-note", "Site inspection scheduled")
        officer.get_by_role("button", name="Save action").click()
        officer.locator("#record-state").filter(has_text="Action saved").wait_for()

        events = reviewer.request.get(self.base + "/api/register/1").json()["events"]
        self.assertEqual(("progress", "officer-one"), (events[-1]["action"], events[-1]["actor"]))
        # A reviewer who switches back to the tab sees the officer's update without reloading
        reviewer.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        reviewer.locator("#history").filter(has_text="Site inspection scheduled").wait_for()

        commissioner = self.sign_in("commissioner")
        self.assertTrue(commissioner.url.endswith("/oversight"))
        self.assertEqual(403, commissioner.request.get(self.base + "/api/register/1").status)
        self.assertEqual(2, commissioner.request.get(self.base + "/api/oversight").json()["totals"]["open"])

        wing_head = self.sign_in("tp-head")
        totals = wing_head.request.get(self.base + "/api/oversight").json()
        self.assertEqual(["Town Planning"], [row["group"] for row in totals["by_wing"]])

        advocate = self.sign_in("advocate-a")
        advocate.locator("#queue-count").filter(has_text="2 of 2").wait_for()
        advocate.goto(self.base + "/register#direction-1")
        advocate.locator("#detail-title").filter(has_text="WP 501/2026").wait_for()
        self.assertTrue(advocate.locator("#record-actions").is_hidden())

        reviewer.click("#sign-out")
        reviewer.wait_for_url("**/signin")
        self.assertEqual(401, reviewer.request.get(self.base + "/api/register").status)


if __name__ == "__main__":
    unittest.main()
