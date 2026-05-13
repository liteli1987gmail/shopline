#!/usr/bin/env python3

import argparse
import json
from pathlib import Path


ALLOWED_STATUSES = {"matched_unpaid_order", "not_matched", "uncertain"}


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def render_report(payload):
    status = payload.get("final_status")
    if status not in ALLOWED_STATUSES:
        raise ValueError(f"unsupported final_status: {status}")

    lines = [
        "# 未付款订单异步复核报告",
        "",
        f"- 结论：`{status}`",
        f"- 验证结论：`{payload.get('verifier_outcome', 'unknown')}`",
        f"- 任务目标：{payload.get('task_goal', '未提供')}",
        f"- 约束摘要：{payload.get('constraints', '未提供')}",
        "",
        "## 订单摘要",
        "",
        f"- 店铺：{payload.get('seller', '未提供')}",
        f"- 商品：{payload.get('item_title', '未提供')}",
        f"- SKU：{payload.get('selected_sku', '未提供')}",
        f"- 数量：{payload.get('quantity', '未提供')}",
        f"- 待支付金额：{payload.get('total_cny', '未提供')}",
        f"- 地址摘要：{payload.get('address_summary', '未提供')}",
        f"- 订单状态：{payload.get('unpaid_status', '未提供')}",
        f"- 订单定位：{payload.get('order_locator', '未提供')}",
        "",
        "## 证据",
        "",
        f"- 提交侧证据：{payload.get('submit_evidence', '未提供')}",
        f"- 核验侧证据：{payload.get('inspection_evidence', '未提供')}",
        f"- 未执行付款动作：{payload.get('no_payment_operation') is True}",
        "",
        "## 差异与缺失",
        "",
        f"- mismatches：`{json.dumps(payload.get('mismatches', []), ensure_ascii=False)}`",
        f"- missing：`{json.dumps(payload.get('missing', []), ensure_ascii=False)}`",
        f"- tolerated_missing：`{json.dumps(payload.get('tolerated_missing', []), ensure_ascii=False)}`",
        "",
        "## 边界声明",
        "",
        "本报告只说明是否存在一笔匹配的未付款订单。",
        "本系统没有执行付款、代付、密码输入、验证码输入或生物识别确认。",
        "",
    ]
    return "\n".join(lines)


def generate(args):
    completion = load_json(args.completion_json)
    payload = completion.get("report_payload", completion)
    report = render_report(payload)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    return {"ok": True, "report_path": str(output)}


def build_parser():
    parser = argparse.ArgumentParser(description="Generate owner-readable unpaid-order reports")
    sub = parser.add_subparsers(dest="command", required=True)

    create = sub.add_parser("generate")
    create.add_argument("--completion-json", required=True)
    create.add_argument("--output", required=True)
    create.set_defaults(func=generate)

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
