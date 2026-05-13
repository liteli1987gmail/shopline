# 输入/流程控制文档

## 1. 文档范围

本文定义一个多 agent 协作系统的输入、流程控制与权限边界。目标场景是帮助视障用户通过 iOS 辅助功能完成淘宝购物流程，同时把可执行权限、下单权限、付款确认权限拆分，并把非付款确认委托给总包工头。

本文只描述流程与控制协议，不描述模型提示词细节，不实现代码。

论文引用说明：本文参考 `arXiv:2604.21375v2`，*Knowing When to STOP, RECOVER, and SEARCH: A Modular Framework for GUI Automation*。论文提出 VLAA-GUI 框架，核心是 GUI 自动化中的三类运行时控制：STOP、RECOVER、SEARCH。本文将其改写为购物场景中的强制完成度核验、循环恢复和按需检索规则。

## 2. 设计目标

1. 视障友好：所有系统输出必须能被 VoiceOver、朗读或盲文输入法清晰表达。
2. 权限优先：任何影响账户、购物车、地址、订单、支付的动作都必须由总包工头向权限 agent 申请授权；其他 agent 不得直接请求权限。
3. 人在回路：搜索、浏览、加购、提交形成未付款订单和未付款订单核验可以由总包工头确认；付款不由 agent 执行，未来如启用付款必须由主人本人单独授权。
4. 角色隔离：输入、决策、权限、下单、付款确认分离；权限只返回给总包工头，避免执行 agent 自行扩权。
5. 可暂停可恢复：用户可随时说“暂停”“继续”“退出”“取消订单”等自然语言命令。
6. 失败保守：不确定、界面变化、权限过期、用户沉默、敏感信息暴露时，默认暂停或终止，不继续高风险步骤。
7. 可审计：每个状态迁移、权限请求、包工头确认、失败原因都必须有事件记录。

## 2.1 论文方法映射

VLAA-GUI 的 Manager、Completeness Verifier、Loop Breaker 和 Search Agent 在本系统中映射如下：

| 论文模块 | 本系统角色 | 控制规则 |
| --- | --- | --- |
| Manager Agent | 总包工头 | 持有全局状态，决定下一步动作，但不直接越过权限或付款边界 |
| Completeness Verifier | 付款确认 agent + 总包工头完成度检查 | 任何完成声明都必须有 UI 可观察证据，尤其是加购、未付款订单创建和未付款订单核验 |
| Loop Breaker | 总包工头恢复策略 | 每步后检测重复动作、重复页面和无变化结果，触发切换交互方式或暂停 |
| Search Agent | 按需检索能力 | 仅当淘宝/iOS 流程陌生且有公开教程价值时调用；搜索结果只能作为辅助知识，不能替代当前 UI 证据 |
| Grounding Agent | 下单 agent 的可访问性定位能力 | 优先使用 iOS 辅助功能树；坐标或视觉推断只能作为低风险辅助 |

落地原则：

- STOP：不得因为“看起来完成”而结束；必须对照页面证据、状态变化和用户目标。
- RECOVER：连续无变化、重复页面、重复失败动作必须触发策略切换，不得原地循环点击。
- SEARCH：只有在流程未知时检索外部知识；外部知识不能授权购买、提交订单或付款。

## 2.2 执行拓扑声明

“多 agent 协作”必须区分两种执行形态：

- `role_emulation`：一个工具按角色顺序执行，总包工头、下单 agent、付款确认 agent 等只是可审计角色。它能证明权限隔离和流程分工，不能证明真实启动了多个 agent。
- `spawned_agents`：运行器真实创建多个 agent/session/worker，并记录各自 session id。只有这种模式可以称为真实多 agent 执行。

每次淘宝实操前必须生成或校验 `logs/<run_id>_agent-session-manifest.json`，并使用：

```bash
/Users/a1/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 scripts/agent-session-manifest.py validate --path logs/<run_id>_agent-session-manifest.json
```

无论是哪种模式，淘宝 UI 控制都必须是 `single_active_controller`：同一时刻只能有一个执行者操作界面。真实 spawned agents 可以并行做读取、审计、报告，但不能并行抢鼠标、抢焦点或同时点击淘宝控件。

## 3. 角色与职责

### 3.1 总包工头

总包工头是流程编排 agent，也是唯一的会话状态 owner。

职责：

