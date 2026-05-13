#!/usr/bin/env python3

import argparse
import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path


def now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def expires_iso(ttl_seconds):
    return (
        datetime.now(timezone.utc) + timedelta(seconds=int(ttl_seconds))
    ).isoformat().replace("+00:00", "Z")


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def deny(action, risk_level, reason, details=None):
    return {
        "ok": False,
        "decision": "deny",
        "action": action,
        "risk_level": risk_level,
        "reason": reason,
        "details": details or {},
        "checked_at": now_iso(),
    }


def stable_scope_hash(request):
    payload = {
        "action": request.get("action"),
        "requester_agent": request.get("requester_agent"),
        "subject_agent": request.get("subject_agent"),
        "context": request.get("context") or {},
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


def check_permission(policy, request):
    defaults = policy.get("defaults") or {}
    actions = policy.get("actions") or {}
    action_name = request.get("action")
    requester = request.get("requester_agent")
    subject = request.get("subject_agent")
    execution_state = request.get("execution_state", "not_started")
    context = request.get("context") or {}

    rule = actions.get(action_name)
    if not rule:
        return deny(action_name, "unknown", "action_not_defined")

    risk_level = rule.get("risk_level", "unknown")
    if not rule.get("enabled", False):
        return deny(
            action_name,
            risk_level,
            "action_disabled",
            {"deny_reason": rule.get("deny_reason")},
        )

    if requester not in rule.get("allowed_requesters", []):
        return deny(
            action_name,
            risk_level,
            "requester_not_allowed",
            {"requester_agent": requester},
        )

    if subject not in rule.get("allowed_subjects", []):
        return deny(
            action_name,
            risk_level,
            "subject_not_allowed",
            {"subject_agent": subject},
        )

    if execution_state in rule.get("deny_on_execution_states", []):
        return deny(
            action_name,
            risk_level,
            "single_use_action_already_executed_or_unknown",
            {"execution_state": execution_state},
        )

    required_context = rule.get("required_context") or []
    missing = [field for field in required_context if context.get(field) in (None, "")]
    if missing:
        return deny(
            action_name,
            risk_level,
            "missing_required_context",
            {"missing": missing},
        )

    if rule.get("requires_contractor_confirmation"):
        confirmation_owner = context.get("confirmation_owner")
        expected_owner = defaults.get("confirmation_owner", "general-contractor")
        if confirmation_owner != expected_owner:
            return deny(
                action_name,
                risk_level,
                "invalid_confirmation_owner",
                {
                    "expected": expected_owner,
                    "actual": confirmation_owner,
                },
            )
        if not str(context.get("contractor_confirmation", "")).strip():
            return deny(
                action_name,
                risk_level,
                "missing_contractor_confirmation",
            )

    for field, expected in (rule.get("expected_context") or {}).items():
        if context.get(field) != expected:
            return deny(
                action_name,
                risk_level,
                "unexpected_context_value",
                {"field": field, "expected": expected, "actual": context.get(field)},
            )

    for field, allowed_values in (rule.get("allowed_context_values") or {}).items():
        if context.get(field) not in allowed_values:
            return deny(
                action_name,
                risk_level,
                "context_value_not_allowed",
                {
                    "field": field,
                    "allowed_values": allowed_values,
                    "actual": context.get(field),
                },
            )

    ttl_seconds = int(defaults.get("token_ttl_seconds", 60))
    return {
        "ok": True,
        "decision": "allow",
        "action": action_name,
        "risk_level": risk_level,
        "matched_rule_id": rule.get("rule_id"),
        "single_use": bool(rule.get("single_use", False)),
        "permission_ref": {
            "id": f"perm_{uuid.uuid4().hex[:16]}",
            "issued_to": defaults.get("requester_agent", "general-contractor"),
            "scope_hash": stable_scope_hash(request),
            "expires_at": expires_iso(ttl_seconds),
        },
        "checked_at": now_iso(),
    }


def build_parser():
    parser = argparse.ArgumentParser(description="Action-level permission checker")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check")
    check.add_argument("--policy", required=True)
    check.add_argument("--request", required=True)
    check.set_defaults(func=run_check)

    return parser


def run_check(args):
    policy = load_json(args.policy)
    request = load_json(args.request)
    return check_permission(policy, request)


def main():
    parser = build_parser()
    args = parser.parse_args()
    result = args.func(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result.get("ok") else 1)


if __name__ == "__main__":
    main()
