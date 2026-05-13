# 审计与异步报告

## 1. 审计目的

日志不是记流水账，而是回答：

- 谁发起？
- 谁申请？
- 谁批准？
- 谁执行？
- 谁核验？
- 为什么继续或停止？

## 2. 建议日志字段

每条 JSONL 事件建议包含：

- `ts`
- `run_id`
- `trace_id`
- `step_id`
- `agent`
- `event`
- `risk_level`
- `action`
- `decision`
- `permission_ref`
- `contractor_confirmation_ref`
- `screen_state_fingerprint`
- `evidence_refs`
- `loop_decision`
- `verifier_status`
- `stop_reason`

## 3. 必须记录

- 用户目标和约束摘要
- 权限请求、批准、拒绝、撤销
- R2/R3/R4 的 contractor 确认
- 每次 UI 动作后的观察摘要
- completion check 结果
- loop 分类与策略切换
- 未付款订单核验报告路径
- 暂停、恢复、终止

## 4. 不得记录

- 支付密码
- 登录密码
- OTP
- 完整银行卡号
- 完整身份证号
- 完整地址
- 完整手机号
- 代付账号

## 5. 异步报告类型

### 5.1 进度报告

- 找到候选商品
- 已加购
- 已准备提交前摘要

### 5.2 风险报告

- 已执行 R3，等待独立核验
- 订单结果未知，已冻结推进
- 付款边界触发，已停止

### 5.3 人工介入报告

- 多笔相似订单无法区分
- 金额变化需要重新确认
- 验证冲突无法自动消解

## 6. Owner-readable 未付款报告

报告必须明确：

- 目标任务
- 商品、卖家、SKU、数量、金额
- 当前订单状态
- order-agent 的提交证据
- payment-confirmation-agent 的核验证据
- 是否有字段冲突
- 是否存在缺失证据
- 明确写出：未执行付款动作

生成示例：

```bash
python3 scripts/report_builder.py generate \
  --completion-json examples/completion-result-matched.json \
  --output reports/example-unpaid-order-review.md
```

## 7. 报告结论

允许的最终结论：

- `matched_unpaid_order`
- `not_matched`
- `uncertain`

不允许写出：

- `已付款`
- `付款成功`
- `支付完成`

当前系统的终点是：

> 已确认存在一笔匹配的未付款订单，且系统没有执行付款。

## 8. 审计写入脚本

项目提供最小 JSONL 写入器：

```bash
python3 scripts/audit_log.py append \
  --run-id demo \
  --agent general-contractor \
  --event permission_checked \
  --payload-json '{"action":"order.submit_unpaid_once","decision":"allow"}'
```

写入器会对常见敏感键名做默认脱敏，例如：

- `password`
- `otp`
- `full_address`
- `phone`
- `delegate_pay_account`
- `card_number`
