"""Loopback-only review prototype. Uploaded PDFs are processed in memory."""

import argparse
import csv
import hashlib
import io
import json
import logging
import os
import re
import secrets
import socket
import sqlite3
import tempfile
import threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import monotonic
from urllib.parse import parse_qs, urlsplit

from ai_extraction import DEFAULT_MODEL, ModelError, OpenAIModel
from case_comparison import compare_cases
from case_report import render_report
from deadline_alerts import DeadlineAlerts
from deadline_calculation import approved_projection, project
from executive_brief import generate_executive_brief
from extraction import MAX_BYTES, OrderError, extract_order, page_texts
from oversight import dashboard
from priority_review import review_priority
from pilot_access import DEFAULT_PILOT_DB, OVERSIGHT_ROLES, PilotAccounts, PilotSessions, cookie_token, has_pilot_accounts, session_cookie
from register import DIRECTION_TYPES, LEGAL_REVIEW_CHOICES, Register, RegisterError, evidence_token, verify_evidence


ROOT = Path(__file__).resolve().parent
REGISTER_PATH = "/api/register"
RECORD_PATH = re.compile(r"/api/register/([1-9][0-9]{0,17})(/events|/deadline-preview|/case-links|/case-comparison|/priority-review|/advocate-access)?")
SOURCE_PATH = re.compile(r"/register/([1-9][0-9]{0,17})/source")
SUPPORT_PATH = re.compile(r"/register/([1-9][0-9]{0,17})/support(?:/([0-9a-f]{64}))?")
REPORT_PATH = re.compile(r"/register/([1-9][0-9]{0,17})/report")
ALERT_PATH = "/api/alerts"
ALERT_ACK_PATH = re.compile(r"/api/alerts/(?:(legal-review)/)?([1-9][0-9]{0,17})/acknowledge")
ALERT_SCAN_SECONDS = 30
MAX_JSON_BYTES = 256 * 1024
STATIC = {
    "/public.js": ("web/public.js", "text/javascript; charset=utf-8"),
    "/integration": ("web/integration.html", "text/html; charset=utf-8"),
    "/efile.schema.json": ("web/efile.schema.json", "application/json"),
    "/": ("web/index.html", "text/html; charset=utf-8"),
    "/register": ("web/register.html", "text/html; charset=utf-8"),
    "/alerts": ("web/alerts.html", "text/html; charset=utf-8"),
    "/oversight": ("web/oversight.html", "text/html; charset=utf-8"),
    "/signin": ("web/signin.html", "text/html; charset=utf-8"),
    "/workspace.css": ("web/workspace.css", "text/css; charset=utf-8"),
    "/workspace.js": ("web/workspace.js", "text/javascript; charset=utf-8"),
    "/styles.css": ("web/styles.css", "text/css; charset=utf-8"),
    "/source.js": ("web/source.js", "text/javascript; charset=utf-8"),
    "/review.js": ("web/review.js", "text/javascript; charset=utf-8"),
    "/register.js": ("web/register.js", "text/javascript; charset=utf-8"),
    "/case-report.js": ("web/case-report.js", "text/javascript; charset=utf-8"),
    "/deadline-preview.js": ("web/deadline-preview.js", "text/javascript; charset=utf-8"),
    "/alerts.js": ("web/alerts.js", "text/javascript; charset=utf-8"),
    "/oversight.js": ("web/oversight.js", "text/javascript; charset=utf-8"),
    "/language.js": ("web/language.js", "text/javascript; charset=utf-8"),
    "/identity.js": ("web/identity.js", "text/javascript; charset=utf-8"),
    "/signin.js": ("web/signin.js", "text/javascript; charset=utf-8"),
    "/sample.pdf": ("fixtures/sample-order.pdf", "application/pdf"),
    "/sample-scan.pdf": ("fixtures/ocr-bilingual.pdf", "application/pdf"),
    "/favicon.svg": ("web/favicon.svg", "image/svg+xml"),
    "/favicon.ico": ("web/favicon.svg", "image/svg+xml"),
    "/fonts/NotoSansKannada-Regular.woff2": ("web/fonts/NotoSansKannada-Regular.woff2", "font/woff2"),
    "/fonts/NotoSansKannada-Bold.woff2": ("web/fonts/NotoSansKannada-Bold.woff2", "font/woff2"),
}


