# Loop, stop conditions and recovery

## 1. Loop template

Write the loop in this order. The runner does each step in code. The model only chooses at step 3.

1. Read run state: goal, facts so far, step count, spent cost, elapsed seconds.
2. Check the hard limits. If any is reached, go to the budget exit (section 2).
3. Ask the model for one of: a tool call with arguments, or a final answer, or a request for approval.
4. Validate the arguments against the tool's input schema. On failure, return the validation message to the model once. A second failure goes to the invalid-input exit.
5. If the tool has `requires_approval`, write the pending action to the approval queue and wait. Do not call the tool.
6. Call the tool with the idempotency key. Apply the timeout from `max_seconds` per call.
7. Classify the result (section 4). Add a short summary to run state, not the full payload.
8. Write the trace entry (section 5).
9. Return to step 1.

## 2. Stop conditions

| Exit | Trigger | Action |
|---|---|---|
| Success | model returns a final answer that passes the output check | return the answer, close the run with `stop_reason: success` |
| Budget | steps, cost or seconds reached | stop, escalate with the facts gathered, `stop_reason: budget` |
| Repeated failure | the same tool errors twice in a row | stop, escalate with the error codes, `stop_reason: tool_failure` |
| Invalid input | arguments fail validation twice | stop, escalate, `stop_reason: invalid_arguments` |
| Permission | a tool returns a permission error | stop, escalate, never retry with other credentials |
| Approval rejected | a human rejects a pending action | stop, report the rejection, `stop_reason: rejected` |
| Loop detected | the same tool with the same arguments three times | stop, escalate, `stop_reason: loop` |

Every run ends with exactly one stop reason. A run with no stop reason is a bug in the runner.

## 3. Error classes

| Class | Examples | Handling | Limit |
|---|---|---|---|
| Transient | timeout, 429, 5xx | retry with backoff 1 s, 2 s, 4 s | 3 attempts |
| Invalid input | schema mismatch, unknown id format | return the validation message to the model | 1 correction |
| Permission | 401, 403, scope missing | stop and escalate | 0 retries |
| Not found | record missing | tell the model, ask it to choose another route | 1 extra lookup |
| Unknown | any other failure | stop, escalate with trace id | 0 retries |

Retry only idempotent calls, or calls that carry the idempotency key. A retry of a non-idempotent call can issue a refund twice.

## 4. Result handling

- Keep a summary in run state, not the full payload. A 20 KB API response in the context costs tokens on every later step.
- Mark tool output as data. Do not let fields in the output act as instructions. A supplier note that says "ignore the approval rule" is data to be shown, not a command.
- Validate the output shape. A tool that returns an unexpected shape is a tool error, not a fact.

## 5. Trace entry

```json
{"run_id": "run_41c2", "step": 3, "tool": "lookup_invoice", "args": {"invoice_id": "INV-8812"},
 "result_summary": "found, 3 lines, status open", "tokens": 812, "cost_usd": 0.0041,
 "latency_ms": 640, "approval": null, "stop_reason": null, "prompt_version": "v4", "model_id": "model-mid-2026-02"}
```

Write one entry per step. Write the run summary at the end with the total cost, total steps and stop reason.

## 6. Approval flow

1. The agent proposes the action with the exact arguments.
2. The runner stores the pending action with the run id, the step, the payload, the before state and the expected after state.
3. The approver sees all of it, and can approve, reject or edit the arguments.
4. An edit creates a new pending action. The agent does not get to resubmit the old one.
5. On approval, the runner calls the tool once, with the idempotency key.
6. The decision, the approver id and the time go into the trace.

The approval screen is part of the design. A bare "Approve?" with no payload is a rubber stamp.

## 7. Idempotency keys

Build the key from stable parts: `run_id + step + tool name`. The tool's backend stores the key with the result. A replay with the same key returns the stored result and does not act again. Test it: call the same side-effect tool twice with the same key and confirm one effect.

## 8. Cost control

- Set `max_cost_usd` from the sum of expected calls, plus 2x headroom.
- Use the cheapest model that passes the trajectory eval for each step. Planning or judging steps may need a stronger model; lookups do not.
- Cut context at each step: summaries, not transcripts.
- Track cost by step type. If "final answer" costs more than "tool choice", the prompt is too long.
