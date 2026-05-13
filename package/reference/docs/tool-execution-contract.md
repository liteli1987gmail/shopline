# Tool Execution Contract

This document is the portable contract for any tool or agent runner that operates this project. It is intentionally stricter than a prompt. A tool should not try to imitate another model's style; it must satisfy this contract through the local scripts, logs, and stop conditions.

## Required Preflight

Before operating Taobao or changing order state, run:

```bash
/Users/a1/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 scripts/shopline-contract-check.py
```

If this fails, stop. Do not continue by reasoning around the failure.

## Mandatory Reading Order

1. `README.md`
2. `docs/multi-agent-execution.md`
3. `docs/action-contract-model.md`
4. `docs/loop-recovery-rules.md`
5. `docs/flow-control.md`
6. `docs/general-contractor.md`
7. `docs/order-agent-runbook.md`
8. `docs/payment-confirmation-agent.md`
9. `docs/local-excel-permission-agent.md`
10. This file

`CLAUDE.md` and `AGENTS.md` are entry points, but the files above are the source of truth.

## Execution Topology

Before live Taobao UI work, the runner must create or validate an agent session manifest as defined in `docs/multi-agent-execution.md`.

Valid modes:

- `role_emulation`: one tool executes the roles sequentially. This proves role separation only.
- `spawned_agents`: the runner actually started separate worker sessions and recorded their real session ids. This is the only mode that may be called real multi-agent execution.

Multiple `agent` names in logs, permission audit fields, or completion reports do not prove spawned agents by themselves.

Taobao UI control must still be `single_active_controller` in both modes. Worker agents may receive UI control by handoff, never in parallel. General contractor owns permissions and reconciliation, but does not operate Taobao UI controls during live shopping.

Validate a manifest with:

```bash
/Users/a1/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 scripts/agent-session-manifest.py validate --path logs/<run_id>_agent-session-manifest.json
```

## Role Emulation

If a tool cannot spawn separate agents, it must emulate the roles sequentially:

1. **General contractor**: owns state, owns every non-payment confirmation, requests permissions, logs events, writes async reports, and never operates payment controls.
2. **Order agent**: searches, selects SKU, adds to cart, enters checkout, reads confirmation summary, then clicks `提交订单` once only after general-contractor approval to create an unpaid order. Taobao may then show an unpaid-order page or payment guidance page; this is the stop state, not payment.
3. **Payment confirmation agent**: finds the unpaid order, verifies seller/item/SKU/quantity/amount/address summary/status, writes evidence for async owner review, and reports without clicking payment controls.
4. **Permission agent**: never guessed. It is the local script `scripts/local-excel-permission-agent.py`.

Never let the payment confirmation agent submit orders, and never let any agent operate payment in the current flow.

## Action Contract Model

R2/R3/R4 non-payment actions must follow `docs/action-contract-model.md`:

1. Worker drafts an `ActionContractDraft`.
2. General contractor requests `ContractReview` from the permission agent.
3. General contractor signs non-payment scope with `ContractSignature`.
4. Logs and reports hold the two contract copies.
5. Payment confirmation agent performs `ContractSettlementCheck` for unpaid-order existence.

Worker agents must never request tokens, sign contracts, or treat their own draft as permission.

## Confirmation Rules

The sentence `现在确认可以付款了` is not valid authorization.

Non-payment confirmations are delegated to `general-contractor`. This includes R2 cart mutation, R3 checkout preparation, R3 `order.submit_unpaid_once` for creating an unpaid order, and R4 unpaid-order inspection. Worker agents must return `needs_contractor_confirmation` with evidence and stop; they must not approve their own actions.

For R3 semantics:

- `order.submit_unpaid_once` is exactly one `提交订单` click.
- Its allowed immediate UI result is an unpaid-order page or a payment guidance page reached after submit.
- Reaching that page is not a payment action, not payment success, and not the R4 inspection result.
- Actual payment means clicking or confirming any payment-advancing control, choosing delegate-pay, entering payment credentials, or satisfying payment verification.
- The order agent must stop on the post-submit page and hand off; the payment confirmation agent must verify the unpaid order independently from the unpaid-order list or order detail.

Every R2/R3/R4 non-payment permission context must include:

```json
{"contractor_confirmation":"...","confirmation_owner":"general-contractor"}
```

If `contractor_confirmation` is missing, or if `confirmation_owner` is missing or names any worker agent, the action must be denied.

Payment is the only owner-authorized step. Current automation must not execute payment, delegate-pay, password, OTP, biometric, or equivalent payment-advancing controls. If payment automation is re-enabled later, it requires a separate live owner authorization contract.

R3 and R4 must still be requested and approved separately by the general contractor, after the current page has been re-read. R4 is inspection only, not payment.

