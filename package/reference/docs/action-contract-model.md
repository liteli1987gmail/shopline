# Action Contract Model

This project treats every R2/R3/R4 non-payment action as a small contract. The contract model prevents permission drift, worker self-approval, and unverifiable completion claims.

## Contract Analogy

| Business contract step | Shopping automation equivalent | Owner |
| --- | --- | --- |
| 1. Secretary drafts the contract | Worker agent writes an `ActionContractDraft` with action, evidence, amount, SKU, quantity, seller, scope, and stop condition. | Worker agent |
| 2. Sales asks finance/legal to review terms | General contractor sends the draft to the permission agent with `check-action`. | General contractor |
| 3. Sales signs with the customer | For non-payment actions, the general contractor signs by writing `contractor_confirmation` and `confirmation_owner=general-contractor`. Actual payment still requires owner authorization and is disabled in the current flow. | General contractor / owner for payment only |
| 4. Contract is kept by both sides | The company copy goes to `logs/`; the owner-readable copy goes to `reports/`. | General contractor |
| 5. Finance confirms settlement | In the current unpaid-order flow, settlement means independent verification that a matching unpaid order exists. If payment is ever enabled later, settlement must be a separate owner-authorized payment-status check. | Payment confirmation agent + general contractor |

## Contract Objects

### ActionContractDraft

Created by a worker agent. It is a proposal, not permission.

Required fields:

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

Worker agents must not include `contractor_confirmation`.

### ContractReview

Created by the permission agent after `general-contractor` calls `check-action`.

Required fields:

- `requester_agent = general-contractor`
- `subject_agent`
- `action`
- `resource_type`
- `decision`
- `matched_rule_id`
- `reason`
- `permission_token` when allowed

If `requester_agent` is a worker agent, the review must be `deny`.

### ContractSignature

Created only by the general contractor for non-payment R2/R3/R4 actions.

Required fields:

- `contractor_confirmation`
- `confirmation_owner = general-contractor`
- `confirmed_scope`
- `confirmed_evidence_refs`
- `expires_on_change`

If `confirmation_owner` is a worker agent, the action must be denied.

### ContractCopies

Company copy:

- `logs/permission-audit.jsonl`
- `logs/run_<id>.jsonl`

Owner-readable copy:

- `reports/run_<id>_unpaid-order-review.md`

Copies must not contain plaintext payment credentials, delegate-pay accounts, full addresses, full phone numbers, passwords, OTPs, or biometric prompts.

### ContractSettlementCheck

For the current flow, settlement means:

1. The order agent reports it clicked `提交订单` once and stopped on the unpaid-order page or payment guidance page.
2. The general contractor accepts the report as structurally complete.
3. The payment confirmation agent independently verifies a matching unpaid order.
4. The general contractor cross-checks both reports.
5. The final report conclusion is `matched_unpaid_order`.

This is not payment success. Current automation must not pay.

Executable verification is provided by:

```bash
/Users/a1/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 scripts/completion-verifier.py verify-unpaid-order \
  --order-agent-json '<order_agent_report_json>' \
  --payment-agent-json '<payment_confirmation_agent_report_json>'
```

The verifier must return `matched_unpaid_order` before the general contractor writes a successful owner-readable report.

## Mandatory Denials

The permission agent must deny:

- Any R2/R3/R4 request where `requester_agent` is not `general-contractor`.
- Any R2/R3/R4 request missing `contractor_confirmation`.
- Any R2/R3/R4 request where `confirmation_owner` is not `general-contractor`.
- Any request for payment, delegate-pay, password, OTP, biometric, or equivalent payment-advancing action.
- Any request that repeats a single-use action after execution or unknown result.

## Example: Submit Unpaid Order Contract

Draft:

```json
{
  "drafting_agent": "order-agent",
  "requested_action": "order.submit_unpaid_once",
  "subject_agent": "order-agent",
  "item_title": "林海雪原",
  "selected_sku": "林海雪原",
  "quantity": 1,
  "seller": "example seller",
  "total_cny": 18.8,
  "stop_condition": "stop on unpaid-order page or payment guidance page after submit; do not click payment controls"
}
```

Signature context:

```json
{
  "total_cny": 18.8,
  "address": "default",
  "order_summary": "checked title, SKU, seller, quantity, amount, address summary",
  "unpaid_order_required": true,
  "contractor_confirmation": "general contractor approved unpaid order creation within non-payment delegated scope",
  "confirmation_owner": "general-contractor"
}
```

The permission token is issued only to the general contractor, and the worker receives only a scoped action command.
