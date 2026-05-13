# 推荐阅读顺序

## Phase 1: 先建立设计模型

先读：

1. `00-soul-document.md`
2. `04-core-design-answers.md`
3. `00-design-brief.md`
4. `02-claude-code-task.md`

目标：

- 先理解“为什么要这么设计”
- 不要一开始沉入实现细节

## Phase 2: 看架构合同

再读：

1. `reference/docs/tool-execution-contract.md`
2. `reference/docs/flow-control.md`
3. `reference/docs/action-contract-model.md`

重点观察：

- 权限如何外置
- 非付款确认如何交给总包工头
- R3 与 R4 为什么要分开
- worker 为什么不能自证完成
- `提交订单` 与 `付款` 如何分离

## Phase 3: 看角色 runbook

再读：

1. `reference/docs/general-contractor.md`
2. `reference/docs/order-agent-runbook.md`
3. `reference/docs/payment-confirmation-agent.md`

重点观察：

- 每个 agent 的职责边界
- 谁能发起请求，谁只能等待
- 谁能操作 UI，谁不能
- 什么情况下停止、上报、切换策略

## Phase 4: 看故障与恢复

读：

1. `reference/docs/loop-recovery-rules.md`

重点观察：

- 错误类型如何分类
- 哪些情况可以继续观察
- 哪些情况必须换策略
- 哪些情况直接停止

## Phase 5: 看“原则怎样变成程序”

读：

1. `reference/scripts/shopline-contract-check.py`
2. `reference/scripts/completion-verifier.py`
3. `reference/scripts/loop-state-tracker.py`

重点观察：

- 文档约束如何被脚本化
- allow/deny 怎么变成可执行结果
- 完成核验如何判断 mismatches
- loop breaker 如何根据状态给出 recover 策略

## Phase 6: 回到当前业务做设计复述

这时再要求模型回答：

- 当前淘宝购物系统里，各角色为什么这样拆
- 权限边界为什么这样划
- 为什么 `提交订单` 与 `付款` 不能混在一起
- 如果要复刻这个系统，哪些机制是绝对不能删的
- 哪些设计是为了降低误操作和误判风险

如果它只会复述动作步骤，而不能解释这些设计为何存在，说明还没有真正理解。
