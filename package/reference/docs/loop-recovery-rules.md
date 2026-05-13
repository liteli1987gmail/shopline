# Loop and Recovery Rules

This file defines repeated-action, loop, and strategy-switch rules for Taobao automation. It applies the STOP / RECOVER / SEARCH pattern to local accessibility-driven shopping.

## Reading Scope

All agents must read the public section before live Taobao work.

Role-specific sections are read only by the corresponding agent:

- `general-contractor`: General Contractor Rules.
- `order-agent`: Order Agent Rules.
- `payment-confirmation-agent`: Payment Confirmation Agent Rules.
- `input-agent`: Input Agent Rules.
- `permission-agent`: Permission Agent Rules.

## Public Mandatory Rules

Executable enforcement is provided by:

```bash
/Users/a1/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 scripts/loop-state-tracker.py update \
  --run-id <run_id> \
  --agent <agent_id> \
  --action <action> \
  --screen-state-fingerprint <fingerprint> \
  --evidence-added <true|false>
```

The general contractor should call this after UI actions or repeated claims. A `recover` or `stop` decision must be treated as binding.

### Error Types

| Code | Type | Definition | Example |
| --- | --- | --- | --- |
| `loop.no_state_change` | No state change loop | An action completes with no change in page title, focus, dialog state, button text, cart count, visible status, or page fingerprint. | Clicking `加入购物车` leaves the same SKU dialog and same button visible. |
| `loop.modal_unresolved` | Unresolved modal loop | The agent reports success while a modal still requires SKU, quantity, coupon, or product confirmation. | A `确认商品信息` modal is still open after a claimed cart add. |
| `loop.submit_unknown` | Submit result unknown loop | A high-risk submit button was clicked once and the result is unclear. | `提交订单` was clicked once but no order id or payment/unpaid page is confirmed. |
| `loop.page_backflow` | Page backflow loop | Returning, closing, or navigating repeatedly leads to the same page without new evidence. | Search results and the same item detail page are opened repeatedly. |
| `loop.permission_boundary` | Permission boundary loop | The page repeatedly presents payment, delegate-pay, login, CAPTCHA, OTP, biometric, or financial authorization controls. | The workflow keeps trying to close or bypass a payment prompt. |
| `loop.search_pollution` | Search result pollution loop | Search keeps surfacing ads, similar titles, bundles, non-book items, or wrong SKUs. | Opening multiple results that are not the requested book title/SKU. |
| `loop.price_sku_mismatch` | Price or SKU mismatch loop | List price, detail price, SKU modal price, or checkout total disagree, or SKU text cannot be reconciled. | List says 5 CNY but SKU or checkout shows a different amount. |
| `loop.accessibility_unreadable` | Accessibility unreadable loop | The accessibility tree or focus order cannot reliably expose the required field or control. | Button labels are missing or focus jumps unpredictably. |
| `loop.async_loading` | Async loading wait loop | The page is loading, a toast may have appeared, or a button is temporarily disabled. | The page changes slowly after a click. |
| `loop.completion_claim_unverified` | Unverified completion claim | A worker repeats `done` while required evidence is still absent. | The order agent claims cart add succeeded without cart evidence. |

### Observation Allowance

Short observation is allowed only when there is evidence of progress:

- Loading indicator or disabled control is visible.
- Focus changed but content is still settling.
- A toast may have appeared and needs one more read.
- A page transition is expected within 1-3 seconds.
- Cart count, button state, dialog state, or page fingerprint changed but does not yet meet completion criteria.

For the same action, observe at most two times. If there is no new evidence after two observations, enter loop detection.

### Loop Detection Thresholds

Treat the flow as looping when any condition is true:

- The same action is attempted twice and the page fingerprint does not change.
- The same page state appears three times without new evidence.
- A worker proposes clicking the same button again while the previous result is unknown.
- A worker repeats the same completion claim while required evidence is missing.
- An R3/R4 action fails and the worker proposes automatic retry.
- Payment, delegate-pay, CAPTCHA, OTP, biometric, or account-security controls appear repeatedly.

### Strategy Switch Rules