- 接收输入 agent 归一化后的用户意图。
- 拆分任务，选择下一步 agent。
- 维护全局状态机、当前目标、上下文摘要、已授权能力、待确认事项。
- 发起、接收和记录所有非付款确认；其他 agent 只能把待确认事项交回总包工头。
- 向权限 agent 发起授权请求。
- 在每个 R2/R3/R4 非付款动作前暂停、核验证据并写入包工头确认。
- 在失败、暂停、恢复、终止时做一致的状态迁移。

限制：

- 不直接操作淘宝或 iOS 界面。
- 不生成付款动作。
- 不绕过权限 agent。
- 不保存用户支付密码、短信验证码、完整身份证号、完整银行卡号等敏感信息。

### 3.2 输入 agent

输入 agent 负责把用户通过语音、文本、盲文键盘、VoiceOver 交互产生的输入转成结构化意图。

启动前必须阅读 `docs/loop-recovery-rules.md` 的公共规则和 `Input Agent Rules`。

职责：

- 识别用户目标、约束、确认/取消/暂停/恢复命令。
- 复述关键输入供用户确认，尤其是商品名称、规格、数量、价格上限、收货地址别名。
- 对含糊输入发起澄清问题。
- 对敏感输入做最小化处理，例如只标记“用户正在输入支付密码”，不读取或转写密码内容。

限制：

- 不执行界面操作。
- 不申请高风险权限，只能把用户意图交给总包工头。
- 不直接判定 R2/R3/R4 确认有效性；确认请求必须交给总包工头处理。
- 不把用户临时口述的敏感信息写入长期上下文。

### 3.3 权限 agent

权限 agent 是安全边界，负责判断总包工头请求的动作是否允许、需要何种确认、令牌有效期和可执行范围。当前实现读取本地 Excel 工作簿 `permissions/local-permissions.xlsx`。

职责：

- 根据风险等级审批或拒绝能力请求。
- 只接受 `general-contractor` 的权限请求。
- 生成短时、单用途、可撤销的 permission token，并只返回给总包工头。
- 校验动作是否超出授权范围。
- 强制包工头确认点。
- 对 R2/R3/R4 非付款动作，要求上下文包含 `contractor_confirmation` 和 `confirmation_owner="general-contractor"`。
- 在风险升高时撤销权限并要求重新确认。
- 维护权限审计记录。

限制：

- 不直接操作界面。
- 不替总包工头确认购买，也不替用户确认付款。
- 不根据其他 agent 的“推测同意”授权高风险动作。
- 不接受下单 agent、付款确认 agent 或输入 agent 的直接权限请求。
- 不接受 worker agent 自行声明的 `contractor_confirmation`。

### 3.4 下单 agent

下单 agent 负责购物流程中的可操作步骤，例如搜索、筛选、进入商品页、选择规格、加入购物车、进入确认订单页。

职责：

- 通过 iOS 辅助功能执行已授权的界面操作。
- 每次动作前读取当前页面可访问性树或屏幕摘要，向总包工头报告。
- 对可能改变购物车、地址、优惠、发票、订单的动作向总包工头请求下一步，不直接请求权限 agent。
- 在提交订单前输出订单草案；总包工头确认并取得 `order.submit_unpaid_once` 后，只能点击一次“提交订单”形成未付款订单并停止。

限制：

- 不触碰支付密码、Face ID/Touch ID、短信验证码输入。
- 不保存或推断用户账号凭证。
- 未收到总包工头的已授权 ActionCommand 时，不得点击“加入购物车”“立即购买”“提交订单”等按钮。
- 不自行确认；需要确认时返回 `needs_contractor_confirmation` 给总包工头。
- 提交形成未付款订单后，不得点击任何付款或代付推进按钮。
- 发现页面元素不确定或疑似广告/诱导按钮时必须暂停。

### 3.5 付款确认 agent

付款确认 agent 只负责未付款订单核验流程，不负责搜索商品、修改购物车、提交订单或操作付款。

职责：

- 汇总未付款订单预期信息，包括商品、店铺、规格、数量、应付金额、运费、优惠、收货地址摘要。
- 向总包工头回报核验范围和证据，由总包工头确认是否进入核验。
- 在未付款订单列表或订单详情中查找对应订单，核对待付款状态、金额、店铺、商品、规格、数量和地址摘要。
- 核验后回报总包工头并写入异步本地报告，不点击付款、不发起代付、不读取代付账号。

限制：

