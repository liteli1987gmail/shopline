#!/usr/bin/env python3

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = ROOT / "logs"
SENSITIVE_KEY_PARTS = {
    "password",
    "otp",
    "verification_code",
    "full_address",
    "phone",
    "delegate_pay_account",
    "card_number",
    "bank_account",
    "id_number",
}


def now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_json(raw):
    if not raw:
        return {}
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("--payload-json must decode to an object")
    return value


def is_sensitive_key(key):
    normalized = str(key).strip().lower()
    return any(part in normalized for part in SENSITIVE_KEY_PARTS)


def redact(value):
    if isinstance(value, dict):
        redacted = {}
        for key, item in value.items():
            redacted[key] = "[REDACTED]" if is_sensitive_key(key) else redact(item)
        return redacted
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def append_event(run_id, agent, event, payload):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    path = LOG_DIR / f"run_{run_id}.jsonl"
    record = {
        "ts": now_iso(),
        "run_id": run_id,
        "agent": agent,
        "event": event,
        "payload": redact(payload),
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {"ok": True, "log_path": str(path), "record": record}


def append(args):
    return append_event(args.run_id, args.agent, args.event, parse_json(args.payload_json))


def build_parser():
    parser = argparse.ArgumentParser(description="Append redacted JSONL audit events")
    sub = parser.add_subparsers(dest="command", required=True)

    append_parser = sub.add_parser("append")
    append_parser.add_argument("--run-id", required=True)
    append_parser.add_argument("--agent", required=True)
    append_parser.add_argument("--event", required=True)
    append_parser.add_argument("--payload-json", default="{}")
    append_parser.set_defaults(func=append)

    return parser


def main():
    args = build_parser().parse_args()
    try:
        result = args.func(args)
    except Exception as exc:
        result = {"ok": False, "error": str(exc)}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        raise SystemExit(1)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
