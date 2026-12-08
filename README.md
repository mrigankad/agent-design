<p align="center"><img src="assets/logo.png" width="88" alt="agent-design logo"></p>
<h1 align="center">agent-design</h1>
<p align="center">Designs an LLM agent with tool contracts, stop conditions, step and cost budgets, approvals for risky actions and full traces.</p>
<p align="center"><a href="https://github.com/mrigankad/agent-design/releases"><img src="https://img.shields.io/github/v/release/mrigankad/agent-design?color=111111&label=release" alt="release"></a> <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-111111" alt="MIT"></a> <img src="https://img.shields.io/badge/python-3.8%2B-111111?logo=python&logoColor=white" alt="python"> <img src="https://img.shields.io/badge/Claude%20Code-skill-111111?logo=anthropic&logoColor=white" alt="Claude Code skill"></p>
<p align="center"><img src="assets/hero.png" alt="agent-design"></p>
## What it does
Designs an LLM agent: decides whether an agent is needed or a workflow is enough, then specifies tools with clear contracts, a loop with stop conditions, step and cost budgets, state and memory, error recovery, human approval for risky actions, tracing, and evals on full trajectories. Lints an agent spec JSON so every tool has a name, description, input schema and side-effect flag, and every risky tool needs approval. Use when someone says "agent design", "tool calling", "function calling loop", "multi-step agent", "agentic workflow", "should this be an agent", "agent spec" or "our agent keeps looping or doing the wrong thing".

## How it works
1. **Scope gate.** Confirm the goal, the non-goals, the actions that change the world, who approves them, and the budget per run. If the goal is vague, ask for three example tasks before designing.
2. **Workflow test.** Draw the steps. If the path is fixed except for a few branches, build a workflow with one model call per decision. Record the decision and the reason in the spec.
3. **Write tool contracts.** One object per tool in the spec JSON. Keep 12 tools or fewer. Split the agent if you need more.
4. **Mark side effects and approvals.** Every tool gets `side_effect` true or false. Every true one gets `requires_approval` set explicitly.
5. **Set the loop.** Write the loop as numbered steps: read state, choose a tool or answer, validate arguments, call, record, check stop conditions.
6. **Set budgets and stop conditions.** Steps, USD, seconds. Stop conditions cover success, failure, budget and escalation. Pick the caps from the cost of a realistic run, not from a guess.
7. **Design state, errors and tracing.** Say what is kept within a run and across runs. Classify errors. Name the trace fields.
8. **Write the trajectory eval.** At least 30 tasks, each with the acceptable tool sequence range, the expected stop reason and the expected final outcome.
9. **Check and fix.** Save the spec as `agent.json` and run `python -I scripts/lint_agent.py agent.json`. Fix every FAIL, decide on each WARN, and run again until there are no FAILs and the score is at least 90.
10. **Status.** End with DONE, DONE_WITH_CONCERNS or BLOCKED, and the lint output.

## Install
```sh
git clone https://github.com/mrigankad/agent-design ~/.claude/skills/agent-design
```
Restart Claude Code, then ask for it by name or run `/agent-design`.

## Check the output
Every run ends with a checker pass. You can also run it yourself, no dependencies:
```sh
python scripts/lint_agent.py scripts/examples/agent.bad.json
```

## The rules (16)
| # | Rule |
|---|---|
| 1 | Workflow first, agent second |
| 2 | Each tool is a contract |
| 3 | Few tools, clear names |
| 4 | Return results the model can read |
| 5 | A loop needs four exits |
| 6 | Budgets are enforced in code |
| 7 | State is explicit |
| 8 | Memory is a tool |
| 9 | Classify errors before retrying |
| 10 | Approval shows the exact payload |
| 11 | Side-effect tools are idempotent |
| 12 | Trace every step |
| 13 | Evaluate full trajectories |
| 14 | Test the unhappy paths |
| 15 | Least privilege for each tool |
| 16 | Tool output is data, not instructions |

Full rules with examples are in [SKILL.md](SKILL.md).

## Repo layout
| Path | What |
|---|---|
| `SKILL.md` | the skill Claude loads |
| `references/agent-spec-schema.md` | agent spec schema |
| `references/loop-and-recovery.md` | loop and recovery |
| `references/trajectory-evals.md` | trajectory evals |
| `scripts/lint_agent.py` | output checker |

## Part of a set
One of a family of Claude Code skills that ship with a checker and a designed README. See also [humanize](https://github.com/mrigankad/humanize).

## Contributing
See [CONTRIBUTING.md](CONTRIBUTING.md).

## License
[MIT](LICENSE)