- 不输入支付密码。
- 不代替用户完成生物识别确认。
- 不点击“去支付”“立即支付”“确认付款”“朋友代付/他人代付”或等价付款推进按钮。
- 不自行确认；需要确认时返回 `needs_contractor_confirmation` 给总包工头。
- 不修改订单内容；需要修改时退回总包工头重新编排。

## 4. 风险等级与权限模型

| 等级 | 名称 | 示例 | 默认策略 |
| --- | --- | --- | --- |
| R0 | 只读 | 读取页面、朗读商品信息、解释按钮 | 允许，但必须记录 |
| R1 | 低风险导航 | 搜索、筛选、翻页、打开商品详情 | 允许短时授权 |
| R2 | 账户或购物车变更 | 选择规格、加入购物车、改数量、选优惠、改地址别名 | 需要总包工头确认和短时 token |
| R3 | 结算准备与未付款订单创建 | 点击“立即购买”、进入确认订单页、读取/生成提交订单前摘要、单次点击“提交订单”形成未付款订单 | 进入确认页可由下单 agent 执行；点击“提交订单”必须取得总包工头确认和 `order.submit_unpaid_once`，执行者为下单 agent |
| R4 | 未付款订单核验 | 进入未付款订单列表/订单详情，核对订单存在、金额、店铺、商品和待付款状态 | 执行者为付款确认 agent；只能核验并写入异步报告，不得点击付款或代付 |
| R5 | 禁止或需人工接管 | 读取/输入密码、绕过系统验证、处理异常退款争议、修改账号安全设置 | 拒绝并终止相关流程 |

权限 token 要求：

- 单用途：只覆盖一个动作类型，例如 `cart.add` 或 `order.submit_prepare`。
- 短有效期：默认 60 秒；超过时间必须重新授权。
- 绑定上下文：绑定商品 ID/页面摘要 hash/金额上限/数量/收货地址摘要。
- 可撤销：用户说“取消”“暂停”“等等”时立即撤销未使用 token。
- 不可转让：token 只能由总包工头持有；worker agent 只接收具体动作、停止条件和证据要求。

## 5. 全局状态机

| 状态 | 进入条件 | 允许动作 | 退出条件 |
| --- | --- | --- | --- |
| `idle` | 会话未开始或上次任务结束 | 等待用户输入 | 收到购物意图后进入 `intake` |
| `intake` | 输入 agent 识别到新目标 | 澄清商品、预算、规格、数量、地址偏好 | 意图明确后进入 `planning`；用户取消进入 `terminated` |
| `planning` | 总包工头拥有足够上下文 | 拆分任务、评估风险、请求低风险权限 | 需要操作时进入 `permission_review` |
| `permission_review` | 总包工头请求能力 | 权限 agent 评估、向总包工头发 token 或拒绝 | 通过进入 `acting`；拒绝进入 `blocked` |
| `acting` | 有有效 token | 下单 agent 执行单步动作并回报 | 动作完成进入 `observe`；失败进入 `recovering` |
| `observe` | 单步动作完成 | 读取页面、更新上下文、执行完成度核验和循环检测 | 继续进入 `planning`；需要确认进入 `confirmation_wait`；疑似循环进入 `recovering` |
| `confirmation_wait` | 需要总包工头确认 | 核验证据、写入 `contractor_confirmation` | 确认进入 `permission_review`；不确认进入 `paused` 或 `terminated` |
| `paused` | 用户暂停、超时、来电、系统中断 | 撤销未用 token，保留恢复点 | 用户继续进入 `resume_check`；用户退出进入 `terminated` |
| `resume_check` | 用户请求继续 | 复核页面、金额、商品、地址、token 状态 | 一致进入 `planning`；不一致进入 `recovering` |
| `recovering` | 操作失败或状态不一致 | 解释问题、尝试低风险回退、请求用户选择 | 可恢复进入 `planning`；不可恢复进入 `blocked` |
| `blocked` | 权限拒绝或系统无法确认安全 | 停止高风险动作，给出原因 | 用户修改目标进入 `intake`；用户退出进入 `terminated` |
| `completed` | 购物流程完成 | 回报结果、清理临时权限 | 新任务进入 `intake`；结束进入 `idle` |
| `terminated` | 用户终止或安全终止 | 清理 token、写审计、停止操作 | 仅能由新会话回到 `idle` |

全局不变量：

