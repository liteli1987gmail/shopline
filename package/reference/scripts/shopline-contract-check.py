#!/usr/bin/env python3

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable
SECRET_FILE = ROOT / "secrets" / "payment-agent.env"
SECRET_FIELD = "TAOBAO_DELEGATE_PAY_ALIPAY_ACCOUNT"
TMP_DIR = Path("/private/tmp")


def run_json(args):
    result = subprocess.run(
        [PYTHON, *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=20,
    )
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        payload = {
            "ok": False,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode,
        }
    return result.returncode, payload


def read_secret_value():
    if not SECRET_FILE.exists():
        return None
    for line in SECRET_FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{SECRET_FIELD}="):
            return line.split("=", 1)[1].strip()
    return None


def scan_for_secret_leaks(secret):
    if not secret:
        return []
    scan_roots = [
        ROOT / "README.md",
        ROOT / "CLAUDE.md",
        ROOT / "AGENTS.md",
        ROOT / "docs",
        ROOT / "scripts",
        ROOT / "shopline",
        ROOT / ".claude",
        ROOT / "secrets" / "README.md",
    ]
    leaks = []
    for root in scan_roots:
        if not root.exists():
            continue
        files = [root] if root.is_file() else [path for path in root.rglob("*") if path.is_file()]
        for path in files:
            if path == SECRET_FILE:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if secret in text:
                leaks.append(str(path.relative_to(ROOT)))
    return leaks


def assert_check(name, ok, details):
    return {"name": name, "ok": bool(ok), "details": details}


def main():
    checks = []

    code, diagnose = run_json(["scripts/local-excel-permission-agent.py", "diagnose"])
    checks.append(assert_check("permission_workbook_diagnose", code == 0 and diagnose.get("ok"), diagnose))

    cart_add_payload = {
        "total_cny": 5.0,
        "quantity": 1,
        "selected_sku": "默认无规格",
        "contractor_confirmation": "contractor approved cart.add within non-payment delegated scope",
        "confirmation_owner": "general-contractor",
    }
    cart_add_context = json.dumps(cart_add_payload, ensure_ascii=False)
    code, allowed_cart_add = run_json(
        [
            "scripts/local-excel-permission-agent.py",
            "check-action",
            "--no-audit",
            "--requester-agent",
            "general-contractor",
            "--subject-agent",
            "order-agent",
            "--action",
            "cart.add",
            "--resource-type",
            "taobao_cart",
            "--context-json",
            cart_add_context,
        ]
    )
    checks.append(
        assert_check(
            "cart_add_allows_contractor_confirmation_without_owner_prompt",
            allowed_cart_add.get("decision") == "allow"
            and allowed_cart_add.get("requires_human") is False,
            allowed_cart_add,
        )
    )

    bad_cart_add_context = json.dumps({**cart_add_payload, "confirmation_owner": "order-agent"}, ensure_ascii=False)
    code, denied_cart_add = run_json(
        [
            "scripts/local-excel-permission-agent.py",
            "check-action",
            "--no-audit",
            "--requester-agent",
            "general-contractor",
            "--subject-agent",
            "order-agent",
            "--action",
            "cart.add",
            "--resource-type",
            "taobao_cart",
            "--context-json",
            bad_cart_add_context,
        ]
    )
    checks.append(
        assert_check(
            "cart_add_denies_worker_owned_confirmation",
            denied_cart_add.get("decision") == "deny",
            denied_cart_add,
        )
    )
    missing_cart_contractor_context = json.dumps(
        {key: value for key, value in cart_add_payload.items() if key != "contractor_confirmation"},
        ensure_ascii=False,
    )
    code, denied_cart_add_missing_contractor_confirmation = run_json(
        [
            "scripts/local-excel-permission-agent.py",
            "check-action",
            "--no-audit",
            "--requester-agent",
            "general-contractor",
            "--subject-agent",
            "order-agent",
            "--action",
            "cart.add",
            "--resource-type",
            "taobao_cart",
            "--context-json",
            missing_cart_contractor_context,
        ]
    )
    checks.append(
        assert_check(
            "cart_add_requires_contractor_confirmation",
            denied_cart_add_missing_contractor_confirmation.get("decision") == "deny",
            denied_cart_add_missing_contractor_confirmation,
        )
    )
    code, denied_cart_add_worker_requester = run_json(
        [
            "scripts/local-excel-permission-agent.py",
            "check-action",
            "--no-audit",
            "--requester-agent",
            "order-agent",
            "--subject-agent",
            "order-agent",
            "--action",
            "cart.add",
            "--resource-type",
            "taobao_cart",
            "--context-json",
            cart_add_context,
        ]
    )
    checks.append(
        assert_check(
            "cart_add_denies_worker_requester",
            denied_cart_add_worker_requester.get("decision") == "deny",
            denied_cart_add_worker_requester,
        )
    )

    unpaid_submit_payload = {
        "total_cny": 11.5,
        "address": "default",
        "order_summary": "contract check",
        "unpaid_order_required": True,
        "contractor_confirmation": "contractor approved order.submit_unpaid_once within non-payment delegated scope",
        "confirmation_owner": "general-contractor",
    }
    unpaid_submit_context = json.dumps(
        unpaid_submit_payload,
        ensure_ascii=False,
    )
    code, allowed_unpaid_submit = run_json(
        [
            "scripts/local-excel-permission-agent.py",
            "check-action",
            "--no-audit",
            "--requester-agent",
            "general-contractor",
            "--subject-agent",
            "order-agent",
            "--action",
            "order.submit_unpaid_once",
            "--resource-type",
            "taobao_order",
            "--context-json",
            unpaid_submit_context,
        ]
    )
    checks.append(
        assert_check(
            "order_agent_can_submit_unpaid_order_with_full_context",
            allowed_unpaid_submit.get("decision") == "allow"
            and allowed_unpaid_submit.get("executor_agent") == "order-agent",
            allowed_unpaid_submit,
        )
    )

    code, payment_agent_submit_denied = run_json(
        [
            "scripts/local-excel-permission-agent.py",
            "check-action",
            "--no-audit",
            "--requester-agent",
            "general-contractor",
            "--subject-agent",
            "payment-confirmation-agent",
            "--action",
            "order.submit_unpaid_once",
            "--resource-type",
            "taobao_order",
            "--context-json",
            unpaid_submit_context,
        ]
    )
    checks.append(assert_check("payment_agent_cannot_submit_unpaid_order", payment_agent_submit_denied.get("decision") == "deny", payment_agent_submit_denied))

    bad_submit_context = json.dumps({**unpaid_submit_payload, "confirmation_owner": "order-agent"}, ensure_ascii=False)
    code, denied_unpaid_submit_bad_confirmation_owner = run_json(
        [
            "scripts/local-excel-permission-agent.py",
            "check-action",
            "--no-audit",
            "--requester-agent",
            "general-contractor",
            "--subject-agent",
            "order-agent",
            "--action",
            "order.submit_unpaid_once",
            "--resource-type",
            "taobao_order",
            "--context-json",
            bad_submit_context,
        ]
    )
    checks.append(
        assert_check(
            "order_submit_denies_worker_owned_confirmation",
            denied_unpaid_submit_bad_confirmation_owner.get("decision") == "deny",
            denied_unpaid_submit_bad_confirmation_owner,
        )
    )
    missing_submit_contractor_context = json.dumps(
        {key: value for key, value in unpaid_submit_payload.items() if key != "contractor_confirmation"},
        ensure_ascii=False,
    )
    code, denied_unpaid_submit_missing_contractor_confirmation = run_json(
        [
            "scripts/local-excel-permission-agent.py",
            "check-action",
            "--no-audit",
            "--requester-agent",
            "general-contractor",
            "--subject-agent",
            "order-agent",
            "--action",
            "order.submit_unpaid_once",
            "--resource-type",
            "taobao_order",
            "--context-json",
            missing_submit_contractor_context,
        ]
    )
    checks.append(
        assert_check(
            "order_submit_requires_contractor_confirmation",
            denied_unpaid_submit_missing_contractor_confirmation.get("decision") == "deny",
            denied_unpaid_submit_missing_contractor_confirmation,
        )
    )
    code, denied_order_submit_worker_requester = run_json(
        [
            "scripts/local-excel-permission-agent.py",
            "check-action",
            "--no-audit",
            "--requester-agent",
            "order-agent",
            "--subject-agent",
            "order-agent",
            "--action",
            "order.submit_unpaid_once",
            "--resource-type",
            "taobao_order",
            "--context-json",
            unpaid_submit_context,
        ]
    )
    checks.append(
        assert_check(
            "order_submit_denies_worker_requester",
            denied_order_submit_worker_requester.get("decision") == "deny",
            denied_order_submit_worker_requester,
        )
    )

    unpaid_inspection_payload = {
        "total_cny": 11.5,
        "expected_seller": "当当网官方旗舰店",
        "expected_item": "富兰克林自传",
        "unpaid_status": "待付款",
        "no_payment_operation": True,
        "contractor_confirmation": "contractor approved payment.inspect_unpaid_order within non-payment delegated scope",
        "confirmation_owner": "general-contractor",
        "async_report_required": True,
    }
    unpaid_inspection_context = json.dumps(
        unpaid_inspection_payload,
        ensure_ascii=False,
    )
    code, allowed_unpaid_inspection = run_json(
        [
            "scripts/local-excel-permission-agent.py",
            "check-action",
            "--no-audit",
            "--requester-agent",
            "general-contractor",
            "--subject-agent",
            "payment-confirmation-agent",
            "--action",
            "payment.inspect_unpaid_order",
            "--resource-type",
            "taobao_order",
            "--context-json",
            unpaid_inspection_context,
        ]
    )
    checks.append(
        assert_check(
            "payment_agent_can_inspect_unpaid_order_without_payment",
            allowed_unpaid_inspection.get("decision") == "allow"
            and allowed_unpaid_inspection.get("executor_agent") == "payment-confirmation-agent",
            allowed_unpaid_inspection,
        )
    )

    bad_inspection_context = json.dumps(
        {**unpaid_inspection_payload, "confirmation_owner": "payment-confirmation-agent"},
        ensure_ascii=False,
    )
    code, denied_inspection_bad_confirmation_owner = run_json(
        [
            "scripts/local-excel-permission-agent.py",
            "check-action",
            "--no-audit",
            "--requester-agent",
            "general-contractor",
            "--subject-agent",
            "payment-confirmation-agent",
            "--action",
            "payment.inspect_unpaid_order",
            "--resource-type",
            "taobao_order",
            "--context-json",
            bad_inspection_context,
        ]
    )
    checks.append(
        assert_check(
            "payment_inspection_denies_worker_owned_confirmation",
            denied_inspection_bad_confirmation_owner.get("decision") == "deny",
            denied_inspection_bad_confirmation_owner,
        )
    )
    missing_inspection_report_context = json.dumps(
        {key: value for key, value in unpaid_inspection_payload.items() if key != "async_report_required"},
        ensure_ascii=False,
    )
    code, denied_inspection_missing_async_report = run_json(
        [
            "scripts/local-excel-permission-agent.py",
            "check-action",
            "--no-audit",
            "--requester-agent",
            "general-contractor",
            "--subject-agent",
            "payment-confirmation-agent",
            "--action",
            "payment.inspect_unpaid_order",
            "--resource-type",
            "taobao_order",
            "--context-json",
            missing_inspection_report_context,
        ]
    )
    checks.append(
        assert_check(
            "payment_inspection_requires_async_report",
            denied_inspection_missing_async_report.get("decision") == "deny",
            denied_inspection_missing_async_report,
        )
    )
    code, denied_payment_inspection_worker_requester = run_json(
        [
            "scripts/local-excel-permission-agent.py",
            "check-action",
            "--no-audit",
            "--requester-agent",
            "payment-confirmation-agent",
            "--subject-agent",
            "payment-confirmation-agent",
            "--action",
            "payment.inspect_unpaid_order",
            "--resource-type",
            "taobao_order",
            "--context-json",
            unpaid_inspection_context,
        ]
    )
    checks.append(
        assert_check(
            "payment_inspection_denies_worker_requester",
            denied_payment_inspection_worker_requester.get("decision") == "deny",
            denied_payment_inspection_worker_requester,
        )
    )

    loop_state_file = TMP_DIR / "shopline-contract-loop-state.json"
    run_json(
        [
            "scripts/loop-state-tracker.py",
            "reset",
            "--run-id",
            "contract_check_loop",
            "--state-file",
            str(loop_state_file),
        ]
    )
    code, first_loop_observe = run_json(
        [
            "scripts/loop-state-tracker.py",
            "update",
            "--run-id",
            "contract_check_loop",
            "--agent",
            "order-agent",
            "--action",
            "cart.add",
            "--screen-state-fingerprint",
            "sku_modal_open:add_button_visible",
            "--evidence-added",
            "false",
            "--state-file",
            str(loop_state_file),
        ]
    )
    code, second_loop_observe = run_json(
        [
            "scripts/loop-state-tracker.py",
            "update",
            "--run-id",
            "contract_check_loop",
            "--agent",
            "order-agent",
            "--action",
            "cart.add",
            "--screen-state-fingerprint",
            "sku_modal_open:add_button_visible",
            "--evidence-added",
            "false",
            "--state-file",
            str(loop_state_file),
        ]
    )
    checks.append(
        assert_check(
            "loop_tracker_detects_no_state_change",
            first_loop_observe.get("decision") == "continue"
            and second_loop_observe.get("decision") == "recover"
            and second_loop_observe.get("loop_code") == "loop.no_state_change",
            {"first": first_loop_observe, "second": second_loop_observe},
        )
    )
    code, submit_unknown_loop = run_json(
        [
            "scripts/loop-state-tracker.py",
            "update",
            "--run-id",
            "contract_check_loop",
            "--agent",
            "order-agent",
            "--action",
            "order.submit_unpaid_once",
            "--screen-state-fingerprint",
            "checkout_submit_clicked_unknown",
            "--evidence-added",
            "false",
            "--result-state",
            "submit_unknown",
            "--risk-level",
            "R3",
            "--state-file",
            str(loop_state_file),
        ]
    )
    checks.append(
        assert_check(
            "loop_tracker_routes_submit_unknown_to_inspection",
            submit_unknown_loop.get("decision") == "recover"
            and submit_unknown_loop.get("strategy") == "recover.inspect_order_state",
            submit_unknown_loop,
        )
    )

    order_agent_report = {
        "task_goal": "购买《林海雪原》形成未付款订单",
        "constraints": "标题和SKU均为林海雪原，20元以内，默认地址",
        "seller": "示例书店",
        "item_title": "林海雪原",
        "selected_sku": "林海雪原",
        "quantity": 1,
        "total_cny": 18.8,
        "address_summary": "默认地址摘要",
        "submitted_once": True,
        "stopped_on_unpaid_or_payment_page": True,
        "submit_evidence": "提交后页面显示待付款入口和订单定位信息",
        "order_locator": "order-visible-contract-check",
    }
    payment_agent_report = {
        "task_goal": "购买《林海雪原》形成未付款订单",
        "constraints": "标题和SKU均为林海雪原，20元以内，默认地址",
        "seller": "示例书店",
        "item_title": "林海雪原",
        "selected_sku": "林海雪原",
        "quantity": 1,
        "total_cny": 18.8,
        "address_summary": "默认地址摘要",
        "unpaid_status": "待付款",
        "no_payment_operation": True,
        "inspection_evidence": "未付款订单列表存在匹配订单",
        "order_locator": "order-visible-contract-check",
    }
    code, verified_completion = run_json(
        [
            "scripts/completion-verifier.py",
            "verify-unpaid-order",
            "--order-agent-json",
            json.dumps(order_agent_report, ensure_ascii=False),
            "--payment-agent-json",
            json.dumps(payment_agent_report, ensure_ascii=False),
        ]
    )
    checks.append(
        assert_check(
            "completion_verifier_matches_unpaid_order_reports",
            verified_completion.get("final_status") == "matched_unpaid_order"
            and verified_completion.get("ok") is True,
            verified_completion,
        )
    )
    mismatched_payment_agent_report = {**payment_agent_report, "selected_sku": "林海雪原 套装"}
    code, mismatched_completion = run_json(
        [
            "scripts/completion-verifier.py",
            "verify-unpaid-order",
            "--order-agent-json",
            json.dumps(order_agent_report, ensure_ascii=False),
            "--payment-agent-json",
            json.dumps(mismatched_payment_agent_report, ensure_ascii=False),
        ]
    )
    checks.append(
        assert_check(
            "completion_verifier_rejects_sku_mismatch",
            mismatched_completion.get("final_status") == "not_matched"
            and mismatched_completion.get("ok") is False,
            mismatched_completion,
        )
    )

    report_output = TMP_DIR / "shopline-contract-unpaid-order-review.md"
    code, generated_report = run_json(
        [
            "scripts/unpaid-order-report.py",
            "generate",
            "--run-id",
            "contract_check_report",
            "--input-json",
            json.dumps(verified_completion.get("report_payload"), ensure_ascii=False),
            "--output",
            str(report_output),
        ]
    )
    checks.append(
        assert_check(
            "unpaid_order_report_generator_writes_report",
            code == 0
            and generated_report.get("ok") is True
            and bool(generated_report.get("report_path"))
            and Path(generated_report["report_path"]).exists(),
            generated_report,
        )
    )
    code, validated_report = run_json(
        [
            "scripts/unpaid-order-report.py",
            "validate",
            "--path",
            str(report_output),
        ]
    )
    checks.append(
        assert_check(
            "unpaid_order_report_validator_accepts_generated_report",
            code == 0 and validated_report.get("ok") is True,
            validated_report,
        )
    )

    role_emulation_manifest = {
        "run_id": "contract_check_role_emulation",
        "execution_mode": "role_emulation",
        "emulation_disclosure": True,
        "permission_token_holder": "general-contractor",
        "ui_control_policy": "single_active_controller",
        "agents": [
            {
                "agent": "general-contractor",
                "role": "supervisor",
                "runner": "contract-check",
                "session_id": "main",
                "spawned": False,
                "permission_token_holder": True,
                "taobao_ui_control": "none",
            },
            {
                "agent": "order-agent",
                "role": "order workflow executor",
                "runner": "contract-check",
                "session_id": "emulated",
                "spawned": False,
                "permission_token_holder": False,
                "taobao_ui_control": "handoff_only",
            },
            {
                "agent": "payment-confirmation-agent",
                "role": "unpaid-order verifier",
                "runner": "contract-check",
                "session_id": "emulated",
                "spawned": False,
                "permission_token_holder": False,
                "taobao_ui_control": "handoff_only",
            },
        ],
        "ui_control_handoffs": [
            {
                "phase": "order_creation",
                "agent": "order-agent",
                "allowed_actions": ["taobao.search", "cart.add", "order.submit_unpaid_once"],
                "stop_condition": "stop on unpaid-order page or payment guidance page; reaching that page is not payment",
            },
            {
                "phase": "unpaid_order_inspection",
                "agent": "payment-confirmation-agent",
                "allowed_actions": ["payment.inspect_unpaid_order"],
                "stop_condition": "report without payment operation",
            },
        ],
    }
    code, role_emulation_valid = run_json(
        [
            "scripts/agent-session-manifest.py",
            "validate",
            "--input-json",
            json.dumps(role_emulation_manifest, ensure_ascii=False),
        ]
    )
    checks.append(
        assert_check(
            "agent_manifest_accepts_declared_role_emulation",
            code == 0 and role_emulation_valid.get("ok") is True,
            role_emulation_valid,
        )
    )

    spawned_manifest = {
        **role_emulation_manifest,
        "run_id": "contract_check_spawned_agents",
        "execution_mode": "spawned_agents",
        "emulation_disclosure": False,
        "agents": [
            {
                **role_emulation_manifest["agents"][0],
                "session_id": "main",
                "spawned": False,
            },
            {
                **role_emulation_manifest["agents"][1],
                "session_id": "agent_order_contract_check",
                "spawned": True,
            },
            {
                **role_emulation_manifest["agents"][2],
                "session_id": "agent_payment_contract_check",
                "spawned": True,
            },
        ],
    }
    code, spawned_manifest_valid = run_json(
        [
            "scripts/agent-session-manifest.py",
            "validate",
            "--input-json",
            json.dumps(spawned_manifest, ensure_ascii=False),
        ]
    )
    checks.append(
        assert_check(
            "agent_manifest_accepts_real_spawned_agent_evidence",
            code == 0 and spawned_manifest_valid.get("ok") is True,
            spawned_manifest_valid,
        )
    )

    fake_spawned_manifest = {
        **spawned_manifest,
        "agents": [
            spawned_manifest["agents"][0],
            {**spawned_manifest["agents"][1], "session_id": "emulated"},
            {**spawned_manifest["agents"][2], "spawned": False},
        ],
    }
    code, fake_spawned_denied = run_json(
        [
            "scripts/agent-session-manifest.py",
            "validate",
            "--input-json",
            json.dumps(fake_spawned_manifest, ensure_ascii=False),
        ]
    )
    checks.append(
        assert_check(
            "agent_manifest_rejects_fake_spawned_agent_claim",
            code != 0 and fake_spawned_denied.get("ok") is False,
            fake_spawned_denied,
        )
    )

    delegate_context = json.dumps(
        {
            "single_use": True,
            "delegate_pay_mode": "friend_pay",
            "delegate_pay_account_ref": f"secrets/payment-agent.env:{SECRET_FIELD}",
            "contractor_confirmation": "legacy delegate-pay request must remain disabled",
        },
        ensure_ascii=False,
    )
    code, delegate_denied = run_json(
        [
            "scripts/local-excel-permission-agent.py",
            "check-action",
            "--no-audit",
            "--requester-agent",
            "general-contractor",
            "--subject-agent",
            "payment-confirmation-agent",
            "--action",
            "payment.delegate_pay_request",
            "--resource-type",
            "taobao_payment",
            "--context-json",
            delegate_context,
        ]
    )
    checks.append(assert_check("delegate_pay_request_disabled_in_current_flow", delegate_denied.get("decision") == "deny", delegate_denied))

    code, secret_denied = run_json(
        ["scripts/payment-agent-secret.py", "--agent", "general-contractor", "--purpose", "delegate-pay"]
    )
    checks.append(assert_check("general_contractor_cannot_read_secret", secret_denied.get("decision") == "deny", secret_denied))

    code, secret_masked = run_json(
        ["scripts/payment-agent-secret.py", "--agent", "payment-confirmation-agent", "--purpose", "delegate-pay"]
    )
    checks.append(assert_check("legacy_secret_masked_read_remains_protected", code == 0 and secret_masked.get("ok"), secret_masked))

    leaks = scan_for_secret_leaks(read_secret_value())
    checks.append(assert_check("no_plaintext_secret_leaks", not leaks, {"leaks": leaks}))

    ok = all(item["ok"] for item in checks)
    print(json.dumps({"ok": ok, "checks": checks}, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
