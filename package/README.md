# Shopcart Design Transfer Package

这个资料包不是为了让另一个模型照抄 `shopline`，而是为了让它学会独立设计一类系统：

> 面向高风险任务的多 agent 协作系统，必须做到可授权、可拒绝、可核验、可复盘。

## 资料包结构

- `00-design-brief.md`
  - 先读。它解释这个系统的灵魂、风险模型、角色分工和关键边界。
- `01-reading-order.md`
  - 告诉模型应该按什么顺序读后面的材料，避免一上来掉进实现细节。
- `02-claude-code-task.md`
  - 可直接粘贴给 Claude Code 的任务书。
- `03-review-rubric.md`
  - 用来判断它给出的设计是否真的学到了重点。
- `04-core-design-answers.md`
  - 对“如何拆角色、如何划权限、如何防止自证、如何处理未知结果、如何隔离高风险、如何做审计日志”的完整回答。
- `reference/docs/`
  - 经过挑选的关键设计文档。
- `reference/scripts/`
  - 经过挑选的关键执行脚本，证明约束不是口头原则，而是能落地检查。

## 推荐使用方式

1. 先把 `00-soul-document.md` 发给模型。
2. 再让它读 `04-core-design-answers.md`，理解这些核心问题的标准答案。
3. 然后发 `02-claude-code-task.md`，要求它先独立设计，不要马上模仿参考项目。
4. 等它给出第一版架构后，再让它按 `01-reading-order.md` 阅读 `reference/`。
5. 最后用 `03-review-rubric.md` 评估它的设计是否到位。

## 为什么不是直接给完整仓库

完整仓库更适合：

- 接手维护
- 继续实现
- 对照检查遗漏

但如果目标是“教会一个模型独立设计这种系统”，最佳顺序是：

1. 先给原则
2. 再给关键证据
3. 最后才给完整实现

这样它学到的是方法，不只是文件名。

## 参考项目来源

本资料包整理自本机项目：

`/Users/a1/Documents/shopline`

整理日期：

`2026-05-13`