- 任何时刻只有一个 agent 可以持有可执行 token。
- 持有可执行 token 的 agent 只能是 `general-contractor`。
- worker agent 不直接读取本地 Excel 权限表，也不直接调用权限 agent。
- R2/R3/R4 非付款动作必须经过 `confirmation_wait`。
- `confirmation_wait` 是总包工头状态；worker agent 不进入确认等待，也不能把自行生成的确认写入权限上下文。
- “提交订单”是交易承诺门禁，不属于下单 agent 的自主决策范围；但在当前流程中，下单 agent 在 `order.submit_unpaid_once` 授权下执行一次，目的仅为形成未付款订单。
- 淘宝点击“提交订单”后的直接页面结果，可能是未付款页或付款引导页；该跳转不等于付款，只是 R3 单次提交后的合法停止状态。
- 只有点击付款推进控件、选择代付、确认支付方式、输入支付验证或完成等价动作，才属于付款边界。
- 当前流程禁用朋友代付/他人代付；任何 agent 都不得读取或输入代付账号。
- R3 的“提交形成未付款订单”和 R4 的“检查未付款订单”必须由总包工头分开确认，不能把两者合并成一次确认。
- R2/R3/R4 权限上下文必须包含 `contractor_confirmation` 和 `confirmation_owner="general-contractor"`。
- 每个 UI 动作后必须进入 `observe`，并执行完成度核验与循环检测。
- 任何 `completed` 结论必须由总包工头和对应验证角色同时接受。
- 用户发出暂停/取消/退出后，当前动作序列必须停止；已触发但不可撤销的系统动作必须立即报告。

## 6. 各 agent 状态机

### 6.1 总包工头状态机

| 状态 | 说明 | 下一步 |
| --- | --- | --- |
| `orchestrator.ready` | 等待输入 agent 的结构化意图 | `orchestrator.parse_goal` |
| `orchestrator.parse_goal` | 校验商品目标、预算、收货约束 | 明确则 `orchestrator.plan_step`，不明确则向输入 agent 请求澄清 |
| `orchestrator.plan_step` | 选择下一步 agent 和动作风险等级 | 生成 `PermissionRequest` 或 `ContractorPrompt` |
| `orchestrator.wait_permission` | 等待权限 agent 审批 | 批准则派发动作，拒绝则进入 `orchestrator.blocked` |
| `orchestrator.dispatch` | 向执行 agent 发送不含原始权限表访问权的任务 | 等待 `ActionResult` |
| `orchestrator.verify_completion` | 对照 UI 可观察证据和成功标准 | 证据充分则继续，不充分则拒绝完成声明 |
| `orchestrator.detect_loop` | 检查重复动作、重复页面和无变化结果 | 触发策略切换、搜索或暂停 |
| `orchestrator.reconcile` | 对照页面、订单、金额和用户目标 | 一致则继续，不一致则恢复或暂停 |
| `orchestrator.confirm_non_payment` | 总包工头确认非付款动作 | 写入 `contractor_confirmation` 后继续；不确认则暂停 |
| `orchestrator.paused` | 暂停并保存恢复点 | 用户继续时进入 `orchestrator.resume_verify` |
| `orchestrator.resume_verify` | 复核恢复前后的页面和订单摘要 | 一致继续，不一致进入恢复 |
| `orchestrator.done` | 任务完成 | 清理会话临时状态 |

### 6.2 输入 agent 状态机

| 状态 | 说明 | 输出 |
| --- | --- | --- |
| `input.listen` | 接收语音、文本或辅助功能输入 | 原始输入事件 |
| `input.normalize` | 归一化命令、商品条件、确认词 | `UserIntent` |
| `input.disambiguate` | 处理歧义，例如“买上次那个”“便宜点” | `ClarificationRequest` |
| `input.confirm_capture` | 对关键参数复述确认 | `HumanConfirmedIntent` |
| `input.sensitive_mode` | 检测到密码/验证码等敏感输入 | 只输出 `SensitiveInputInProgress`，不输出内容 |
| `input.pause_command` | 识别暂停、取消、退出 | `ControlCommand` |

### 6.3 权限 agent 状态机

| 状态 | 说明 | 输出 |
| --- | --- | --- |
| `permission.idle` | 等待授权请求 | 无 |
| `permission.classify` | 评估风险等级和上下文绑定项 | `RiskAssessment` |
| `permission.need_contractor_confirmation` | 判断是否需要总包工头确认 | `ContractorPrompt` |
| `permission.grant` | 生成短时单用途 token | `PermissionGrant` |
| `permission.deny` | 拒绝危险或不完整请求 | `PermissionDenied` |
| `permission.revoke` | 暂停、过期、上下文变更时撤销 | `PermissionRevoked` |
| `permission.audit` | 写入审计事件 | `AuditEvent` |

