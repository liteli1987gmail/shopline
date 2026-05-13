# Reference Selection Notes

这组参考文件是从 `shopline` 项目中挑出来的“最少但够用”的设计证据。

## 文档

- `docs/tool-execution-contract.md`
  - 总合同。看系统如何把职责、禁止项、权限和验收写成通用约束。
- `docs/flow-control.md`
  - 全流程。看多 agent 如何串联，尤其是 R3/R4 分离。
- `docs/action-contract-model.md`
  - 合同化思路。看一个动作如何从草拟、审核、签发、执行到结算核验。
- `docs/general-contractor.md`
  - 总包工头视角。看谁负责统筹、确认、交叉比对和写报告。
- `docs/order-agent-runbook.md`
  - 执行 agent 视角。看如何定义“能做什么”和“做到哪一步必须停”。
- `docs/payment-confirmation-agent.md`
  - 独立核验视角。看为什么它检查未付款订单，但不能付款。
- `docs/loop-recovery-rules.md`
  - 循环与恢复。看哪些错误需要重读、换策略或停止。

## 脚本

- `scripts/shopline-contract-check.py`
  - 总体契约自检。看“文档原则”如何被测试。
- `scripts/completion-verifier.py`
  - 完成度核验。看两份报告如何交叉比对。
- `scripts/loop-state-tracker.py`
  - 循环检测。看 no-change、重复状态、submit unknown 如何触发恢复策略。

## 阅读建议

先读资料包外层摘要，再读这些 reference。

如果一上来直接看脚本，容易把系统误解成“几个校验工具”；
如果只看摘要不看脚本，又会误以为这些规则只是口头约定。

两者合起来，才是完整设计。

