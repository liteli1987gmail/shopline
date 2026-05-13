# 权限与动作合同

## 1. 为什么使用合同模型

高风险购物动作不应只是“发一句指令”，而应经过一条可审计链路：

1. worker 草拟
2. 总包工头审核后发起权限请求
3. 权限系统判定 allow / deny
4. 总包工头签发本次非付款确认
5. worker 只执行该合同允许的动作
6. 独立角色完成 settlement check

## 2. Action Contract 对象

### 2.1 ActionContractDraft

由 worker 生成，表示“请求执行这个动作”，不是授权。

核心字段：

- `run_id`
- `draft_id`
- `drafting_agent`
- `requested_action`
- `subject_agent`
- `risk_level`
- `item_title`
- `selected_sku`
- `quantity`
- `seller`
- `total_cny`
- `address_summary`
- `ui_evidence`
- `stop_condition`
- `forbidden_next_actions`

worker 不得写入 `contractor_confirmation`。

### 2.2 Contract Review

由权限系统产生，表示策略判断结果。

核心字段：

- `decision`
- `matched_rule_id`
- `reason`
- `permission_ref`
- `expires_at`
- `single_use`

### 2.3 Contract Signature

由 `general-contractor` 产生，用于 R2/R3/R4 非付款确认。

核心字段：

- `contractor_confirmation`
- `confirmation_owner = general-contractor`
- `confirmed_scope`
- `confirmed_evidence_refs`
- `expires_on_change`

## 3. 动作权限表

项目策略配置见：

- [config/action-policy.json](/Users/a1/Documents/shopcart/config/action-policy.json)

核心动作：

| 动作 | 风险 | 执行者 | 特点 |
| --- | --- | --- | --- |
| `cart.add` | R2 | `order-agent` | 需要 contractor 确认 |
| `checkout.prepare_summary` | R3 | `order-agent` | 生成提交前摘要 |
| `order.submit_unpaid_once` | R3 | `order-agent` | 单次提交，形成未付款订单 |
| `payment.inspect_unpaid_order` | R4 | `payment-confirmation-agent` | 只核验，不付款 |
| `payment.advance_funds` | R5 | 无 | 当前禁用 |

### 3.1 界面按钮语义

项目正式采用以下按钮归类：

| 按钮文案 | 系统含义 | 是否付款 |
| --- | --- | --- |
| `加入购物车` | 写入购物车状态 | 否 |
| `立即购买` | 进入购买链路 | 否 |
| `领券购买` | 应用优惠并进入购买链路 | 否 |
| `提交订单` | 创建未付款订单 | 否 |

真正的付款边界只从显式支付推进控件或支付上下文开始，例如：

- `去付款`
- `立即支付`
- `确认支付`
- 免密支付确认
- 支付密码输入
- 支付宝收银台或等价支付页
- 支付验证码、生物识别确认

因此，`order.submit_unpaid_once` 的合同目标是“创建未付款订单”，不是“确认付款”。

## 4. deny case

权限系统必须拒绝：

- `requester_agent != general-contractor`
- `confirmation_owner != general-contractor`
- 缺少 `contractor_confirmation`
- 缺少动作要求的必要上下文
- R3/R4 已执行过或结果未知后再次申请同一单次动作
- 任何支付、代付、密码、OTP、生物识别相关动作
- 任何被策略标记为 disabled 的动作

## 5. R3 与 R4 的独立授权

`order.submit_unpaid_once` 与 `payment.inspect_unpaid_order` 必须单独审批。

原因：

- 一个负责改变订单状态
- 一个负责核实订单是否真实存在
- 二者的执行者不同
- 二者的证据要求不同
- 如果合并确认，会把“提交动作”和“核验动作”混成一个宽授权

## 6. 上下文失效

以下任一变化都使既有确认失效：

- 商品变了
- SKU 变了
- 数量变了
- 卖家变了
- 地址摘要变了
- 最终应付金额变了
- 页面状态进入更高风险阶段

## 7. 权限检查脚本

示例：

```bash
python3 scripts/policy_check.py check \
  --policy config/action-policy.json \
  --request examples/permission-request-submit-unpaid.json
```

输出必须明确：

- `decision`
- `reason`
- `risk_level`
- `permission_ref` 或 deny 原因