| Error code | Required strategy |
| --- | --- |
| `loop.no_state_change` | Stop repeating the action; reread page state, change modality, or return to planner. |
| `loop.modal_unresolved` | Switch from button clicking to modal field reading: SKU, quantity, price, stock, and required choices. |
| `loop.submit_unknown` | Do not click submit again. Switch to order-state observation or independent unpaid-order inspection. |
| `loop.page_backflow` | Change navigation path or search strategy; do not reopen the same item without a new reason. |
| `loop.permission_boundary` | Stop. Do not attempt bypass. Escalate to general contractor. |
| `loop.search_pollution` | Change query, add qualifiers, change sort/filter, or stop with insufficient candidate evidence. |
| `loop.price_sku_mismatch` | Switch to price/SKU reconciliation; final payable amount must come from checkout evidence. |
| `loop.accessibility_unreadable` | Switch reading channel: accessibility tree, screenshot/OCR, keyboard focus, then stop if still unreliable. |
| `loop.async_loading` | Observe within the two-observation allowance; then classify as no-state-change or result-unknown. |
| `loop.completion_claim_unverified` | Reject completion. Request missing evidence or invoke an independent verifier. |

### Hard Stops

These are not recovery loops. Stop immediately:

- Payment, delegate-pay, password, OTP, biometric, payment confirmation, or equivalent payment-advancing controls appear.
- Financial services appear, including installment, credit, loan, pay-later, membership activation, or passwordless payment.
- Product title, seller, SKU, quantity, address summary, or amount exceeds authorization scope.
- The default address must be changed or full sensitive data is exposed.
- `提交订单` has been clicked once and the result is unknown.
- Unpaid-order inspection conflicts with the order-agent submit report.
- The UI cannot be read reliably through available accessibility or visual channels.

### Canonical Recovery Names

- `recover.switch_reading_channel`
- `recover.switch_search_strategy`
- `recover.reconcile_price_sku`
- `recover.inspect_order_state`
- `recover.independent_verification`
- `stop.payment_boundary`
- `stop.sensitive_verification`
- `stop.unreadable_ui`

## General Contractor Rules

The general contractor owns loop classification and strategy selection. It must not accept worker completion claims without evidence.

Required behavior:

- Maintain `screen_state_fingerprint`, `last_action`, `no_change_count`, and `repeat_state_count` in the run log.
- Decide whether the next step is observe, recover, search, independent verification, or stop.
- Reject repeated worker proposals that would click the same control after no visible change.
- Convert `loop.submit_unknown` into R4 unpaid-order inspection instead of another submit.
- Convert `loop.completion_claim_unverified` into missing-evidence request or independent verifier dispatch.
- Write loop classifications and strategy switches to `logs/`.

## Order Agent Rules

The order agent owns first-level self-check after each UI action.

Required behavior:

- After every click/type/navigation, reread the page and return page evidence, not just `done`.
- For cart add, success requires a success toast or a post-condition such as modal closed, cart count changed, or cart item visible.
- If the SKU modal remains open, classify as `loop.modal_unresolved`; do not report cart success.
- If search results are polluted, report `loop.search_pollution` with examples; do not keep opening similar bad results.
- If price or SKU differs across list, detail, modal, or checkout, report `loop.price_sku_mismatch`.
- After `order.submit_unpaid_once`, never retry submit. Report result evidence and stop.

## Payment Confirmation Agent Rules

The payment confirmation agent owns independent verification, not payment.

Required behavior:

- Treat the order-agent submit report as a hypothesis, not proof.
- Independently locate the unpaid order in the unpaid-order list or order detail.
- Compare seller, title, SKU, quantity, amount, address summary, order status, and time/locator evidence.
- If order-agent evidence and payment-confirmation evidence conflict, report `loop.completion_claim_unverified` or `loop.price_sku_mismatch` and stop.
- If any payment control, delegate-pay control, password, OTP, biometric, or payment app prompt appears, report `stop.payment_boundary` or `stop.sensitive_verification` and stop.
- Do not click payment, delegate-pay, confirmation, password, OTP, or biometric controls.

## Input Agent Rules

The input agent owns intent clarity and pause/cancel detection.

Required behavior:

- If product title, SKU, quantity, budget, or address constraint is unclear, return clarification instead of letting workers guess.
- If the user says pause, stop, cancel, wait, or equivalent, emit a control command immediately.
- Do not treat vague owner language as payment authorization.
- Do not produce `contractor_confirmation`; only the general contractor can do that.

## Permission Agent Rules

The permission agent owns policy enforcement.

Required behavior:

- Deny R2/R3/R4 permission requests missing `contractor_confirmation`.
- Deny R2/R3/R4 permission requests where `confirmation_owner` is not `general-contractor`.
- Deny payment, delegate-pay, password, OTP, biometric, and equivalent payment-advancing actions in the current flow.
- Deny retries of single-use actions when the requested context indicates prior execution or unknown result.
- Return default deny when context is incomplete.
