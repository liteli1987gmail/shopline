#!/usr/bin/env python3

import argparse
import json
from pathlib import Path


REQUIRED_AGENTS = {
    "general-contractor",
    "order-agent",
    "payment-confirmation-agent",
}


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_manifest(manifest):
    issues = []
    execution_mode = manifest.get("execution_mode")
    if execution_mode not in {"role_emulation", "spawned_agents"}:
        issues.append("execution_mode must be role_emulation or spawned_agents")

    if manifest.get("permission_token_holder") != "general-contractor":
        issues.append("permission_token_holder must be general-contractor")

    if manifest.get("ui_control_policy") != "single_active_controller":
        issues.append("ui_control_policy must be single_active_controller")

    agents = manifest.get("agents") or []
    by_name = {agent.get("agent"): agent for agent in agents}
    missing_agents = sorted(REQUIRED_AGENTS - set(by_name))
    if missing_agents:
        issues.append(f"missing required agents: {', '.join(missing_agents)}")

    token_holders = [agent.get("agent") for agent in agents if agent.get("permission_token_holder") is True]
    if token_holders != ["general-contractor"]:
        issues.append("only general-contractor may be the permission token holder")

    contractor = by_name.get("general-contractor") or {}
    if contractor.get("taobao_ui_control") != "none":
        issues.append("general-contractor must not operate Taobao UI")

    for worker_name in ["order-agent", "payment-confirmation-agent"]:
        worker = by_name.get(worker_name) or {}
        if worker and worker.get("taobao_ui_control") != "handoff_only":
            issues.append(f"{worker_name} must use handoff_only Taobao UI control")

    if execution_mode == "role_emulation":
        if manifest.get("emulation_disclosure") is not True:
            issues.append("role_emulation requires emulation_disclosure=true")
    elif execution_mode == "spawned_agents":
        if manifest.get("emulation_disclosure") is not False:
            issues.append("spawned_agents requires emulation_disclosure=false")
        for worker_name in ["order-agent", "payment-confirmation-agent"]:
            worker = by_name.get(worker_name) or {}
            if worker.get("spawned") is not True:
                issues.append(f"{worker_name} must be spawned in spawned_agents mode")
            if worker.get("session_id") in (None, "", "emulated"):
                issues.append(f"{worker_name} must carry a real session_id in spawned_agents mode")

    handoffs = manifest.get("ui_control_handoffs") or []
    if not handoffs:
        issues.append("ui_control_handoffs must be declared")

    return {
        "ok": not issues,
        "issues": issues,
        "execution_mode": execution_mode,
        "agent_count": len(agents),
    }


def build_parser():
    parser = argparse.ArgumentParser(description="Validate multi-agent session manifests")
    parser.add_argument("--manifest", required=True)
    return parser


def main():
    args = build_parser().parse_args()
    result = validate_manifest(load_json(args.manifest))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result.get("ok") else 1)


if __name__ == "__main__":
    main()
