# Shopcart Controlled Shopping Agent

这个仓库现在分成两层：

- `package/`
  - 设计迁移资料包，保留原始阅读顺序、评审标准和参考证据。
- 根目录项目物料
  - 基于最终方案重新构建的一套淘宝购物代理系统蓝图、策略配置、校验脚本、示例数据和自检工具。

## 目标

这个项目不追求“让 agent 尽量多做事”，而追求：

- 权限外置
- 动作边界清楚
- 执行者不能自证完成
- `提交订单` 与 `付款` 严格分离
- 结果未知时停止推进，而不是继续乱点
- 全流程可复盘、可审计

## 目录

- `docs/`
  - 系统设计正文、角色边界、权限合同、核验与恢复、审计与异步报告
- `config/action-policy.json`
  - 动作级权限策略
- `schemas/`
  - 合同、权限请求、会话清单、未付款核验结果的 JSON Schema
- `scripts/`
  - 权限检查、完成度核验、loop guard、会话 manifest 校验、审计日志写入、报告生成、自检
- `examples/`
  - 可直接喂给脚本的示例请求、示例报告和示例 manifest
- `logs/`
  - 运行时 JSONL 日志占位
- `reports/`
  - owner-readable 异步报告输出目录
- `state/loop/`
  - loop guard 状态文件目录

## 先读什么

1. [docs/system-design.md](/Users/a1/Documents/shopcart/docs/system-design.md)
2. [docs/role-contracts.md](/Users/a1/Documents/shopcart/docs/role-contracts.md)
3. [docs/permission-and-action-contracts.md](/Users/a1/Documents/shopcart/docs/permission-and-action-contracts.md)
4. [docs/verification-and-loop-control.md](/Users/a1/Documents/shopcart/docs/verification-and-loop-control.md)
5. [docs/audit-and-async-reporting.md](/Users/a1/Documents/shopcart/docs/audit-and-async-reporting.md)

## 最小自检

```bash
python3 scripts/materials_self_check.py
```

这会验证：

- 权限策略是否允许正确动作、拒绝错误动作
- 未付款订单双报告比对是否通过
- loop guard 是否能识别重复无变化和提交结果未知
- 会话 manifest 是否区分角色仿真和真实多 agent

## 常用示例

检查一次权限请求：

```bash
python3 scripts/policy_check.py check \
  --policy config/action-policy.json \
  --request examples/permission-request-submit-unpaid.json
```

核验未付款订单：

```bash
python3 scripts/completion_check.py verify-unpaid-order \
  --order-report examples/order-agent-submit-report.json \
  --payment-report examples/payment-confirmation-report.json
```

生成异步 owner 报告：

```bash
python3 scripts/report_builder.py generate \
  --completion-json examples/completion-result-matched.json \
  --output reports/example-unpaid-order-review.md
```

追加一条脱敏审计日志：

```bash
python3 scripts/audit_log.py append \
  --run-id demo \
  --agent general-contractor \
  --event permission_checked \
  --payload-json '{"action":"order.submit_unpaid_once","decision":"allow"}'
```

## 当前边界

- 当前项目构建的是“高风险购物代理系统的设计与控制物料”
- 不包含真实淘宝 UI 自动化接入层
- 不执行实际付款
- 不处理支付密码、验证码、生物识别、代付账号等敏感信息

## 资料包

若要回看最初的学习材料，请从：

- [package/README.md](/Users/a1/Documents/shopcart/package/README.md)

开始。
