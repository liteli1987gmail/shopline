#!/usr/bin/env python3

import argparse
import json
from datetime import datetime, timezone


REQUIRED_MATCH_FIELDS = [
    "seller",
    "item_title",
    "selected_sku",
    "quantity",
    "total_cny",
]


UNPAID_STATUSES = {"待付款", "未付款", "unpaid", "pending_payment"}


def now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_json(raw, option_name):
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{option_name} must be valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{option_name} must be a JSON object")
    return value


def normalize_money(value):
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def equivalent(left, right, field):
    if field == "total_cny":
        return normalize_money(left) == normalize_money(right)
    if field == "quantity":
        try:
            return int(left) == int(right)
        except (TypeError, ValueError):
            return False
    return str(left or "").strip() == str(right or "").strip()


def verify_unpaid_order(order_report, payment_report):
    missing = []
    mismatches = []

    for field in REQUIRED_MATCH_FIELDS:
        if order_report.get(field) in (None, ""):
            missing.append(f"order_report.{field}")
        if payment_report.get(field) in (None, ""):
            missing.append(f"payment_report.{field}")
        if field not in missing and not equivalent(order_report.get(field), payment_report.get(field), field):
            mismatches.append(
                {
                    "field": field,
                    "order_agent": order_report.get(field),
                    "payment_confirmation_agent": payment_report.get(field),
                }
            )

    if not order_report.get("submitted_once"):
        missing.append("order_report.submitted_once")
    if not order_report.get("stopped_on_unpaid_or_payment_page"):
        missing.append("order_report.stopped_on_unpaid_or_payment_page")
    if not order_report.get("submit_evidence"):
        missing.append("order_report.submit_evidence")
    if not payment_report.get("inspection_evidence"):
        missing.append("payment_report.inspection_evidence")
    if payment_report.get("unpaid_status") not in UNPAID_STATUSES:
        mismatches.append(
            {
                "field": "unpaid_status",
                "expected": sorted(UNPAID_STATUSES),
                "payment_confirmation_agent": payment_report.get("unpaid_status"),
            }
        )
    if not payment_report.get("no_payment_operation"):
        mismatches.append(
            {
                "field": "no_payment_operation",
                "expected": True,
                "payment_confirmation_agent": payment_report.get("no_payment_operation"),
            }
        )

    if missing:
        final_status = "uncertain"
    elif mismatches:
        final_status = "not_matched"
    else:
        final_status = "matched_unpaid_order"

    return {
        "ok": final_status == "matched_unpaid_order",
        "verified_at": now_iso(),
        "final_status": final_status,
        "missing": missing,
        "mismatches": mismatches,
        "order_report": order_report,
        "payment_report": payment_report,
        "report_payload": {
            "task_goal": order_report.get("task_goal") or payment_report.get("task_goal"),
            "constraints": order_report.get("constraints") or payment_report.get("constraints"),
            "seller": payment_report.get("seller") or order_report.get("seller"),
            "item_title": payment_report.get("item_title") or order_report.get("item_title"),
            "selected_sku": payment_report.get("selected_sku") or order_report.get("selected_sku"),
            "quantity": payment_report.get("quantity") or order_report.get("quantity"),
            "total_cny": payment_report.get("total_cny") or order_report.get("total_cny"),
            "address_summary": payment_report.get("address_summary") or order_report.get("address_summary"),
            "unpaid_status": payment_report.get("unpaid_status"),
            "order_locator": payment_report.get("order_locator") or order_report.get("order_locator"),
            "submit_evidence": order_report.get("submit_evidence"),
            "inspection_evidence": payment_report.get("inspection_evidence"),
            "no_payment_operation": payment_report.get("no_payment_operation"),
            "final_status": final_status,
            "mismatches": mismatches,
            "missing": missing,
        },
    }


def verify(args):
    order_report = parse_json(args.order_agent_json, "--order-agent-json")
    payment_report = parse_json(args.payment_agent_json, "--payment-agent-json")
    return verify_unpaid_order(order_report, payment_report)


def build_parser():
    parser = argparse.ArgumentParser(description="Completion verifier for unpaid-order workflow")
    sub = parser.add_subparsers(dest="command", required=True)

    verify_parser = sub.add_parser("verify-unpaid-order")
    verify_parser.add_argument("--order-agent-json", required=True)
    verify_parser.add_argument("--payment-agent-json", required=True)
    verify_parser.set_defaults(func=verify)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    try:
        result = args.func(args)
    except Exception as exc:
        result = {"ok": False, "error": str(exc)}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        raise SystemExit(1)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
