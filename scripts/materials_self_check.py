#!/usr/bin/env python3

import json
from pathlib import Path

from completion_check import verify_unpaid_order
from audit_log import redact
from loop_guard import classify_event
from manifest_check import validate_manifest
from policy_check import check_permission


ROOT = Path(__file__).resolve().parents[1]


def load_json(relative_path):
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


def assert_check(name, ok, details):
    return {"name": name, "ok": bool(ok), "details": details}


def main():
    checks = []

    policy = load_json("config/action-policy.json")
    submit_request = load_json("examples/permission-request-submit-unpaid.json")
    inspect_request = load_json("examples/permission-request-inspect-unpaid.json")

    submit_allowed = check_permission(policy, submit_request)
    checks.append(
        assert_check(
            "submit_unpaid_allowed",
            submit_allowed.get("decision") == "allow",
            submit_allowed,
        )
    )

    worker_request = {**submit_request, "requester_agent": "order-agent"}
    worker_denied = check_permission(policy, worker_request)
    checks.append(
        assert_check(
            "worker_cannot_request_permission",
            worker_denied.get("decision") == "deny",
            worker_denied,
        )
    )

    inspect_allowed = check_permission(policy, inspect_request)
    checks.append(
        assert_check(
            "unpaid_inspection_allowed",
            inspect_allowed.get("decision") == "allow",
            inspect_allowed,
        )
    )

    payment_request = {
        "requester_agent": "general-contractor",
        "subject_agent": "payment-confirmation-agent",
        "action": "payment.advance_funds",
        "execution_state": "not_started",
        "context": {},
    }
    payment_denied = check_permission(policy, payment_request)
    checks.append(
        assert_check(
            "actual_payment_disabled",
            payment_denied.get("decision") == "deny",
            payment_denied,
        )
    )

    redacted = redact(
        {
            "decision": "allow",
            "password": "should-not-survive",
            "nested": {"delegate_pay_account": "should-not-survive-either"},
        }
    )
    checks.append(
        assert_check(
            "audit_log_redacts_sensitive_fields",
            redacted["password"] == "[REDACTED]"
            and redacted["nested"]["delegate_pay_account"] == "[REDACTED]",
            redacted,
        )
    )

    order_report = load_json("examples/order-agent-submit-report.json")
    payment_report = load_json("examples/payment-confirmation-report.json")
    completion = verify_unpaid_order(order_report, payment_report)
    checks.append(
        assert_check(
            "completion_matched",
            completion.get("final_status") == "matched_unpaid_order",
            completion,
        )
    )

    mismatch = verify_unpaid_order(
        order_report,
        {**payment_report, "selected_sku": f"{payment_report['selected_sku']} 套装"},
    )
    checks.append(
        assert_check(
            "completion_rejects_sku_mismatch",
            mismatch.get("final_status") == "not_matched",
            mismatch,
        )
    )

    state = {
        "last_action": None,
        "last_screen_state_fingerprint": None,
        "no_change_count": 0,
        "repeat_state_count": 0,
        "events": [],
    }
    first = classify_event(
        {
            "run_id": "selfcheck",
            "agent": "order-agent",
            "action": "cart.add",
            "screen_state_fingerprint": "sku_modal_open:add_button_visible",
            "evidence_added": False,
            "result_state": "stable",
            "risk_level": "R2",
            "completion_claimed": False,
            "required_evidence_missing": False,
        },
        state,
    )
    second = classify_event(
        {
            "run_id": "selfcheck",
            "agent": "order-agent",
            "action": "cart.add",
            "screen_state_fingerprint": "sku_modal_open:add_button_visible",
            "evidence_added": False,
            "result_state": "stable",
            "risk_level": "R2",
            "completion_claimed": False,
            "required_evidence_missing": False,
        },
        state,
    )
    checks.append(
        assert_check(
            "loop_guard_detects_no_state_change",
            first.get("decision") == "continue"
            and second.get("decision") == "recover"
            and second.get("loop_code") == "loop.no_state_change",
            {"first": first, "second": second},
        )
    )

    submit_unknown = classify_event(
        {
            "run_id": "selfcheck",
            "agent": "order-agent",
            "action": "order.submit_unpaid_once",
            "screen_state_fingerprint": "checkout_submit_unknown",
            "evidence_added": False,
            "result_state": "submit_unknown",
            "risk_level": "R3",
            "completion_claimed": False,
            "required_evidence_missing": False,
        },
        state,
    )
    checks.append(
        assert_check(
            "submit_unknown_freezes_retries",
            submit_unknown.get("decision") == "recover"
            and submit_unknown.get("retry_original_action_allowed") is False
            and submit_unknown.get("write_actions_frozen") is True,
            submit_unknown,
        )
    )

    role_emulation_manifest = load_json("examples/session-manifest-role-emulation.json")
    spawned_manifest = load_json("examples/session-manifest-spawned.json")
    role_emulation_valid = validate_manifest(role_emulation_manifest)
    spawned_valid = validate_manifest(spawned_manifest)
    checks.append(
        assert_check(
            "role_emulation_manifest_valid",
            role_emulation_valid.get("ok") is True,
            role_emulation_valid,
        )
    )
    checks.append(
        assert_check(
            "spawned_manifest_valid",
            spawned_valid.get("ok") is True,
            spawned_valid,
        )
    )

    ok = all(check["ok"] for check in checks)
    print(json.dumps({"ok": ok, "checks": checks}, ensure_ascii=False, indent=2))
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
