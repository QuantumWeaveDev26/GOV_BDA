"""Local accounts and expiring browser sessions for a loopback pilot rehearsal."""

import argparse
import getpass
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import sys
import time
from collections import deque
from contextlib import closing
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from threading import Lock
from time import monotonic

from register import RegisterError


DEFAULT_PILOT_DB = Path(__file__).resolve().parent / "data" / "pilot.sqlite3"
USERNAME = re.compile(r"[a-z][a-z0-9._-]{2,63}")
OVERSIGHT_ROLES = ("commissioner", "wing_head")
ROLES = ("reviewer", "officer", "panel_advocate", *OVERSIGHT_ROLES)
COOKIE_NAME = "bda_pilot_session"
SESSION_SECONDS = 4 * 60 * 60
LOGIN_WINDOW = 60
LOGIN_LIMIT = 8
ACCOUNT_SCHEMA = """
CREATE TABLE IF NOT EXISTS pilot_accounts (
    username TEXT PRIMARY KEY,
    role TEXT NOT NULL CHECK (role IN ('reviewer', 'officer', 'panel_advocate', 'commissioner', 'wing_head')),
    salt BLOB NOT NULL,
    digest BLOB NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
    wing TEXT,
    CHECK ((role = 'wing_head' AND wing IS NOT NULL AND trim(wing) <> '')
        OR (role <> 'wing_head' AND wing IS NULL))
)
"""


MFA_ENVELOPE_PREFIX = b"KAVACH-MFA-V1:"


def password_digest(password, salt):
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**15, r=8, p=3, maxmem=64 * 1024 * 1024)


def _session_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _mfa_master_key(db_path):
    key_path = Path(db_path).parent / ".mfa-master.key"
    if key_path.is_file():
        raw = key_path.read_bytes()
        if len(raw) == 32:
            return raw
    key = secrets.token_bytes(32)
    key_path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0)
    fd = os.open(key_path, flags, 0o600)
    try:
        os.write(fd, key)
    finally:
        os.close(fd)
    return key


