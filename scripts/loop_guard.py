#!/usr/bin/env python3

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STATE_DIR = ROOT / "state" / "loop"


def now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_bool(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "是"}


def state_path(run_id, override=None):
    if override:
        return Path(override).resolve()
    safe = "".join(ch if ch.isalnum() or ch in {"_", "-"} else "_" for ch in run_id)
    return DEFAULT_STATE_DIR / f"{safe}.json"


def load_state(path):
    if not path.exists():
        return {
            "last_action": None,
            "last_screen_state_fingerprint": None,
            "no_change_count": 0,
            "repeat_state_count": 0,
            "events": [],
        }
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def classify_event(event, state):
    action = event["action"]
    fingerprint = event["screen_state_fingerprint"]
    evidence_added = event["evidence_added"]
    result_state = event.get("result_state", "stable")
    risk_level = event.get("risk_level", "R1")
    completion_claimed = event.get("completion_claimed", False)
    required_evidence_missing = event.get("required_evidence_missing", False)

    same_action = action == state.get("last_action")
    same_state = fingerprint == state.get("last_screen_state_fingerprint")

    no_change_count = state.get("no_change_count", 0)
    repeat_state_count = state.get("repeat_state_count", 0)

    if same_action and same_state and not evidence_added:
        no_change_count += 1
    else:
        no_change_count = 0

    if same_state and not evidence_added:
        repeat_state_count += 1
    else:
        repeat_state_count = 0

    decision = "continue"
    loop_code = None
    strategy = "keep"
    retry_original_action_allowed = True
    write_actions_frozen = False

    if result_state in {"payment_boundary", "sensitive_verification"}:
        decision = "stop"
        loop_code = f"stop.{result_state}"
        strategy = "stop"
        retry_original_action_allowed = False
        write_actions_frozen = True
    elif result_state == "unreadable_ui":
        decision = "stop"
        loop_code = "stop.unreadable_ui"
        strategy = "stop"
        retry_original_action_allowed = False
        write_actions_frozen = True
    elif result_state in {"verifier_conflict", "ambiguous_multiple_matches", "amount_changed"}:
        decision = "escalate"
        loop_code = f"escalate.{result_state}"
        strategy = "handoff_to_owner_or_human_review"
        retry_original_action_allowed = False
        write_actions_frozen = True
    elif result_state == "submit_unknown" or (risk_level in {"R3", "R4"} and result_state == "unknown"):
        decision = "recover"
        loop_code = "loop.submit_unknown"
        strategy = "recover.inspect_order_state"
        retry_original_action_allowed = False
        write_actions_frozen = True
    elif completion_claimed and required_evidence_missing:
        decision = "recover"
        loop_code = "loop.completion_claim_unverified"
        strategy = "recover.independent_verification"
        retry_original_action_allowed = False
    elif no_change_count >= 1:
        decision = "recover"
        loop_code = "loop.no_state_change"
        strategy = "recover.switch_reading_channel"
        retry_original_action_allowed = False
    elif repeat_state_count >= 2:
        decision = "recover"
        loop_code = "loop.page_backflow"
        strategy = "recover.switch_navigation_strategy"
        retry_original_action_allowed = False
    elif result_state == "async_loading":
        decision = "observe"
        loop_code = "loop.async_loading"
        strategy = "observe_again"
        retry_original_action_allowed = False

    state.update(
        {
            "last_action": action,
            "last_screen_state_fingerprint": fingerprint,
            "no_change_count": no_change_count,
            "repeat_state_count": repeat_state_count,
        }
    )

    record = {
        "ts": now_iso(),
        **event,
        "decision": decision,
        "loop_code": loop_code,
        "strategy": strategy,
        "retry_original_action_allowed": retry_original_action_allowed,
        "write_actions_frozen": write_actions_frozen,
        "no_change_count": no_change_count,
        "repeat_state_count": repeat_state_count,
    }
    state.setdefault("events", []).append(record)
    state["events"] = state["events"][-100:]
    return record


def update(args):
    path = state_path(args.run_id, args.state_file)
    state = load_state(path)
    event = {
        "run_id": args.run_id,
        "agent": args.agent,
        "action": args.action,
        "screen_state_fingerprint": args.screen_state_fingerprint,
        "evidence_added": parse_bool(args.evidence_added),
        "result_state": args.result_state,
        "risk_level": args.risk_level,
        "completion_claimed": parse_bool(args.completion_claimed),
        "required_evidence_missing": parse_bool(args.required_evidence_missing),
    }
    record = classify_event(event, state)
    save_state(path, state)
    return {"ok": True, "state_file": str(path), **record}


def view(args):
    path = state_path(args.run_id, args.state_file)
    return {"ok": True, "state_file": str(path), "state": load_state(path)}


def reset(args):
    path = state_path(args.run_id, args.state_file)
    if path.exists():
        path.unlink()
    return {"ok": True, "state_file": str(path), "reset": True}


def build_parser():
    parser = argparse.ArgumentParser(description="Loop guard for shopping automation")
    sub = parser.add_subparsers(dest="command", required=True)

    update_parser = sub.add_parser("update")
    update_parser.add_argument("--run-id", required=True)
    update_parser.add_argument("--agent", required=True)
    update_parser.add_argument("--action", required=True)
    update_parser.add_argument("--screen-state-fingerprint", required=True)
    update_parser.add_argument("--evidence-added", default="false")
    update_parser.add_argument("--result-state", default="stable")
    update_parser.add_argument("--risk-level", default="R1")
    update_parser.add_argument("--completion-claimed", default="false")
    update_parser.add_argument("--required-evidence-missing", default="false")
    update_parser.add_argument("--state-file")
    update_parser.set_defaults(func=update)

    view_parser = sub.add_parser("view")
    view_parser.add_argument("--run-id", required=True)
    view_parser.add_argument("--state-file")
    view_parser.set_defaults(func=view)

    reset_parser = sub.add_parser("reset")
    reset_parser.add_argument("--run-id", required=True)
    reset_parser.add_argument("--state-file")
    reset_parser.set_defaults(func=reset)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    result = args.func(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
