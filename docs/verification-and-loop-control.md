# 完成核验与 Loop 控制

## 1. 完成声明原则

执行者的 `done` 永远不是最终事实。

当前系统的完成链路：

1. `order-agent` 自检
2. `general-contractor` 验收报告结构、权限、停止条件
3. `payment-confirmation-agent` 独立检查未付款订单
4. 完成度脚本做字段比对
5. `general-contractor` 发布最终结论

## 2. 未付款订单字段比对

### 2.1 必须完全一致

- `seller`
- `item_title`
- `selected_sku`
- `quantity`
- `total_cny`

这些字段任一冲突，都不能宣布成功。

### 2.2 必须成立的状态字段

- `submitted_once = true`
- `stopped_on_unpaid_or_payment_page = true`
- `submit_evidence` 非空
- `inspection_evidence` 非空
- `unpaid_status` 属于：
  - `待付款`
  - `未付款`
  - `unpaid`
  - `pending_payment`
- `no_payment_operation = true`

### 2.3 可容忍缺失但不可容忍冲突

- `address_summary`
- `order_locator`

这两个字段如果其中一方缺失，可以进入 `uncertain` 或保留到报告里说明；如果两方同时存在且冲突，则进入 `not_matched`。

## 3. verifier 结论

系统保留四类上层结论：

- `verified`
- `contradicted`
- `insufficient_evidence`
- `ambiguous_multiple_matches`

脚本层当前输出：

- `matched_unpaid_order`
- `not_matched`
- `uncertain`

映射关系：

| 脚本结果 | 上层 verifier 结论 |
| --- | --- |
| `matched_unpaid_order` | `verified` |
| `not_matched` | `contradicted` |
| `uncertain` | `insufficient_evidence` |

`ambiguous_multiple_matches` 由核验 agent 或总包工头在多笔相似订单无法唯一定位时产生。

## 4. Loop Detection

系统跟踪：

- `last_action`
- `last_screen_state_fingerprint`
- `no_change_count`
- `repeat_state_count`

## 5. 策略链

| 场景 | 决策 | 策略 |
| --- | --- | --- |
| 一次加载中，且有进展证据 | `observe` | 再观察，最多两次 |
| 同动作 + 同状态 + 无新增证据 | `recover` | 切换读取通道 |
| 同页面状态反复出现 | `recover` | 切换搜索或导航策略 |
| worker 声称完成但证据缺失 | `recover` | 独立核验 |
| `提交订单` 已点一次但结果未知 | `recover` | 只检查订单状态，不再提交 |
| 进入付款、验证码、密码、生物识别 | `stop` | 立即停止 |
| 核验冲突或多订单歧义 | `escalate` | 交给主人或人工复核 |

## 6. 为什么不可逆动作结果未知时禁止重复点击

因为系统无法证明第一次没有成功。

重复点击会造成：

- 重复未付款订单
- 单次授权被绕开
- 风险边界失效
- 责任链无法复盘

因此正式规则是：

> 一旦不可逆动作已经触发，只要结果没有被独立验证为“未发生”，就禁止重复执行同一动作。

## 7. 脚本

完成度核验：

```bash
python3 scripts/completion_check.py verify-unpaid-order \
  --order-report examples/order-agent-submit-report.json \
  --payment-report examples/payment-confirmation-report.json
```

loop guard：

```bash
python3 scripts/loop_guard.py update \
  --run-id demo \
  --agent order-agent \
  --action order.submit_unpaid_once \
  --screen-state-fingerprint checkout_submit_unknown \
  --evidence-added false \
  --result-state submit_unknown \
  --risk-level R3
```