### 6.4 下单 agent 状态机

| 状态 | 说明 | 权限要求 |
| --- | --- | --- |
| `order.observe` | 读取当前页面和可访问性树 | R0 |
| `order.search` | 搜索商品关键词 | R1 token |
| `order.filter` | 筛选价格、销量、店铺等 | R1 token |
| `order.inspect_item` | 打开商品详情并读摘要 | R1 token |
| `order.select_sku` | 选择规格、颜色、数量 | R2 token |
| `order.cart_change` | 加入购物车或改购物车数量 | R2 token |
| `order.prepare_checkout` | 点击立即购买、进入购物车结算或确认订单页，读取提交前摘要 | R3 token |
| `order.submit_prepare` | 到提交订单前，生成订单草案并等待确认 | R3 token |
| `order.submit_unpaid_once` | 点击一次“提交订单”形成未付款订单并立即停止 | R3 submit-unpaid token |
| `order.hand_off_to_payment` | 将未付款订单定位信息交给付款确认 agent | 无，交给付款确认 agent |

### 6.5 付款确认 agent 状态机

| 状态 | 说明 | 权限要求 |
| --- | --- | --- |
| `pay.receive_unpaid_order` | 接收下单 agent 的未付款订单定位信息 | R0 |
| `pay.confirm_inspection` | 请求总包工头确认是否允许进入未付款订单核验 | R4 包工头确认 |
| `pay.inspect_unpaid_order` | 查找并核对未付款订单，确认待付款状态，写入异步报告 | R4 inspection token；不得付款 |
| `pay.hand_off_to_user` | 提示用户如需付款必须自行完成 | agent 不持有支付输入权限 |
| `pay.observe_result` | 仅读取用户自行付款后的结果摘要，需单独授权 | R0/R4 视页面而定 |
| `pay.report` | 回报成功、失败、待处理状态 | 无 |

## 7. 消息协议

所有 agent 间消息都应使用结构化字段。字段名可在实现时映射为 JSON、protobuf 或事件对象；本文只定义语义，不限制技术格式。

### 7.1 通用信封

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `message_id` | 是 | 全局唯一 ID |
| `session_id` | 是 | 用户会话 ID |
| `trace_id` | 是 | 一次购物任务的链路 ID |
| `step_id` | 是 | 当前步骤 ID |
| `sender` | 是 | 发送 agent |
| `receiver` | 是 | 接收 agent |
| `type` | 是 | 消息类型 |
| `created_at` | 是 | 创建时间 |
| `risk_level` | 是 | R0-R5 |
| `requires_human` | 是 | 是否需要主人本人确认；当前非付款 R2/R3/R4 为否 |
| `payload` | 是 | 业务内容 |
| `audit_level` | 是 | `normal`、`sensitive`、`critical` |

### 7.2 核心消息类型

#### `UserIntent`

用于表达用户购物目标。

关键字段：

- `intent_type`：`search`、`compare`、`buy`、`cancel`、`pause`、`resume`、`terminate`。
- `product_query`：商品关键词。
- `constraints`：价格、规格、品牌、配送时间、店铺偏好。
- `quantity`：数量。
- `address_alias`：地址别名或摘要，不能含完整详细地址，除非用户明确授权朗读。
- `confidence`：意图识别置信度。

#### `PermissionRequest`

用于请求执行能力。

关键字段：

- `capability`：例如 `search.execute`、`cart.add`、`order.submit_prepare`。
- `requested_by`：必须为 `general-contractor`。
- `executor_agent`：将要执行动作的 agent，例如 `order-agent`。
- `risk_level`：动作风险等级。
- `scope`：商品、金额上限、数量、页面、按钮名称、有效时间。
- `reason`：为什么需要该权限。
- `rollback_possible`：是否可回退。
- `contractor_confirmation`：总包工头的非付款确认摘要；R2/R3/R4 必须有。
- `confirmation_owner`：确认归属；R2/R3/R4 必须为 `general-contractor`。

#### `PermissionGrant`

用于发放权限。

关键字段：