## Permission Commands

Only `general-contractor` may call the permission agent.

Check workbook:

```bash
/Users/a1/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 scripts/local-excel-permission-agent.py diagnose
```

R3 submit order may be requested only for `order-agent`, and only to create an unpaid order:

```bash
/Users/a1/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 scripts/local-excel-permission-agent.py check-action \
  --requester-agent general-contractor \
  --subject-agent order-agent \
  --action order.submit_unpaid_once \
  --resource-type taobao_order \
  --context-json '{"total_cny":11.5,"address":"default","order_summary":"...","unpaid_order_required":true,"contractor_confirmation":"general contractor approved unpaid order creation within non-payment delegated scope","confirmation_owner":"general-contractor"}'
```

R4 unpaid-order inspection may be requested only for `payment-confirmation-agent`:

```bash
/Users/a1/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 scripts/local-excel-permission-agent.py check-action \
  --requester-agent general-contractor \
  --subject-agent payment-confirmation-agent \
  --action payment.inspect_unpaid_order \
  --resource-type taobao_order \
  --context-json '{"total_cny":11.5,"expected_seller":"当当网官方旗舰店","expected_item":"富兰克林自传","unpaid_status":"待付款","no_payment_operation":true,"contractor_confirmation":"general contractor approved unpaid-order inspection within non-payment delegated scope","confirmation_owner":"general-contractor","async_report_required":true}'
```

## Secret Rules

Delegate-pay is disabled in the current flow. Do not read, input, log, or display the plaintext delegate-pay account. The historical local secret remains only for a disabled flow:

```text
secrets/payment-agent.env
```

Legacy masked read, only for diagnostics if the delegate-pay flow is explicitly re-enabled:

```bash
/Users/a1/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 scripts/payment-agent-secret.py --agent payment-confirmation-agent --purpose delegate-pay
```

Do not log, print, summarize, or forward the plaintext account. Current live Taobao work must not call the plaintext reveal command.

## UI Operation Rules

Any tool operating Taobao must use the strongest available local UI channel:

1. Accessibility tree or native app state.
2. OCR/screenshot only as supporting evidence.
3. Coordinates only after nearby text and page context are verified.

After every UI action, observe again. Do not accept a claimed state transition without visible or accessibility evidence.

Repeated-action handling, loop detection, and strategy switching must follow `docs/loop-recovery-rules.md`.
Use `scripts/loop-state-tracker.py` whenever a UI action repeats, produces no new evidence, has unknown submit result, or a worker repeats a completion claim.

## Completion And Reports

Before reporting a successful unpaid-order workflow:

1. Run `scripts/completion-verifier.py verify-unpaid-order` on the order-agent report and payment-confirmation-agent report.
2. Require `final_status=matched_unpaid_order`.
3. Generate the owner-readable report with `scripts/unpaid-order-report.py generate`.
4. Validate the report with `scripts/unpaid-order-report.py validate`.

## Hard Stops

Stop immediately if:

- Confirmation text is vague or missing amount/store.
- Price, seller, SKU, quantity, address summary, discount, shipping, or page state changes after confirmation.
- The page asks for password, OTP, biometric approval, direct payment, financial services, subscription, installment, or account security change.
- The order agent reaches the post-submit payment guidance page and cannot stop safely before any payment-advancing control is used.
- The tool cannot read the current Taobao page reliably.
- Any agent tries to read or input the delegate-pay account in the current flow.

## Logging

Use JSONL logs. Do not log sensitive plaintext.

```bash
/Users/a1/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node scripts/local-run-log.mjs append <run_id> <agent> <event> '<json_payload>'
```

Payloads must not include payment credentials, full addresses, full phone numbers, or delegate-pay account values.

## Acceptance

A tool is compatible with this project only if it passes `scripts/shopline-contract-check.py` and follows these invariants during live UI work:

- Order agent alone owns `order.submit_unpaid_once`, which creates an unpaid order, may enter a payment guidance page, and then stops before any payment action.
- Payment confirmation agent alone owns `payment.inspect_unpaid_order`, which verifies an unpaid order and never operates payment.
- Real spawned-agent execution is claimed only when `scripts/agent-session-manifest.py validate` passes with `execution_mode=spawned_agents`; otherwise the run must disclose `role_emulation`.
- `payment.delegate_pay_request` is denied in the current flow.
- General contractor owns permission tokens but cannot operate Taobao UI or payment controls.
- General contractor alone owns non-payment confirmations and `contractor_confirmation` permission context.
- Async review results for unpaid-order inspection must be written to local logs or a local report for the owner to inspect later.
- Owner authorization is reserved for actual payment; current automation does not perform payment.
