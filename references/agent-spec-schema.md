# Agent spec schema

The spec is one JSON object. `scripts/lint_agent.py` reads it. Keep it in the repo next to the agent code, and version it with the prompts.

## 1. Top-level fields

| Field | Type | Required | Rule |
|---|---|---|---|
| name | string | yes | kebab-case, names the agent |
| goal | string | yes | one or two sentences; non-empty |
| pattern | `"agent"` or `"workflow"` | yes | the decision from the workflow test |
| reason_not_workflow | string | when pattern is agent | at least 20 characters: why the next step depends on results |
| tools | array | yes | non-empty; 12 or fewer |
| limits | object | yes | see section 3 |
| stop_conditions | array of strings | yes | at least one; include a failure or budget exit |
| state | object | recommended | `within_run` and `across_runs` descriptions |
| errors | object | recommended | `retry` and `fallback` descriptions |
| tracing | object | yes | `enabled` must be true; `fields` lists logged fields |
| evals | object | yes | `trajectory_set`, `size`, optional `scores_final_answer_only` |

## 2. Tool object

| Field | Type | Required | Rule |
|---|---|---|---|
| name | string | yes | snake_case, starts with a verb, unique in the spec |
| description | string | yes | 40 characters or more: what it does, when to use it, when not to |
| input_schema | object | yes | JSON Schema with `"type": "object"` and a `properties` object |
| side_effect | boolean | yes | true if the call changes anything outside the agent run |
| requires_approval | boolean | when side_effect is true | must be stated; true for money, messages to people, deletes, live changes |
| idempotency | string | when side_effect is true | the key recipe, for example `run_id + step` |
| output | string | recommended | one-line description of the result shape |

A side-effect tool with `requires_approval` false raises a FAIL when its name reads as a risky verb (send, pay, refund, delete, publish, issue, cancel and similar). Otherwise it raises a WARN, and the author writes why the blast radius is low.

A tool whose name suggests a write but whose `side_effect` is false raises a WARN. Check the flag.

## 3. Limits

| Field | Type | Rule |
|---|---|---|
| max_steps | integer | 1 to 50; above 25 raises a WARN |
| max_cost_usd | number | above zero; or `max_tokens` above zero instead |
| max_tokens | integer | total tokens across the run, used when no cost cap is set |
| max_seconds | number | above zero; a WARN when missing |

Set the cap at about three times the cost of the expected run, then check that the cap stops a looping run before it costs more than a human would spend on the task.

## 4. Tracing and evals

```json
"tracing": {"enabled": true, "fields": ["step", "tool", "args", "result", "tokens", "cost", "latency_ms", "approval"]},
"evals": {"trajectory_set": "evals/dispute_trajectories.v2.jsonl", "size": 60, "scores_final_answer_only": false}
```

The linter expects these trace fields at minimum: step, tool, args, result, tokens, cost, latency_ms. Add approval when the agent has side-effect tools.

## 5. Minimal valid example

```json
{
  "name": "order-status-helper",
  "goal": "Answer a customer's question about one order using the order record.",
  "pattern": "workflow",
  "tools": [
    {
      "name": "get_order",
      "description": "Fetch one order with status, items and tracking by order id. Use first. Do not use to search for orders.",
      "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]},
      "side_effect": false
    }
  ],
  "limits": {"max_steps": 3, "max_cost_usd": 0.05, "max_seconds": 20},
  "stop_conditions": ["Answer written from the order record", "Order not found: ask the customer for the id", "Any tool error: escalate with the error code"],
  "state": {"within_run": "order record", "across_runs": "none"},
  "errors": {"retry": "one retry on timeout", "fallback": "apology and escalation link"},
  "tracing": {"enabled": true, "fields": ["step", "tool", "args", "result", "tokens", "cost", "latency_ms"]},
  "evals": {"trajectory_set": "evals/order_status.v1.jsonl", "size": 40}
}
```

Lint result for this example: 100 with no WARN, because it is a workflow with one read tool.