def _keystream(master_key, nonce, length):
    blocks = []
    counter = 0
    while sum(len(b) for b in blocks) < length:
        blocks.append(hmac.new(master_key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest())
        counter += 1
    return b"".join(blocks)[:length]


def protect_mfa_secret(secret_text, db_path, *, force_portable=False):
    """Encrypt an MFA TOTP secret with Windows DPAPI when available, else authenticated local envelope."""
    plaintext = secret_text.encode("utf-8")
    if sys.platform == "win32" and not force_portable:
        try:
            import win32crypt
            return win32crypt.CryptProtectData(plaintext, "BDA MFA", None, None, None, 0)
        except ImportError:
            pass
    master = _mfa_master_key(db_path)
    nonce = secrets.token_bytes(16)
    stream = _keystream(master, nonce, len(plaintext))
    ciphertext = bytes(a ^ b for a, b in zip(plaintext, stream))
    tag = hmac.new(master, MFA_ENVELOPE_PREFIX + nonce + ciphertext, hashlib.sha256).digest()
    return MFA_ENVELOPE_PREFIX + nonce + tag + ciphertext


def unprotect_mfa_secret(blob, db_path):
    """Decrypt a stored MFA secret (supports both Windows DPAPI and cross-platform KAVACH-MFA-V1 envelopes)."""
    if blob.startswith(MFA_ENVELOPE_PREFIX):
        body = blob[len(MFA_ENVELOPE_PREFIX):]
        if len(body) < 49:
            raise RegisterError("Stored MFA secret is corrupted.")
        nonce, tag, ciphertext = body[:16], body[16:48], body[48:]
        master = _mfa_master_key(db_path)
        expected = hmac.new(master, MFA_ENVELOPE_PREFIX + nonce + ciphertext, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected):
            raise RegisterError("Stored MFA secret failed integrity verification.")
        stream = _keystream(master, nonce, len(ciphertext))
        return bytes(a ^ b for a, b in zip(ciphertext, stream)).decode("utf-8")
    if sys.platform == "win32":
        import win32crypt
        return win32crypt.CryptUnprotectData(blob, None, None, None, 0)[1].decode("utf-8")
    raise RegisterError("This MFA secret was encrypted with Windows DPAPI and cannot be read on this platform.")


def has_pilot_accounts(db):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'pilot_accounts'").fetchone() is not None


class PilotAccounts:
    def __init__(self, path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            has_accounts = has_pilot_accounts(db)
            if not has_accounts and db.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'directions'"
            ).fetchone():
                raise RegisterError("Use a separate database for authenticated pilot records.")
            schema = db.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'pilot_accounts'").fetchone()
            legacy = schema and "'panel_advocate'" not in schema["sql"]
            if legacy:
                columns = {item["name"] for item in db.execute("PRAGMA table_info(pilot_accounts)")}
                db.execute("ALTER TABLE pilot_accounts RENAME TO pilot_accounts_legacy")
            db.execute(ACCOUNT_SCHEMA)
            db.execute("""CREATE TABLE IF NOT EXISTS mfa (
                username TEXT PRIMARY KEY, protected_secret BLOB NOT NULL, last_step INTEGER NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS pilot_sessions (
                token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, expires_at REAL NOT NULL
            )""")
            if legacy:
                wing = "wing" if "wing" in columns else "NULL"
                db.execute(f"""
                    INSERT INTO pilot_accounts(username, role, salt, digest, enabled, wing)
                    SELECT username, role, salt, digest, enabled, {wing} FROM pilot_accounts_legacy
                """)
                db.execute("DROP TABLE pilot_accounts_legacy")

    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA busy_timeout = 5000")
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("PRAGMA synchronous = NORMAL")
        return db

    def add(self, username, role, password, *, wing=None):
        if not USERNAME.fullmatch(username):
            raise RegisterError("Use a 3–64 character lowercase username starting with a letter.")
        if role not in ROLES:
            raise RegisterError("Choose a supported pilot role.")
        if role == "wing_head":
            if not isinstance(wing, str) or not 1 <= len(wing.strip()) <= 120:
                raise RegisterError("Supply the exact register wing name for a wing head.")
            wing = wing.strip()
        elif wing is not None:
            raise RegisterError("Only a wing head account can be restricted to a named wing.")
        if not 15 <= len(password) <= 256:
            raise RegisterError("Use a password between 15 and 256 characters.")
        salt = secrets.token_bytes(16)
        digest = password_digest(password, salt)
        try:
            with closing(self.connect()) as db, db:
                db.execute("INSERT INTO pilot_accounts(username, role, salt, digest, wing) VALUES (?, ?, ?, ?, ?)",
                           (username, role, salt, digest, wing))
        except sqlite3.IntegrityError as exc:
            raise RegisterError("This account name is already reserved.") from exc

    def enroll(self, username, secret, code):
        import pyotp

        step = int(time.time()) // 30
        if not self.get(username) or not pyotp.TOTP(secret).verify(code, for_time=step * 30):
            raise RegisterError("Check the account and authenticator code.")
        encrypted = protect_mfa_secret(secret, self.path)
        with closing(self.connect()) as db, db:
            if not db.execute("INSERT OR IGNORE INTO mfa VALUES (?, ?, ?)", (username, encrypted, step)).rowcount:
                raise RegisterError("This account is already enrolled.")

    def second_factor(self, username, code, required):
        import pyotp

        with closing(self.connect()) as db, db:
            row = db.execute("SELECT protected_secret FROM mfa WHERE username=?", (username,)).fetchone()
            if not row:
                return not required
            if not isinstance(code, str) or not re.fullmatch("[0-9]{6}", code):
                return False
            secret = unprotect_mfa_secret(row[0], self.path)
            step = int(time.time()) // 30
            if not pyotp.TOTP(secret).verify(code, for_time=step * 30):
                return False
            return bool(db.execute("UPDATE mfa SET last_step=? WHERE username=? AND last_step<?",
                                   (step, username, step)).rowcount)

    def save_session(self, token, username, expires_at, previous_token=None):
        now = time.time()
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM pilot_sessions WHERE expires_at <= ?", (now,))
            if previous_token:
                db.execute("DELETE FROM pilot_sessions WHERE token_hash = ?", (_session_hash(previous_token),))
            db.execute("INSERT OR REPLACE INTO pilot_sessions(token_hash, username, expires_at) VALUES (?, ?, ?)",
                       (_session_hash(token), username, expires_at))

    def load_session(self, token):
        if not token:
            return None
        now = time.time()
        with closing(self.connect()) as db, db:
            row = db.execute("SELECT username, expires_at FROM pilot_sessions WHERE token_hash = ?",
                             (_session_hash(token),)).fetchone()
            if not row:
                return None
            if row["expires_at"] <= now:
                db.execute("DELETE FROM pilot_sessions WHERE token_hash = ?", (_session_hash(token),))
                return None
            return row["username"], row["expires_at"] - now

    def delete_session(self, token):
        if not token:
            return
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM pilot_sessions WHERE token_hash = ?", (_session_hash(token),))

    def disable(self, username):
        with closing(self.connect()) as db, db:
            result = db.execute("UPDATE pilot_accounts SET enabled = 0 WHERE username = ? AND enabled = 1", (username,))
            if not result.rowcount:
                raise RegisterError("No active account with that username.", status=404)
            db.execute("DELETE FROM pilot_sessions WHERE username = ?", (username,))

    def get(self, username):
        with closing(self.connect()) as db:
            row = db.execute("SELECT username, role, wing FROM pilot_accounts WHERE username = ? AND enabled = 1", (username,)).fetchone()
        return dict(row) if row else None

    def officers(self):
        return self.active_members("officer")

    def advocates(self):
        return self.active_members("panel_advocate")

    def active_members(self, role):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT username FROM pilot_accounts WHERE role = ? AND enabled = 1 ORDER BY username", (role,))
            return [row["username"] for row in rows]

    def authenticate(self, username, password):
        if not isinstance(username, str) or not isinstance(password, str) or not 1 <= len(password) <= 256:
            return None
        with closing(self.connect()) as db:
            row = db.execute("SELECT * FROM pilot_accounts WHERE username = ?", (username.strip().lower(),)).fetchone()
        salt = row["salt"] if row else bytes(16)
        stored = row["digest"] if row else bytes(64)
        verified = hmac.compare_digest(password_digest(password, salt), stored)
        if row and row["enabled"] and verified:
            return row["username"]
        return None


class PilotSessions:
    def __init__(self, accounts, *, require_mfa=False):
        self.require_mfa = require_mfa
        self.accounts = accounts
        self.tokens = {}
        self.failed = deque()
        self.login_lock = Lock()
        self.session_lock = Lock()

    def login(self, username, password, previous_token, code=None):
        with self.login_lock:
            now = monotonic()
            while self.failed and self.failed[0] <= now - LOGIN_WINDOW:
                self.failed.popleft()
            if len(self.failed) >= LOGIN_LIMIT:
                raise RegisterError("Too many unsuccessful attempts. Try again shortly.", status=429)
            username = self.accounts.authenticate(username, password)
            if username is None or not self.accounts.second_factor(username, code, self.require_mfa):
                self.failed.append(now)
                raise RegisterError("Incorrect username or password.", status=401)
        token = secrets.token_urlsafe(32)
        now = monotonic()
        with self.session_lock:
            self.tokens = {key: entry for key, entry in self.tokens.items() if entry[1] > now and key != previous_token}
            self.tokens[token] = (username, now + SESSION_SECONDS)
        if isinstance(self.accounts, PilotAccounts):
            self.accounts.save_session(token, username, time.time() + SESSION_SECONDS, previous_token)
        return token

    def account(self, token):
        if not token:
            return None
        with self.session_lock:
            entry = self.tokens.get(token)
            if entry:
                if entry[1] <= monotonic():
                    self.tokens.pop(token, None)
                    if isinstance(self.accounts, PilotAccounts):
                        self.accounts.delete_session(token)
                    return None
                username = entry[0]
            else:
                username = None
        if username is None and isinstance(self.accounts, PilotAccounts):
            persisted = self.accounts.load_session(token)
            if not persisted:
                return None
            username, remaining = persisted
            with self.session_lock:
                self.tokens[token] = (username, monotonic() + remaining)
        return self.accounts.get(username) if username else None

    def logout(self, token):
        with self.session_lock:
            self.tokens.pop(token, None)
        if isinstance(self.accounts, PilotAccounts):
            self.accounts.delete_session(token)


def cookie_token(header):
    jar = SimpleCookie()
    try:
        jar.load(header or "")
    except CookieError:
        return None
    token = jar.get(COOKIE_NAME)
    return token.value if token else None


def session_cookie(token, *, secure=False):
    suffix = "; Secure" if secure else ""
    return f"{COOKIE_NAME}={token or ''}; Path=/; Max-Age={SESSION_SECONDS if token else 0}; HttpOnly; SameSite=Strict{suffix}"


def setup_roles(accounts):
    """Provision rehearsal identities without default passwords or shared OTP keys."""
    import pyotp
    for username, role in (("mock-commissioner", "commissioner"), ("mock-legal", "reviewer"),
                           ("mock-engineering", "officer"), ("mock-land", "officer")):
        print(f"Staging account {username} ({role})")
        existing = accounts.get(username)
        if existing and existing["role"] != role:
            raise RegisterError("Existing account role differs. Choose a separate staging database.")
        with closing(accounts.connect()) as db:
            if existing and db.execute("SELECT 1 FROM mfa WHERE username=?", (username,)).fetchone():
                print("Already enrolled.")
                continue
        password = getpass.getpass("Pilot password: ")
        if not existing:
            if password != getpass.getpass("Repeat password: "):
                raise RegisterError("Passwords did not match.")
            accounts.add(username, role, password)
        elif not accounts.authenticate(username, password):
            raise RegisterError("Invalid credentials.")
        secret = pyotp.random_base32()
        print("Add this private setup key to your authenticator:", secret)
        accounts.enroll(username, secret, getpass.getpass("Authenticator code: "))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_PILOT_DB)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup-roles")
    add = commands.add_parser("add-user")
    add.add_argument("username")
    add.add_argument("role", choices=ROLES)
    add.add_argument("--wing", help="Exact case-register wing name for a wing head account.")
    enroll = commands.add_parser("enroll-mfa")
    enroll.add_argument("username")
    disable = commands.add_parser("disable-user")
    disable.add_argument("username")
    args = parser.parse_args()
    try:
        accounts = PilotAccounts(args.db)
        if args.command == "setup-roles":
            setup_roles(accounts)
        elif args.command == "enroll-mfa":
            import pyotp
            if not accounts.authenticate(args.username, getpass.getpass("Pilot password: ")):
                raise RegisterError("Invalid credentials.")
            secret = pyotp.random_base32()
            print("Add this private setup key to your authenticator:", secret)
            accounts.enroll(args.username, secret, getpass.getpass("Authenticator code: "))
            print("MFA enabled. Wait for the next code before signing in.")
        elif args.command == "add-user":
            password = getpass.getpass("Pilot password: ")
            if password != getpass.getpass("Repeat password: "):
                raise RegisterError("Passwords did not match.")
            accounts.add(args.username, args.role, password, wing=args.wing)
            print(f"Created {args.role} account {args.username}.")
        else:
            accounts.disable(args.username)
            print(f"Disabled account {args.username}.")
    except RegisterError as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
