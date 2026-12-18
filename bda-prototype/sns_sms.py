"""Mumbai SNS adapter for registered India deadline templates and CloudWatch receipts."""
import argparse
import json
import os
import re
from contextlib import closing
from pathlib import Path

from register import Register, timestamp

REGION = "ap-south-1"
FIELDS = {"BDA_SNS_SENDER_ID": r"[A-Za-z]{6}", "BDA_SNS_ENTITY_ID": r"[0-9]{1,50}",
          "BDA_SNS_TEMPLATE_ID": r"[0-9]{1,50}"}


def missing_settings():
    return [name for name, pattern in FIELDS.items() if not re.fullmatch(pattern, os.getenv(name, ""))]


def client(service):
    import boto3
    from botocore.config import Config
    return boto3.client(service, region_name=REGION, endpoint_url=f"https://{service}.{REGION}.amazonaws.com",
                        config=Config(connect_timeout=3, read_timeout=10, retries={"total_max_attempts": 1}))


def publish(address, body):
    if os.getenv("BDA_NOTIFICATIONS_ENABLED") != "1" or os.getenv("BDA_SMS_PROVIDER") != "sns":
        raise ValueError("SNS disabled")
    if missing_settings() or not re.fullmatch(r"\+91[6-9][0-9]{9}", address):
        raise ValueError("Requires India mobile and registered sender, entity and template IDs")
    from botocore.exceptions import BotoCoreError, ClientError
    attrs = {"AWS.SNS.SMS.SMSType": "Transactional",
             "AWS.SNS.SMS.SenderID": os.environ["BDA_SNS_SENDER_ID"],
             "AWS.MM.SMS.EntityId": os.environ["BDA_SNS_ENTITY_ID"],
             "AWS.MM.SMS.TemplateId": os.environ["BDA_SNS_TEMPLATE_ID"]}
    try:
        response = client("sns").publish(PhoneNumber=address, Message=body, MessageAttributes={
            k: {"DataType": "String", "StringValue": v} for k, v in attrs.items()})
    except ClientError as exc:
        code = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0)
        if 400 <= code < 500 and code != 408:
            from urllib.error import HTTPError
            raise HTTPError(None, code, "SNS rejected SMS", {}, None) from exc
        raise OSError("SNS outcome unknown") from exc
    except BotoCoreError as exc:
        raise OSError("SNS outcome unknown") from exc
    if not response.get("MessageId"):
        raise OSError("Missing SNS receipt")
    return "sns:" + response["MessageId"]


def reconcile(register, events):
    """Record carrier reports only for matching accepted SNS sends. Never retry a send."""
    count = 0
    with closing(register.connect()) as db, db:
        for event in events:
            try:
                report = json.loads(event["message"])
                mid = report["notification"]["messageId"]
                destination = report["delivery"]["destination"]
                status = {"SUCCESS": "carrier_success", "FAILURE": "carrier_failure"}[report["status"]]
                if not isinstance(mid, str) or not isinstance(destination, str):
                    continue
            except (KeyError, ValueError, TypeError):
                continue
            count += db.execute("""UPDATE notification_logs SET status=?, updated_at=?
                WHERE channel='sms' AND provider_id=? AND recipient=? AND status='accepted'""",
                                (status, timestamp(), "sns:" + mid, destination)).rowcount
    return count


def sync(register, account, start_ms):
    logs = client("logs")
    count = 0
    for suffix in ("", "/Failure"):
        group = f"sns/{REGION}/{account}/DirectPublishToPhoneNumber{suffix}"
        try:
            for page in logs.get_paginator("filter_log_events").paginate(logGroupName=group, startTime=start_ms):
                count += reconcile(register, page["events"])
        except logs.exceptions.ResourceNotFoundException:
            continue
    return count


if __name__ == "__main__":
    import time
    parser = argparse.ArgumentParser(description="Read SNS delivery logs. Never sends messages.")
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--account", required=True)
    parser.add_argument("--hours", type=int, default=48)
    args = parser.parse_args()
    if not args.db.is_file() or not re.fullmatch(r"[0-9]{12}", args.account) or args.hours < 1:
        parser.error("Existing register, AWS account ID and positive hours required")
    print(json.dumps({"updated": sync(Register(args.db), args.account, int((time.time()-3600*args.hours)*1000))}))
