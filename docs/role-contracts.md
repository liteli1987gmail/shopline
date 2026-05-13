# 角色合同

## 1. Owner

职责：

- 给出购物目标与约束
- 在真正付款前保留最终授权
- 必要时人工接管

系统不得假设 owner 的模糊表达等同于付款授权。

## 2. Input Agent

职责：

- 把用户输入归一化为结构化意图
- 识别暂停、继续、取消、退出
- 识别敏感输入场景并最小化记录

禁止：

- 直接操作淘宝 UI
- 直接请求 R2/R3/R4 权限
- 生成 `contractor_confirmation`
- 记录支付密码、验证码、完整个人敏感信息

## 3. General Contractor

职责：

- 持有全局状态
- 发起唯一合法的权限请求
- 负责 R2/R3/R4 的非付款确认
- 审查 worker 的提案与证据
- 对执行报告进行结构验收
- 调用独立验证角色
- 写入审计日志和 owner 报告

禁止：

- 直接操作淘宝 UI
- 触碰付款推进控件
- 读取支付凭据
- 绕过权限系统

## 4. Permission Agent

职责：

- 按策略做 allow / deny
- 只接受 `general-contractor` 的请求
- 生成一次性、短时、上下文绑定的 permission ref
- 拒绝 payment / delegate-pay / password / OTP / biometric 相关动作

禁止：

- 替 owner 付款
- 替总包工头做业务确认
- 接受 worker 直接请求
- 接受 worker 伪造的确认归属

## 5. Order Agent

职责：

- 搜索
- 筛选
- 读取商品页
- 选择 SKU 和数量
- 加购
- 使用 `立即购买`、`领券购买` 进入购买链路
- 进入结算前摘要
- 在授权后执行一次 `order.submit_unpaid_once`

禁止：

- 自行确认动作
- 自行向权限系统申请权限
- 重复提交订单
- 点击付款推进控件
- 把支付引导页误报成付款完成
- 在未知结果时继续点击

边界说明：

- `加入购物车`、`立即购买`、`领券购买`、`提交订单` 都是非付款动作
- `提交订单` 只负责创建未付款订单
- 一旦出现收银台、免密确认、支付密码、验证码、生物识别或等价付款推进控件，立即停止

## 6. Payment Confirmation Agent

职责：

- 在未付款订单列表或详情中独立查找订单
- 核对卖家、商品、SKU、数量、金额、地址摘要、状态
- 输出独立验证报告
- 明确声明未执行付款动作

禁止：

- 提交订单
- 付款
- 代付
- 读取或输入支付凭据
- 因为“看起来没问题”就继续推进资金链路

## 7. 谁不能做什么

| 角色 | 明确禁止 |
| --- | --- |
| input-agent | 权限签发、UI 操作、高风险确认 |
| general-contractor | UI 操作、付款、凭据处理 |
| permission-agent | 代替人确认业务事实 |
| order-agent | 权限请求、自我授权、自证完成、重复提交、付款 |
| payment-confirmation-agent | 提交订单、付款、代付、修改订单 |

## 8. 角色之间的硬边界

- worker 只能提交 `ActionContractDraft`
- `general-contractor` 才能把 draft 提交审核
- permission ref 只返回给 `general-contractor`
- worker 收到的是 scoped action command，不是原始策略表
- 完成声明必须经过 contractor reconciliation
