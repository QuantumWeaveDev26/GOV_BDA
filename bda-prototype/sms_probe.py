"""Operator-only probe. No register input, custom text, OTP or automatic retries."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3

from botocore.exceptions import BotoCoreError, ClientError
import sns_sms
from register import timestamp

TEXT = "KAVACH connectivity test. This is a synthetic SMS. No action is required."


def check(sns, number):
    if not re.fullmatch(r"\+91[6-9][0-9]{9}", number):
        raise ValueError("Expected an approved Indian mobile number")
    sandbox = sns.get_sms_sandbox_account_status()["IsInSandbox"]
    numbers = sns.list_sms_sandbox_phone_numbers()["PhoneNumbers"] if sandbox else []
    verified = any(x["PhoneNumber"] == number and x["Status"] == "Verified" for x in numbers)
    opted_out = sns.check_if_phone_number_is_opted_out(phoneNumber=number)["isOptedOut"]
    return {"sandbox": sandbox, "verified": verified, "opted_out": opted_out,
            "eligible": sandbox and verified and not opted_out}


def probe(path, number, *, send=False):
    sns = sns_sms.client("sns")
    result = check(sns, number)
    if not send or not result["eligible"]:
        return result
    key = sha256(number.encode()).hexdigest()
    with closing(sqlite3.connect(path)) as db:
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS sms_probe (
                recipient_hash TEXT PRIMARY KEY, state TEXT, message_id TEXT, updated TEXT)""")
            if not db.execute("INSERT OR IGNORE INTO sms_probe VALUES (?, 'sending', NULL, ?)",
                              (key, timestamp())).rowcount:
                state, mid = db.execute("SELECT state,message_id FROM sms_probe WHERE recipient_hash=?", (key,)).fetchone()
                return dict(result, previous=state, message_id=mid)
        try:
            response = sns.publish(PhoneNumber=number, Message=TEXT, MessageAttributes={
                "AWS.SNS.SMS.SMSType": {"DataType": "String", "StringValue": "Transactional"}})
            mid = response.get("MessageId")
            state = "accepted" if mid else "unknown"
        except (ClientError, BotoCoreError) as exc:
            mid = None
            state = "unknown"
            if isinstance(exc, ClientError):
                result["error"] = exc.response["Error"]["Code"]
                status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0)
                if 400 <= status < 500 and status != 408:
                    state = "rejected"
        with db:
            db.execute("UPDATE sms_probe SET state=?,message_id=?,updated=? WHERE recipient_hash=?",
                       (state, mid, timestamp(), key))
        return dict(result, state=state, message_id=mid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--send-approved-ildo-test", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        outcome = probe(Path("/app/data/staging/sms-probe.sqlite3"), os.getenv("KAVACH_TEST_MOBILE", ""),
                        send=args.send_approved_ildo_test)
    except (ClientError, BotoCoreError, ValueError, sqlite3.Error) as exc:
        parser.exit(2, "Probe stopped: " + type(exc).__name__ + "\n")
    print(json.dumps(outcome))