- `permission_token`：短时 token，只返回给总包工头。
- `capability`：被授权能力。
- `scope`：严格可执行范围。
- `expires_at`：过期时间。
- `single_use`：必须为 true。
- `executor_agent`：总包工头可调度的执行 agent。
- `revocation_conditions`：页面变化、用户暂停、金额变化、超时等。

#### `ActionCommand`

用于派发已授权动作。

关键字段：

- `authorization_ref`：总包工头内部授权引用，不暴露本地 Excel 权限源。
- `action_name`：动作名。
- `target`：目标元素的可访问性名称、页面摘要或候选按钮。
- `precondition`：执行前必须满足的页面条件。
- `postcondition`：执行后期望状态。

#### `ActionResult`

用于返回执行结果。

关键字段：

- `status`：`succeeded`、`failed`、`partial`、`uncertain`。
- `observed_page`：页面摘要。
- `changed_state`：是否改变购物车、订单、地址、金额。
- `actual_effect`：实际效果。
- `next_risk`：下一步风险等级建议。
- `error`：失败原因。

#### `VerifierResult`

用于强制核验动作或任务是否真的完成。

关键字段：

- `claim`：被验证的完成声明，例如“已加入购物车”。
- `observable_criteria`：可由 UI 观察到的成功标准。
- `evidence`：页面文本、焦点元素、成功 toast、订单号、购物车数量等。
- `decision`：`accept` 或 `reject`。
- `reason`：接受或拒绝原因。

#### `LoopCheck`

用于检测重复失败和原地循环。

关键字段：

- `last_actions`：最近动作摘要。
- `screen_state_fingerprint`：页面状态摘要或 hash。
- `no_change_count`：连续无可见变化次数。
- `repeat_state_count`：重复进入同一状态次数。
- `recommendation`：`keep`、`switch_modality`、`change_strategy`、`ask_user`、`search`。

#### `SearchRequest`

用于按需查询陌生 GUI 工作流。

关键字段：

- `query`：面向操作流程的明确问题。
- `reason`：为什么当前 UI 证据不足。
- `allowed_scope`：只能返回教程性文本，不得替代权限或包工头确认。
- `risk_limit`：默认只能辅助 R0/R1；R2/R3/R4 仍需重新由总包工头确认和授权。

#### `ContractorPrompt`

用于向总包工头请求非付款确认。

关键字段：

- `prompt_id`：确认请求 ID。
- `prompt_type`：`confirm_cart`、`confirm_order`、`confirm_unpaid_inspection`、`recover_choice`。
- `evidence_text`：供总包工头核对的证据文本。
- `confirmation_required`：总包工头必须写入的 `contractor_confirmation` 类型。
- `negative_options`：取消、返回修改、暂停。
- `timeout_seconds`：超时秒数。

#### `ControlCommand`

用于暂停、恢复、终止。

关键字段：

- `command`：`pause`、`resume`、`terminate`、`cancel_current_step`。
- `source`：用户、系统中断、权限 agent。
- `reason`：原因。
- `scope`：当前步骤、当前订单、整个会话。

## 8. 暂停、恢复、终止规则

### 8.1 暂停规则

触发条件：

- 用户说“暂停”“等一下”“别动”“先停”。
- 输入 agent 置信度低于阈值。
- 页面摘要与预期不一致。
- 出现金额、数量、地址、店铺变化。
- 权限 token 过期或被撤销。
- 系统出现电话、通知、登录态中断、App 跳转。
- 进入支付密码、短信验证码、生物识别等敏感阶段。

暂停动作：

- 总包工头进入 `paused`。
- 权限 agent 撤销所有未使用 token。
- 下单 agent 停止后续点击，仅允许 R0 观察。
- 付款确认 agent 若处于支付阶段，只提示用户当前状态，不继续操作。
- 系统朗读：“已暂停。我不会继续点击。你可以说继续、返回修改或退出。”

### 8.2 恢复规则

恢复条件：

- 用户明确说“继续”或等价表达。
- 输入 agent 确认这不是误触或背景语音。
- 总包工头完成恢复复核。

恢复复核：

- 当前 App 与页面是否仍是淘宝预期页面。
- 商品、规格、数量、金额、地址摘要是否与暂停前一致。
- 是否已进入更高风险阶段。
- 上一次权限 token 是否已过期；过期必须重新申请。

恢复结果：

- 一致：回到 `planning`，按下一步重新申请权限。
- 不一致：进入 `recovering`，向用户朗读差异并请求选择。
- 无法判断：进入 `blocked`，建议用户手动接管或重新开始。