class ReviewServer(ThreadingHTTPServer):
    def __init__(self, address, register, *, pilot=None, model=None, source_dir=None, public_origin=None, contacts=None):
        self.register = register
        self.alerts = DeadlineAlerts(register)
        self.next_alert_scan = 0
        self.delivery_worker = None
        self.model = model
        self.pilot = pilot
        self.contacts = contacts
        self.public_origin = public_origin.rstrip("/") if public_origin else None
        parsed_origin = urlsplit(self.public_origin) if self.public_origin else None
        if parsed_origin and (parsed_origin.scheme not in {"http", "https"} or not parsed_origin.netloc):
            raise RegisterError("Public origin must be an http:// or https:// URL.")
        self.public_host = parsed_origin.netloc if parsed_origin else None
        self.is_https = bool(parsed_origin and parsed_origin.scheme == "https")
        if source_dir is not None and pilot is None:
            raise RegisterError("Order retention requires authenticated pilot mode.")
        self.source_dir = source_dir
        if source_dir is not None:
            source_dir.mkdir(parents=True, exist_ok=True)
        with closing(register.connect()) as db:
            if pilot is None and has_pilot_accounts(db):
                raise RegisterError("Open this database in authenticated pilot mode.")
        if pilot and pilot.accounts.path.resolve() != register.path.resolve():
            raise RegisterError("Pilot accounts and records must use the same database.")
        self.evidence_secret = secrets.token_bytes(32)
        super().__init__(address, ReviewHandler)

    def service_actions(self):
        now = monotonic()
        if now >= self.next_alert_scan:
            self.next_alert_scan = now + ALERT_SCAN_SECONDS
            try:
                self.alerts.scan()
                if self.contacts and not (self.delivery_worker and self.delivery_worker.is_alive()):
                    self.delivery_worker = threading.Thread(target=self.deliver_deadlines, daemon=True)
                    self.delivery_worker.start()
            except sqlite3.OperationalError:
                logging.getLogger(__name__).warning("The local deadline alert scan could not run. It will retry.")
            except Exception:
                logging.getLogger(__name__).warning("Notification delivery failed during alert scan; sandbox fallback preserved.")

    def deliver_deadlines(self):
        try:
            from notification_delivery import deliver_with_fallback
            deliver_with_fallback(self.register, self.contacts)
        except Exception:
            logging.getLogger(__name__).warning("Deadline delivery interrupted. Check notification logs.")

    def dispatch_assignment_notice(self, record_id, actor):
        if not self.contacts:
            return
        def _send():
            try:
                from notification_delivery import notify_assignment
                record = self.register.get(record_id)
                notify_assignment(self.register, self.contacts, record, actor=actor, public_origin=self.public_origin)
            except Exception:
                logging.getLogger(__name__).warning("Assignment email notification failed for direction %s.", record_id)
        threading.Thread(target=_send, daemon=True).start()


