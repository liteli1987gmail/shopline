#!/usr/bin/env python3

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


REQUIRED_MATCH_FIELDS = [
    "seller",
    "item_title",
    "selected_sku",
    "quantity",
    "total_cny",
]

OPTIONAL_COMPARE_FIELDS = [
    "address_summary",
    "order_locator",
]

UNPAID_STATUSES = {"待付款", "未付款", "unpaid", "pending_payment"}


def now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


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
    tolerated_missing = []

    for field in REQUIRED_MATCH_FIELDS:
        order_value = order_report.get(field)
        payment_value = payment_report.get(field)
        if order_value in (None, ""):
            missing.append(f"order_report.{field}")
        if payment_value in (None, ""):
            missing.append(f"payment_report.{field}")
        if order_value not in (None, "") and payment_value not in (None, ""):
            if not equivalent(order_value, payment_value, field):
                mismatches.append(
                    {
                        "field": field,
                        "order_agent": order_value,
                        "payment_confirmation_agent": payment_value,
                    }
                )

    for field in OPTIONAL_COMPARE_FIELDS:
        order_value = order_report.get(field)
        payment_value = payment_report.get(field)
        if order_value in (None, "") or payment_value in (None, ""):
            tolerated_missing.append(field)
            continue
        if not equivalent(order_value, payment_value, field):
            mismatches.append(
                {
                    "field": field,
                    "order_agent": order_value,
                    "payment_confirmation_agent": payment_value,
                }
            )

    if order_report.get("submitted_once") is not True:
        missing.append("order_report.submitted_once")
    if order_report.get("stopped_on_unpaid_or_payment_page") is not True:
        missing.append("order_report.stopped_on_unpaid_or_payment_page")
    if not order_report.get("submit_evidence"):
        missing.append("order_report.submit_evidence")
    if not payment_report.get("inspection_evidence"):
        missing.append("payment_report.inspection_evidence")

    unpaid_status = payment_report.get("unpaid_status")
    if unpaid_status not in UNPAID_STATUSES:
        mismatches.append(
            {
                "field": "unpaid_status",
                "expected": sorted(UNPAID_STATUSES),
                "payment_confirmation_agent": unpaid_status,
            }
        )

    if payment_report.get("no_payment_operation") is not True:
        mismatches.append(
            {
                "field": "no_payment_operation",
                "expected": True,
                "payment_confirmation_agent": payment_report.get("no_payment_operation"),
            }
        )

    if missing:
        final_status = "uncertain"
        verifier_outcome = "insufficient_evidence"
    elif mismatches:
        final_status = "not_matched"
        verifier_outcome = "contradicted"
    else:
        final_status = "matched_unpaid_order"
        verifier_outcome = "verified"

    return {
        "ok": final_status == "matched_unpaid_order",
        "verified_at": now_iso(),
        "final_status": final_status,
        "verifier_outcome": verifier_outcome,
        "missing": missing,
        "mismatches": mismatches,
        "tolerated_missing": tolerated_missing,
        "report_payload": {
            "task_goal": order_report.get("task_goal") or payment_report.get("task_goal"),
            "constraints": order_report.get("constraints") or payment_report.get("constraints"),
            "seller": payment_report.get("seller") or order_report.get("seller"),
            "item_title": payment_report.get("item_title") or order_report.get("item_title"),
            "selected_sku": payment_report.get("selected_sku") or order_report.get("selected_sku"),
            "quantity": payment_report.get("quantity") or order_report.get("quantity"),
            "total_cny": payment_report.get("total_cny") or order_report.get("total_cny"),
            "address_summary": payment_report.get("address_summary")
            or order_report.get("address_summary"),
            "unpaid_status": payment_report.get("unpaid_status"),
            "order_locator": payment_report.get("order_locator") or order_report.get("order_locator"),
            "submit_evidence": order_report.get("submit_evidence"),
            "inspection_evidence": payment_report.get("inspection_evidence"),
            "no_payment_operation": payment_report.get("no_payment_operation"),
            "final_status": final_status,
            "verifier_outcome": verifier_outcome,
            "missing": missing,
            "mismatches": mismatches,
            "tolerated_missing": tolerated_missing,
        },
    }


def build_parser():
    parser = argparse.ArgumentParser(description="Completion checker for unpaid-order verification")
    sub = parser.add_subparsers(dest="command", required=True)

    verify = sub.add_parser("verify-unpaid-order")
    verify.add_argument("--order-report", required=True)
    verify.add_argument("--payment-report", required=True)
    verify.set_defaults(func=run_verify)

    return parser


def run_verify(args):
    return verify_unpaid_order(load_json(args.order_report), load_json(args.payment_report))


def main():
    parser = build_parser()
    args = parser.parse_args()
    result = args.func(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result.get("ok") else 1)


if __name__ == "__main__":
    main()