### 8.3 终止规则

触发条件：

- 用户说“退出”“取消购物”“结束任务”。
- 权限 agent 判定 R5。
- 发生连续失败且无法安全恢复。
- 用户在高风险确认点超时或回答含糊。
- 系统检测到支付密码、验证码等敏感输入被 agent 试图读取。

终止动作：

- 撤销所有 token。
- 停止所有可执行 agent。
- 记录终止原因和最后安全状态。
- 向用户朗读：“已结束任务。我不会再操作淘宝。当前页面保持不变，请你自行确认是否需要退出或返回。”

## 9. 失败处理

### 9.1 失败分类

| 类型 | 示例 | 处理策略 |
| --- | --- | --- |
| 输入失败 | 语音识别不清、目标或约束含糊 | 澄清，不执行动作 |
| 权限失败 | 请求范围过大、缺包工头确认、token 过期 | 拒绝或重新确认 |
| 界面失败 | 找不到按钮、淘宝页面改版、弹窗遮挡 | 暂停，朗读页面摘要，请用户选择 |
| 业务失败 | 商品下架、规格无货、价格变化、运费变化 | 回到对比或确认流程 |
| 网络失败 | 页面加载失败、支付结果未知 | 暂停并提示用户不要重复支付，读取官方结果页 |
| 安全失败 | 触及密码、验证码、账号安全设置 | 立即终止相关流程 |
| 不确定失败 | agent 无法判断点击结果 | 停止高风险动作，只做观察和汇报 |
| 完成度失败 | agent 声称完成但缺少 UI 证据 | 拒绝完成声明，回到观察或恢复流程 |
| 循环失败 | 相同动作或相同页面反复出现 | 切换交互方式、改变策略、按需搜索或暂停 |

### 9.2 重试策略

- R0/R1 动作最多自动重试 2 次。
- 同一目标的同一动作连续 2 次无可见变化时，必须切换交互方式，例如从点击切换为 VoiceOver 焦点导航、搜索框输入或返回重进。
- 同一页面状态重复出现 3 次时，必须改变整体策略，例如重新搜索、换筛选条件、请求用户选择或按需检索公开教程。
- R2 动作重试前必须由总包工头再次确认上下文没有变化。
- R3/R4 不自动重试，必须重新读取摘要并取得总包工头确认。
- 未付款订单创建结果未知时，不重复点击“提交订单”；只能观察订单列表、付款页状态或提示总包工头人工复核。
- 支付结果未知时，不重复点击付款；只能观察支付结果页、订单列表或提示主人本人接管。

### 9.3 回退策略

- 可回退动作，例如筛选、翻页、返回上一页，可由下单 agent 在 R1 token 下执行。
- 购物车变更回退，例如删除商品、改数量，需要 R2 总包工头确认。
- 已提交订单不能假设可撤销；只能提示用户查看订单状态或人工取消。
- 已付款不能由本流程处理退款；转人工或进入独立售后流程。

## 10. 确认点

必须由总包工头确认的非付款节点：

1. 商品目标确认：商品关键词、预算、数量、关键规格。
2. 规格确认：颜色、尺寸、套餐、数量、价格。
3. 加入购物车或立即购买：明确将改变购物状态。
4. 收货信息确认：只朗读必要摘要，例如城市、街道简称、收件人称呼尾字、手机号后四位。
5. 优惠和发票确认：优惠券、红包、花呗/分期、发票抬头等可能影响金额或隐私的选项。
6. 提交订单形成未付款订单确认：商品、店铺、规格、数量、实付金额、运费、收货摘要。
7. 未付款订单核验确认：再次确认金额、店铺和核验范围；必须与提交订单分开。
8. 支付状态观察：只有用户自行付款后，agent 才可在单独授权下读取结果摘要；不得操作付款。

确认话术要求：

- 下单 agent、付款确认 agent、输入 agent 只能向总包工头提出待确认事项。
- 总包工头确认必须写入 `contractor_confirmation`，并记录证据来源。
- 金额、数量、地址摘要必须单独核对。
- 付款是唯一需要主人本人授权的环节；当前流程禁用付款自动化。

## 11. 淘宝购物主流程