class ReviewHandler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def valid_host(self):
        port = self.server.server_port
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if self.server.public_host:
            allowed.add(self.server.public_host)
        return self.headers.get("Host") in allowed

    def respond(self, status, body, content_type, headers=()):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-src blob:; object-src 'none'; base-uri 'none'")
        if self.server.is_https:
            self.send_header("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def json(self, status, body, headers=()):
        self.respond(status, json.dumps(body, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", headers)

    def redirect(self, path):
        self.respond(303, b"", "text/plain", (("Location", path),))

    def token(self):
        return cookie_token(self.headers.get("Cookie"))

    def require_account(self, *, reviewer=False, case_access=False):
        if not self.server.pilot:
            return None
        account = self.server.pilot.account(self.token())
        if not account:
            raise RegisterError("Sign in to the local pilot.", status=401)
        if reviewer and account["role"] != "reviewer":
            raise RegisterError("This action requires a reviewer account.", status=403)
        if case_access and account["role"] in OVERSIGHT_ROLES:
            raise RegisterError("This account can access the aggregate dashboard.", status=403)
        return account

    @staticmethod
    def officer_scope(account):
        return account["username"] if account and account["role"] == "officer" else None

    def record_scope(self, account):
        return {"officer": self.officer_scope(account),
                "advocate": account["username"] if account and account["role"] == "panel_advocate" else None}

    def require_alert_account(self):
        account = self.require_account(case_access=True)
        if account and account["role"] == "panel_advocate":
            raise RegisterError("Panel advocate access is limited to assigned cases.", status=403)
        return account

    def require_active_officer(self, username):
        if not isinstance(username, str) or username not in self.server.pilot.accounts.officers():
            raise RegisterError("Assign the direction to an active officer account.")

    def _handle_public_orders(self, match):
        from public_orders import INDEX
        orders = json.loads(INDEX.read_text(encoding="utf8")) if INDEX.is_file() else []
        if not match.group(1):
            self.json(200, orders)
            return
        row = next((r for r in orders if r["cnr"] == match.group(1)), None)
        if row:
            pdf = INDEX.parent / (match.group(1) + ".pdf")
            if row.get("portal") and re.fullmatch("[0-9a-f]{64}", row["digest"]):
                pdf = INDEX.parent / "official" / (row["digest"] + ".pdf")
            if pdf.is_file():
                data = pdf.read_bytes()
                if hashlib.sha256(data).hexdigest() == row["digest"]:
                    if match.group(2):
                        from integrations import public_preview
                        item = next((d for d in row["directions"] if d["candidate_id"] == match.group(2)), None)
                        if not item:
                            raise RegisterError("Direction unavailable.", status=404)
                        name = f"BDA-preview-{row['cnr']}-{match.group(2)}.json"
                        self.json(200, public_preview(row, item),
                                  (("Content-Disposition", f'attachment; filename="{name}"'),))
                        return
                    self.respond(200, data, "application/pdf")
                    return
        raise RegisterError("Public order unavailable or changed.", status=404)

    def _handle_eoffice_export(self, match):
        account = self.require_account(reviewer=True)
        if not account and match.group(2) not in {"efile", "preview"}:
            raise RegisterError("Pilot sign-in required.", status=403)
        record = self.server.register.get(int(match.group(1)))
        if match.group(2) == "preview":
            from integrations import nic_preview
            self.json(200, nic_preview(record))
            return
        if match.group(2):
            from integrations import handoff
            kind = match.group(2)
            packet = handoff(record, kind)
            if not account:
                packet["mode"] = "demo-preview-only"
            self.json(200, packet, (("Content-Disposition", f'attachment; filename="BDA-{kind}.json"'),))
            return
        from datetime import datetime
        from register import IST
        from oversight import case_age
        from executive_brief import contempt_risk
        today = datetime.now(IST).date()
        record["case_age_days"] = case_age(record["case_filed_date"], today)[0]
        record["linked_contempt"] = any(link["kind"] == "contempt" and not link["withdrawn_at"]
                                          for link in record["case_links"])
        decision = record.get("legal_review", {}).get("choice")
        action = {"comply": "Comply", "extension": "Seek Extension", "appeal": "Appeal"}.get(decision)
        packet = {"schema": "BDA-staging-v1", "direction": record, "action_type": action,
                  "archive_entry": self.server.register.court_import(record["document_sha256"]),
                  "contempt_risk": contempt_risk(record, today), "as_of": today.isoformat(),
                  "document_reviews": self.server.register.reviews(record["document_sha256"])}
        self.json(200, packet, (("Content-Disposition", 'attachment; filename="BDA-direction.json"'),))

    def _handle_pilot_page_access(self):
        if self.server.pilot and self.path in {"/", "/register", "/alerts", "/oversight", "/signin", "/sample.pdf", "/sample-scan.pdf"}:
            account = self.server.pilot.account(self.token())
            if self.path == "/signin" and account:
                self.redirect("/oversight" if account["role"] in OVERSIGHT_ROLES else "/register")
                return True
            if self.path != "/signin" and not account:
                self.redirect("/signin")
                return True
            if self.path in {"/", "/register", "/alerts"} and account["role"] in OVERSIGHT_ROLES:
                self.redirect("/oversight")
                return True
            if self.path == "/" and account["role"] == "officer":
                self.redirect("/register")
                return True
            if self.path in {"/", "/alerts"} and account["role"] == "panel_advocate":
                self.redirect("/register")
                return True
            if self.path in {"/sample.pdf", "/sample-scan.pdf"} and account["role"] != "reviewer":
                raise RegisterError("This action requires a reviewer account.", status=403)
        elif self.path == "/signin":
            self.redirect("/")
            return True
        return False

    def do_GET(self):
        if not self.valid_host():
            self.json(403, {"error": "Open this prototype using its local address."})
            return
        if self.path == "/healthz":
            self.json(200, {"status": "ok"})
            return
        record_path = RECORD_PATH.fullmatch(self.path)
        report_path = REPORT_PATH.fullmatch(self.path)
        path, _, query = self.path.partition("?")
        try:
            public = re.fullmatch(r"/api/public-orders(?:/(KAHC01[0-9]{10})(?:/efile/(D[0-9]{1,5}))?)?", self.path)
            if public and not self.server.pilot:
                self._handle_public_orders(public)
                return
            export = re.fullmatch(r"/api/eoffice/([1-9][0-9]{0,17})(?:/(efile|draft|legal-record|preview))?", self.path)
            if export:
                self._handle_eoffice_export(export)
                return
            source_path = SOURCE_PATH.fullmatch(self.path)
            support_path = SUPPORT_PATH.fullmatch(self.path)
            if support_path and support_path.group(2):
                self.require_account(reviewer=True)
                self.send_retained_pdf(self.support_directory(int(support_path.group(1))), support_path.group(2))
                return
            if source_path:
                account = self.require_account(reviewer=True)
                record = self.server.register.get(int(source_path.group(1)))
                source_dir = self.server.source_dir
                digest = record["document_sha256"]
                if account is None or source_dir is None or not re.fullmatch(r"[0-9a-f]{64}", digest):
                    raise RegisterError("No retained order is available.", status=404)
                self.send_retained_pdf(source_dir, digest)
                return
            if report_path:
                account = self.require_account(reviewer=True)
                self.respond(200, render_report(self.server.register, int(report_path.group(1)), account).encode("utf-8"),
                             "text/html; charset=utf-8")
                return
            if self.path == "/api/session":
                self._handle_session_info()
                return
            if path == "/api/reviews/pending":
                self._handle_pending_reviews()
                return
            pending_pdf = re.fullmatch(r"/api/reviews/pending/([0-9a-f]{64})/pdf", path)
            if pending_pdf:
                self.require_account(reviewer=True)
                if self.server.source_dir is None:
                    raise RegisterError("No retained order is available.", status=404)
                self.send_retained_pdf(self.server.source_dir, pending_pdf.group(1))
                return
            if path == "/api/calendar.ics":
                self._handle_calendar_ics()
                return
            if path == "/api/register/export.csv":
                self._handle_register_csv(query)
                return
            if self.path == REGISTER_PATH:
                account = self.require_account(case_access=True)
                self.json(200, {"directions": self.server.register.list(
                    **self.record_scope(account), include_legal_review=account is None or account["role"] == "reviewer",
                )})
                return
            if self.path == ALERT_PATH:
                self.json(200, {"alerts": self.server.alerts.list(self.require_alert_account())})
                return
            if record_path and not record_path.group(2):
                self._handle_record_get(int(record_path.group(1)))
                return
            if path == "/api/oversight":
                account = self.require_account()
                try:
                    filters = parse_qs(query, keep_blank_values=True, max_num_fields=5)
                except ValueError as exc:
                    raise RegisterError("Choose no more than five dashboard filters.", status=400) from exc
                self.json(200, dashboard(self.server.register, account, filters))
                return
            if self._handle_pilot_page_access():
                return
        except RegisterError as exc:
            self.json(exc.status, {"error": str(exc)})
            return
        except sqlite3.OperationalError:
            self.json(503, {"error": "The local case register is temporarily unavailable."})
            return
        resource = STATIC.get(self.path)
        if resource is None:
            self.json(404, {"error": "Page not found."})
            return
        filename, content_type = resource
        self.respond(200, (ROOT / filename).read_bytes(), content_type)

    def _handle_pending_reviews(self):
        self.require_account(reviewer=True)
        items = self.server.register.pending_reviews(limit=50)
        source_dir = self.server.source_dir
        for item in items:
            digest = item["digest"]
            has_pdf = bool(source_dir and re.fullmatch(r"[0-9a-f]{64}", digest) and (source_dir / f"{digest}.pdf").is_file())
            item["has_retained_pdf"] = has_pdf
            if has_pdf:
                item["pdf_url"] = f"/api/reviews/pending/{digest}/pdf"
        self.json(200, {"count": len(items), "pending": items})

    def _handle_calendar_ics(self):
        account = self.require_account()
        data = dashboard(self.server.register, account, {})
        entries = data.get("entries") or []
        from datetime import date as dt_date, timedelta as dt_delta

        def _ics_escape(val):
            return str(val or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//KAVACH//BDA Court Compliance Calendar//EN",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
            "X-WR-CALNAME:KAVACH BDA Court Deadlines",
            "X-WR-TIMEZONE:Asia/Kolkata",
        ]
        for item in entries:
            if item.get("due_state") == "closed":
                continue
            due = item.get("due_date")
            if due:
                start = dt_date.fromisoformat(due)
                end = start + dt_delta(days=1)
                summary = f"[BDA Compliance] {item['case_reference']} · {item['wing']}"
                desc = (
                    f"Case: {item['case_reference']}\n"
                    f"Wing: {item['wing']}\n"
                    f"Officer: {item.get('officer') or 'Unassigned'}\n"
                    f"Layout: {item.get('layout_name') or 'N/A'}\n"
                    f"Status: {item['due_state']}\n\n"
                    f"{item.get('direction', '')[:400]}"
                )
                lines.extend([
                    "BEGIN:VEVENT",
                    f"UID:kavach-direction-{item['id']}-compliance@bda.karnataka.gov.in",
                    f"DTSTART;VALUE=DATE:{start.strftime('%Y%m%d')}",
                    f"DTEND;VALUE=DATE:{end.strftime('%Y%m%d')}",
                    f"SUMMARY:{_ics_escape(summary)}",
                    f"DESCRIPTION:{_ics_escape(desc)}",
                    "BEGIN:VALARM",
                    "ACTION:DISPLAY",
                    "DESCRIPTION:BDA court compliance deadline in 7 days",
                    "TRIGGER:-P7D",
                    "END:VALARM",
                    "BEGIN:VALARM",
                    "ACTION:DISPLAY",
                    "DESCRIPTION:BDA court compliance deadline tomorrow",
                    "TRIGGER:-P1D",
                    "END:VALARM",
                    "END:VEVENT",
                ])
            legal = item.get("legal_review") or {}
            if legal.get("review_by"):
                lstart = dt_date.fromisoformat(legal["review_by"])
                lend = lstart + dt_delta(days=1)
                lines.extend([
                    "BEGIN:VEVENT",
                    f"UID:kavach-direction-{item['id']}-legal@bda.karnataka.gov.in",
                    f"DTSTART;VALUE=DATE:{lstart.strftime('%Y%m%d')}",
                    f"DTEND;VALUE=DATE:{lend.strftime('%Y%m%d')}",
                    f"SUMMARY:{_ics_escape('[BDA Legal Review] ' + item['case_reference'])}",
                    f"DESCRIPTION:{_ics_escape('Legal Cell decision deadline for ' + item['case_reference'])}",
                    "END:VEVENT",
                ])
        lines.append("END:VCALENDAR")
        body = ("\r\n".join(lines) + "\r\n").encode("utf-8")
        self.respond(
            200,
            body,
            "text/calendar; charset=utf-8",
            (("Content-Disposition", 'attachment; filename="KAVACH-BDA-deadlines.ics"'),),
        )

    def _handle_register_csv(self, query):
        account = self.require_account(case_access=True)
        try:
            params = parse_qs(query, keep_blank_values=False, max_num_fields=5)
        except ValueError as exc:
            raise RegisterError("Invalid export filter parameters.", status=400) from exc
        wing_filter = params.get("wing", [None])[0]
        rows = self.server.register.list(
            **self.record_scope(account),
            wing=wing_filter,
            include_legal_review=account is None or account["role"] == "reviewer",
        )
        def _safe_cell(value):
            text = "" if value is None else str(value)
            return ("'" + text) if text[:1] in ("=", "+", "-", "@") else text

        buf = io.StringIO()
        buf.write("\ufeff")  # UTF-8 BOM for clean Kannada rendering in Microsoft Excel
        writer = csv.writer(buf)
        writer.writerow([
            "ID", "Case Reference", "Wing", "Assigned Officer", "Direction Type",
            "Layout Name", "Due Date (IST)", "Due State", "Status", "Linked Contempt",
            "Direction Excerpt", "Updated At (UTC)",
        ])
        for row in rows:
            writer.writerow([
                row["id"], _safe_cell(row["case_reference"]), _safe_cell(row["wing"]),
                _safe_cell(row.get("officer") or ""), _safe_cell(DIRECTION_TYPES.get(row["direction_type"], row["direction_type"])),
                _safe_cell(row.get("layout_name") or ""), _safe_cell(row.get("due_date") or "Unconfirmed"),
                _safe_cell(row["due_state"]), _safe_cell(row["status"]),
                "Yes" if row.get("linked_contempt") else "No",
                _safe_cell(row["direction"]), _safe_cell(row["updated_at"]),
            ])
        self.respond(
            200,
            buf.getvalue().encode("utf-8"),
            "text/csv; charset=utf-8",
            (("Content-Disposition", 'attachment; filename="KAVACH-BDA-register.csv"'),),
        )

    def _handle_session_info(self):
        account = self.require_account()
        accounts = self.server.pilot.accounts if account and account["role"] == "reviewer" else None
        ai_available = self.server.model is not None and (not account or bool(accounts))
        ai_brief_available = self.server.model is not None and (
            not account or account["role"] in {"reviewer", "commissioner", "wing_head"}
        )
        self.json(200, {"mode": "pilot" if account else "demo", "account": account,
                        "officers": accounts.officers() if accounts else [],
                        "advocates": accounts.advocates() if accounts else [], "direction_types": DIRECTION_TYPES,
                        "legal_review_choices": LEGAL_REVIEW_CHOICES if not account or accounts else {},
                        "ai_available": ai_available, "priority_review_available": ai_available,
                        "ai_brief_available": ai_brief_available,
                        "verified_layouts_available": True})

    def _handle_record_get(self, record_id):
        account = self.require_account(case_access=True)
        record = self.server.register.get(record_id, **self.record_scope(account))
        if self.server.source_dir and account and account["role"] == "reviewer":
            record["support_upload_url"] = f'/register/{record["id"]}/support'
            digest = record["document_sha256"]
            if re.fullmatch(r"[0-9a-f]{64}", digest) and (self.server.source_dir / (digest + ".pdf")).is_file():
                record["retained_source_url"] = f'/register/{record["id"]}/source'
        self.json(200, record)

    def _handle_court_intake(self):
        from staging_intake import ARCHIVE, court_orders, download_pdf, order_prefix, valid_key
        if not self.require_account(reviewer=True):
            raise RegisterError("Sign in as a Legal Cell reviewer.", status=403)
        body = self.read_json()
        cnr, year = body.get("cnr"), body.get("year")
        try:
            if self.path.endswith("/official"):
                from urllib.parse import urlsplit
                url = body.get("url")
                if not isinstance(url, str) or len(url) > 2048 or urlsplit(url).netloc not in {
                    "judiciary.karnataka.gov.in", "ecourts.gov.in", "judgments.ecourts.gov.in",
                    "hcservices.ecourts.gov.in", "karnatakajudiciary.kar.nic.in"
                }:
                    raise RegisterError("Choose a public Karnataka High Court or eCourts PDF link.")
                self.respond(200, download_pdf(url), "application/pdf")
            elif self.path.endswith("/respondent"):
                from staging_intake import bda_orders
                self.json(200, {"matches": list(bda_orders(year).values())})
            elif self.path.endswith("/search"):
                self.json(200, court_orders(cnr, year))
            else:
                key = body.get("key")
                if not valid_key(key, order_prefix(cnr, year)):
                    raise RegisterError("Invalid archive order.")
                data = download_pdf(f"https://{ARCHIVE}/{key}")
                if body.get("respondent_search") is True:
                    from staging_intake import bda_orders
                    entry = bda_orders(year).get(key)
                    if not entry:
                        raise RegisterError("This order is missing from the current respondent index.")
                    self.server.register.log_import(hashlib.sha256(data).hexdigest(), entry)
                self.respond(200, data, "application/pdf")
        except OSError as exc:
            raise RegisterError("Court archive unavailable. Retry or upload a certified copy.", status=502) from exc
        except ValueError as exc:
            raise RegisterError(str(exc)) from exc

    def _handle_oversight_brief(self):
        account = self.require_account()
        if account and account["role"] == "panel_advocate":
            raise RegisterError("Panel advocate access is limited to assigned cases.", status=403)
        payload = self.read_json()
        raw_filters = payload.get("filters") or {}
        if not isinstance(raw_filters, dict) or len(raw_filters) > 5:
            raise RegisterError("Provide valid dashboard filters for the compliance brief.", status=400)
        query_filters = {}
        for key, value in raw_filters.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise RegisterError("Dashboard filters must be text.", status=400)
            if value:
                query_filters[key] = [value]
        use_ai = bool(payload.get("use_openai"))
        if use_ai:
            if not self.server.model:
                raise RegisterError("OpenAI executive brief is disabled on this server.")
            if account and account["role"] not in {"reviewer", "commissioner", "wing_head"}:
                raise RegisterError("This account cannot request an OpenAI executive brief.", status=403)
            if payload.get("confirmed_public_or_synthetic") is not True:
                raise RegisterError("Confirm that this register view contains only public or synthetic records.")
        summary = dashboard(self.server.register, account, query_filters)
        self.json(200, generate_executive_brief(
            summary, model=self.server.model if use_ai else None, language=payload.get("language", "en"),
        ))

    def _handle_record_post(self, route):
        record_id, action = int(route.group(1)), route.group(2)
        if action == "/deadline-preview":
            self.require_account(reviewer=True)
            record = self.server.register.get(record_id)
            self.json(200, project(record["evidence"], self.read_json()))
        elif action == "/events":
            self.add_event(record_id, self.require_account(case_access=True))
        elif action == "/case-links":
            account = self.require_account(reviewer=True)
            payload = self.read_json()
            if account:
                payload["actor"] = account["username"]
            self.json(200, self.server.register.update_case_link(record_id, payload))
        elif action == "/case-comparison":
            self.require_account(reviewer=True)
            if not self.server.model:
                raise RegisterError("OpenAI case comparison is disabled on this server.")
            self.json(200, compare_cases(self.server.register, record_id, self.read_json(), self.server.model))
        elif action == "/priority-review":
            self.require_account(reviewer=True)
            if not self.server.model:
                raise RegisterError("OpenAI priority review is disabled on this server.")
            if self.read_json().get("confirmed_public_or_synthetic") is not True:
                raise RegisterError("Confirm that this record is public or synthetic.")
            self.json(200, review_priority(self.server.register.get(record_id), self.server.model))
        elif action == "/advocate-access":
            account = self.require_account(reviewer=True)
            if not account:
                raise RegisterError("Advocate assignments require a signed-in pilot reviewer.", status=403)
            grants = self.server.register.update_advocate_access(record_id, self.read_json(), account["username"])
            self.json(200, {"case_advocates": grants})
        else:
            self.json(404, {"error": "Endpoint not found."})

    def do_POST(self):
        host = self.headers.get("Host")
        expected_origins = {f"http://{host}"}
        if self.server.public_origin:
            expected_origins.add(self.server.public_origin)
        origin = self.headers.get("Origin")
        if not self.valid_host() or (origin not in expected_origins and (origin or self.server.pilot)):
            self.json(403, {"error": "Open this prototype using its local address."})
            return
        try:
            support_path = SUPPORT_PATH.fullmatch(self.path)
            if self.path in {"/api/court/search", "/api/court/download", "/api/court/respondent", "/api/court/official"}:
                self._handle_court_intake()
                return
            if self.path == "/api/limitation":
                from register import limitation_projection
                self.require_account(reviewer=True)
                self.json(200, limitation_projection(self.read_json()))
                return
            if self.path == "/api/source-page":
                from source_view import page_preview
                self.require_account(reviewer=True)
                number = self.headers.get("X-BDA-Page", "")
                if not re.fullmatch("[1-9][0-9]{0,2}", number):
                    raise OrderError("Choose a valid page.")
                data = self.read_body("application/pdf", MAX_BYTES, "Choose a PDF.", "Choose a PDF up to 20 MB.")
                self.json(200, page_preview(data, int(number)))
                return
            if self.path == "/api/reviews":
                account = self.require_account(reviewer=True)
                payload = self.read_json()
                digest, candidate = verify_evidence(self.server.evidence_secret, payload)
                actor = account["username"] if account else "Legal Cell reviewer"
                self.json(201, self.server.register.save_review(digest, candidate, actor, payload))
                return
            if support_path and support_path.group(2) is None:
                self.require_account(reviewer=True)
                directory = self.support_directory(int(support_path.group(1)))
                data = self.read_body("application/pdf", MAX_BYTES, "Choose a PDF.", "Choose a PDF up to 20 MB.")
                page_texts(data)
                digest = hashlib.sha256(data).hexdigest()
                self.retain_pdf(directory, digest, data)
                self.json(201, {"reference": f"{self.path}/{digest}"})
            elif self.server.pilot and self.path == "/api/login":
                payload = self.read_json()
                token = self.server.pilot.login(payload.get("username"), payload.get("password"), self.token(), payload.get("code"))
                self.json(200, {"signed_in": True}, (("Set-Cookie", session_cookie(token, secure=self.server.is_https)),))
            elif self.server.pilot and self.path == "/api/logout":
                self.server.pilot.logout(self.token())
                self.json(200, {"signed_out": True}, (("Set-Cookie", session_cookie(None, secure=self.server.is_https)),))
            elif self.path == "/api/extract":
                self.require_account(reviewer=True)
                self.extract()
            elif self.path == REGISTER_PATH:
                self.add_direction(self.require_account(reviewer=True))
            elif self.path == "/api/oversight/brief":
                self._handle_oversight_brief()
            elif self.path == "/api/deadlines/preview":
                self.require_account(reviewer=True)
                payload = self.read_json()
                _, candidate = verify_evidence(self.server.evidence_secret, payload)
                self.json(200, project(candidate, payload))
            else:
                route = RECORD_PATH.fullmatch(self.path)
                alert_action = ALERT_ACK_PATH.fullmatch(self.path)
                if alert_action:
                    self.json(200, self.server.alerts.acknowledge(
                        int(alert_action.group(2)), self.require_alert_account(), legal_review=bool(alert_action.group(1)),
                    ))
                elif route and route.group(2):
                    self._handle_record_post(route)
                else:
                    self.json(404, {"error": "Endpoint not found."})
        except RegisterError as exc:
            self.json(exc.status, {"error": str(exc)})
        except OrderError as exc:
            self.json(422, {"error": str(exc)})
        except socket.timeout:
            self.json(408, {"error": "The request timed out. Try again."})
        except sqlite3.OperationalError:
            self.json(503, {"error": "The local case register is temporarily unavailable."})

    def read_body(self, content_type, limit, format_message, size_message):
        if self.headers.get_content_type() != content_type:
            raise RegisterError(format_message, status=415)
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if not 1 <= length <= limit:
            raise RegisterError(size_message, status=413)
        data = self.rfile.read(length)
        if len(data) != length:
            raise RegisterError("The request ended early. Try again.", status=400)
        return data

    def read_json(self):
        data = self.read_body("application/json", MAX_JSON_BYTES, "The request must contain JSON.", "The register request is too large or empty.")
        try:
            payload = json.loads(data)
        except (ValueError, RecursionError) as exc:
            raise RegisterError("The request could not be read as JSON.", status=400) from exc
        if not isinstance(payload, dict):
            raise RegisterError("The register request must contain a JSON object.", status=400)
        try:
            json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (ValueError, RecursionError) as exc:
            raise RegisterError("The register request contains an unsupported value.", status=400) from exc
        return payload

    def extract(self):
        data = self.read_body("application/pdf", MAX_BYTES, "The request must contain a PDF.", "Choose a PDF up to 20 MB.")
        use_ai = self.headers.get("X-BDA-Use-OpenAI") == "yes"
        ocr_mode = self.headers.get("X-BDA-Local-OCR")
        local_ocr = ocr_mode in ("yes", "full")
        if local_ocr and use_ai:
            raise OrderError("Choose a single OCR provider.")
        if use_ai and self.server.model is None:
            raise RegisterError("OpenAI suggestions are disabled on this server.", status=422)
        raw_scan_page = self.headers.get("X-BDA-Scan-Page")
        if raw_scan_page is not None and not re.fullmatch(r"[1-9][0-9]{0,2}", raw_scan_page):
            raise OrderError("Enter one PDF page number for image transcription.")
        report = extract_order(data, local_ocr=local_ocr, full_ocr=ocr_mode == "full", model=self.server.model if use_ai else None,
                               scan_page=int(raw_scan_page) if raw_scan_page is not None else None)
        entry = self.server.register.court_import(report["document_sha256"])
        if not entry and not self.server.pilot:
            from public_orders import INDEX
            if INDEX.is_file():
                for row in json.loads(INDEX.read_text(encoding="utf8")):
                    if row.get("portal") and row["digest"] == report["document_sha256"]:
                        entry = {key: row[key] for key in ("case_number", "cnr", "disposal_date", "portal")}
                        break
        if entry:
            report["archive_entry"] = entry
            report["structured_order"].update(case_number=entry["case_number"], disposal_date=entry["disposal_date"],
                                               disposal_date_source=entry.get("portal", "public_archive"))
        for candidate in report["candidates"]:
            candidate["evidence_token"] = evidence_token(self.server.evidence_secret, report["document_sha256"], candidate)
        if self.server.source_dir:
            self.retain_pdf(self.server.source_dir, report["document_sha256"], data)
        report["review_history"] = self.server.register.reviews(report["document_sha256"])
        self.json(200, report)

    def support_directory(self, record_id):
        if self.server.source_dir is None:
            raise RegisterError("Document retention is disabled.", status=404)
        self.server.register.get(record_id)
        return self.server.source_dir / "support" / str(record_id)

    def send_retained_pdf(self, directory, digest):
        try:
            data = (directory / (digest + ".pdf")).read_bytes()
        except FileNotFoundError as exc:
            raise RegisterError("No retained PDF is available.", status=404) from exc
        if hashlib.sha256(data).hexdigest() != digest:
            raise RegisterError("The retained PDF failed its integrity check.", status=503)
        self.respond(200, data, "application/pdf")

    @staticmethod
    def retain_pdf(directory, digest, data):
        pending_path = None
        try:
            directory.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=directory, delete=False) as pending:
                pending_path = Path(pending.name)
                pending.write(data)
            pending_path.replace(directory / (digest + ".pdf"))
        except OSError as exc:
            raise RegisterError("The PDF could not be retained.", status=503) from exc
        finally:
            if pending_path is not None:
                pending_path.unlink(missing_ok=True)

    def add_direction(self, account):
        payload = self.read_json()
        if account:
            self.require_active_officer(payload.get("officer"))
            payload["reviewer"] = account["username"]
        digest, candidate = verify_evidence(self.server.evidence_secret, payload)
        calculation = approved_projection(candidate, payload)
        record_id, created = self.server.register.add(payload, digest, candidate, deadline_calculation=calculation, require_review=bool(account))
        if created:
            self.server.dispatch_assignment_notice(record_id, payload.get("reviewer") or "Legal Cell")
        self.json(201 if created else 200, {"id": record_id, "created": created})

    def add_event(self, record_id, account):
        if account and account["role"] == "panel_advocate":
            raise RegisterError("Panel advocate access is read-only.", status=403)
        payload = self.read_json()
        reference = payload.get("evidence_reference")
        if isinstance(reference, str) and reference.strip().startswith("/register/"):
            match = SUPPORT_PATH.fullmatch(reference.strip())
            if not account or account["role"] != "reviewer":
                raise RegisterError("Only a reviewer can link a retained supporting PDF.", status=403)
            if not match or int(match.group(1)) != record_id or not match.group(2):
                raise RegisterError("Choose a supporting PDF retained for this direction.")
            if not (self.support_directory(record_id) / (match.group(2) + ".pdf")).is_file():
                raise RegisterError("The supporting PDF is unavailable.")
        officer = self.officer_scope(account)
        if officer and payload.get("action") != "progress":
            raise RegisterError("Officers can record progress on assigned directions. A reviewer must approve other actions.", status=403)
        if account:
            payload["actor"] = account["username"]
            if payload.get("action") == "assign":
                self.require_active_officer(payload.get("officer"))
        calculation = None
        if payload.get("action") == "deadline" and payload.get("deadline_projection") is not None:
            record = self.server.register.get(record_id, officer)
            calculation = approved_projection(record["evidence"], payload)
        result = self.server.register.record_event(record_id, payload, officer, deadline_calculation=calculation)
        if payload.get("action") == "assign":
            self.server.dispatch_assignment_notice(record_id, payload.get("actor") or "Legal Cell")
        self.json(200, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=os.environ.get("KAVACH_HOST", "127.0.0.1"),
                        help="Bind address (default 127.0.0.1; use 0.0.0.0 inside a container behind Nginx TLS).")
    parser.add_argument("--port", type=int, default=int(os.environ.get("KAVACH_PORT", "8765")))
    parser.add_argument("--public-origin", default=os.environ.get("KAVACH_PUBLIC_ORIGIN"),
                        help="Public HTTPS origin when deployed behind Nginx (e.g. https://kavach.example.in).")
    parser.add_argument("--contacts", type=Path, default=(Path(os.environ["BDA_CONTACTS_FILE"]) if os.environ.get("BDA_CONTACTS_FILE") else None),
                        help="Optional JSON contacts map for live SMTP/Resend email delivery with sandbox fallback.")
    parser.add_argument("--ai-model", metavar="MODEL", nargs="?", const=DEFAULT_MODEL,
                        help="Enable optional OpenAI suggestions for approved PDFs. Requires OPENAI_API_KEY.")
    parser.add_argument("--check-openai", action="store_true",
                        help="Check OpenAI with a fixed message before starting the AI-enabled server.")
    parser.add_argument("--source-dir", type=Path, help="Retain permitted public/sample pilot PDFs by SHA-256.")
    parser.add_argument("--require-mfa", action="store_true")
    storage = parser.add_mutually_exclusive_group()
    storage.add_argument("--register-db", type=Path, help="SQLite path for a local demo register.")
    storage.add_argument("--pilot-db", type=Path, nargs="?", const=DEFAULT_PILOT_DB, help="Enable local sign-in using a separate SQLite pilot database.")
    args = parser.parse_args()
    if args.pilot_db and args.ai_model:
        parser.error("External model processing is disabled for the authenticated pilot.")
    if args.check_openai and not args.ai_model:
        parser.error("Use --check-openai with --ai-model.")
    try:
        contacts = json.loads(args.contacts.read_text(encoding="utf-8-sig")) if args.contacts else None
        pilot = PilotSessions(PilotAccounts(args.pilot_db), require_mfa=args.require_mfa) if args.pilot_db else None
        register = Register(args.pilot_db or args.register_db or ROOT / "data" / "register.sqlite3")
        model = OpenAIModel(args.ai_model) if args.ai_model else None
        server = ReviewServer((args.host, args.port), register, pilot=pilot, model=model, source_dir=args.source_dir,
                              public_origin=args.public_origin, contacts=contacts)
    except (RegisterError, ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
    try:
        with server:
            if args.check_openai:
                model.check_connection()
                print(f"OpenAI accepted a structured test request on {model.name}.", flush=True)
            print(f"BDA order review is listening at http://{args.host}:{server.server_port}", flush=True)
            server.serve_forever()
    except ModelError as exc:
        parser.exit(1, f"{exc}\n")
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