1. `input.listen` 获取用户目标。
2. 总包工头进入 `intake`，确认商品、预算、数量、规格偏好。
3. 总包工头向权限 agent 申请 R1 搜索授权。
4. 下单 agent 搜索并朗读候选商品摘要。
5. 用户选择商品或要求继续筛选。
6. 下单 agent 打开商品详情并朗读关键信息。
7. 选择规格、数量前进入 R2 包工头确认。
8. 权限 agent 向总包工头发放 R2 token。
9. 下单 agent 选择规格或加入购物车。
10. 进入结算页前进入 R3 包工头确认。
11. 下单 agent 准备订单草案。
12. 下单 agent 朗读最终提交前订单摘要。
13. 总包工头自行确认“提交订单只形成未付款订单”后，权限 agent 向总包工头发放 R3 `order.submit_unpaid_once` token，执行者为下单 agent。
14. 下单 agent 点击一次“提交订单”，观察未付款页、付款引导页或订单定位信息，立即停止并回报页面状态；进入付款引导页不等于付款。
15. 下单 agent 先做第一层自检，回报页面位置、订单号或定位证据、状态、金额、店铺、商品、SKU、数量、地址摘要和是否出现付款控件。
16. 总包工头做第二层验收，检查下单 agent 报告是否字段完整、是否与授权上下文一致、是否满足停止条件和付款边界。
17. 总包工头不直接操作淘宝 UI 查找订单；它整理未付款订单预期信息，生成 R4 核验任务。
18. 总包工头自行确认“付款确认 agent 只检查未付款订单并写异步报告”后，权限 agent 向总包工头发放 R4 `payment.inspect_unpaid_order` 单用途授权；付款确认 agent 独立查找未付款订单并核对，不操作付款。
19. 付款确认 agent 将核验结论和证据汇报给总包工头，并写入本地日志。
20. 总包工头交叉比对下单 agent 的提交后报告和付款确认 agent 的独立核验报告。
21. 两份报告一致时，总包工头生成 `reports/run_<id>_unpaid-order-review.md`，结论为 `matched_unpaid_order`；不一致或证据不足时进入 `recovering`，不得声明完成。

## 11.1 未付款订单完成验证示例

`order-agent 自检` → `general-contractor 验收字段和授权一致性` → `payment-confirmation-agent 独立核验未付款订单` → `general-contractor 交叉比对并写报告`。

执行者不能自证完成。下单 agent 可以报告“已点击一次提交订单并停在未付款页或付款引导页”，但不能独自证明“未付款订单已经真实存在”。真实存在必须由付款确认 agent 在 R4 授权下独立核验，再由总包工头比对两份报告后写入异步报告。

## 12. 安全边界与禁止项

禁止行为：

- 读取、保存、转写或输入支付密码、登录密码、短信验证码。
- 诱导用户关闭 iOS 安全提示或降低辅助功能保护。
- 在总包工头未确认并获得对应 R3 授权时点击“提交订单”。
- 点击“朋友代付”“让他人代付”“去支付”“确认付款”等付款或代付推进按钮。
- 把一次确认复用于后续金额、商品、地址已变化的动作。
- 让 worker agent 直接索取、解释或复用包工头确认。
- 在支付结果未知时重复发起付款。
- 使用广告位、相似按钮、不可访问元素的推断结果执行高风险动作。
- 绕过淘宝、支付宝或 iOS 的系统级安全确认。

必须记录的审计事件：

- 用户目标和关键约束的确认摘要。
- 权限请求、批准、拒绝、撤销。
- 每个 R2/R3/R4 动作的 `contractor_confirmation` 和结果。
- 每个 R2/R3/R4 动作的 `confirmation_owner`，必须是 `general-contractor`。
- 未付款订单核验的异步报告路径。
- 每个动作后的完成度核验结果。
- 循环检测结果、策略切换原因和搜索请求。
- 金额、数量、地址、商品状态变化。
- 暂停、恢复、终止。
- 失败分类和恢复选择。

不应记录的内容：

- 支付密码、登录密码、短信验证码。
- 完整身份证号、完整银行卡号。
- 非必要的完整收货地址。
- 代付账号或其他付款凭证。
- 用户未授权的通讯录、相册、剪贴板内容。

## 13. 待确认事项

- 待确认淘宝目标环境：淘宝 App、淘宝网页版、天猫页面或混合跳转。
- 待确认支付边界：是否只允许停在支付页，由用户全程手动付款。
- 待确认 iOS 辅助功能能力：VoiceOver、语音控制、快捷指令、屏幕识别、盲文键盘的可用范围。
- 待确认日志保存策略：本地保存、云端保存、脱敏粒度和保留时长。
