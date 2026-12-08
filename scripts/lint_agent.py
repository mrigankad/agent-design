#!/usr/bin/env python3
"""Lint an LLM agent spec (JSON) before it is built.

Checks every tool for name, description, input schema and side-effect flag;
checks that risky tools need approval; checks the step and budget limits,
stop conditions, error recovery, tracing and the trajectory eval; and checks
that an agent is justified against a plain workflow.

Usage:
    python lint_agent.py agent.json

The spec format is in references/agent-spec-schema.md.

Exit code is always 0. Prints OK, WARN and FAIL lines, then a score out of
100. Score: OK counts 1, WARN counts 0.5, FAIL counts 0, over all checks.
"""
import argparse
import json
import re
import sys

RISKY_VERBS = re.compile(
    r"\b(send|pay|payment|refund|delete|remove|transfer|publish|deploy|issue|charge|cancel|"
    r"post|book|update|write|create|close|approve|sign)\w*\b",
    re.IGNORECASE,
)
SNAKE = re.compile(r"^[a-z][a-z0-9_]*$")


def score_of(results):
    if not results:
        return 0
    points = sum({"OK": 1.0, "WARN": 0.5, "FAIL": 0.0}[lvl] for lvl, _, _ in results)
    return round(100 * points / len(results))


def lint(spec):
    results = []

    def add(level, label, detail):
        results.append((level, label, detail))

    if not isinstance(spec, dict):
        add("FAIL", "spec", "top level must be a JSON object")
        return results

    # Identity and the agent-or-workflow decision
    for key in ("name", "goal"):
        if isinstance(spec.get(key), str) and spec[key].strip():
            add("OK", key, spec[key].strip()[:70])
        else:
            add("FAIL", key, f"'{key}' is missing or empty")

    pattern = spec.get("pattern")
    if pattern == "agent":
        reason = spec.get("reason_not_workflow")
        if isinstance(reason, str) and len(reason.strip()) >= 20:
            add("OK", "agent justified", "reason_not_workflow given")
        else:
            add("FAIL", "agent justified", "pattern is 'agent' but reason_not_workflow is missing or under 20 characters")
    elif pattern == "workflow":
        add("OK", "pattern", "workflow chosen, no agent loop needed")
    else:
        add("FAIL", "pattern", "set pattern to 'agent' or 'workflow'")

    # Tools
    tools = spec.get("tools")
    if not isinstance(tools, list) or not tools:
        add("FAIL", "tools", "tools must be a non-empty list")
        tools = []
    elif len(tools) > 12:
        add("WARN", "tool count", f"{len(tools)} tools; models pick wrong tools above about 12, split the agent")
    seen = set()
    for i, tool in enumerate(tools):
        if not isinstance(tool, dict):
            add("FAIL", f"tool {i}", "entry must be an object")
            continue
        name = tool.get("name")
        label = f"tool {name or i}"
        if not isinstance(name, str) or not name:
            add("FAIL", label, "name is missing")
            continue
        if name in seen:
            add("FAIL", label, "duplicate tool name")
        seen.add(name)
        if not SNAKE.match(name):
            add("WARN", label, "name should be snake_case with a verb, for example search_orders")

        desc = tool.get("description")
        if not isinstance(desc, str) or not desc.strip():
            add("FAIL", label, "description is missing")
        elif len(desc.strip()) < 40:
            add("WARN", label, "description under 40 characters; say what it does, when to use it and when not to")
        else:
            add("OK", label, "description present")

        schema = tool.get("input_schema")
        if not isinstance(schema, dict) or schema.get("type") != "object":
            add("FAIL", label, "input_schema must be a JSON Schema object with type 'object'")
        elif not isinstance(schema.get("properties"), dict):
            add("WARN", label, "input_schema has no properties; list each argument with its type")
        else:
            add("OK", label, f"input schema with {len(schema['properties'])} argument(s)")

        side = tool.get("side_effect")
        if not isinstance(side, bool):
            add("FAIL", label, "side_effect must be true or false")
            side = None
        else:
            add("OK", label, f"side_effect {str(side).lower()}")

        approval = tool.get("requires_approval")
        if side is True:
            if approval is True:
                add("OK", f"{label} approval", "risky action waits for a human")
            elif approval is False:
                if RISKY_VERBS.search(name):
                    add("FAIL", f"{label} approval", "name reads as a risky action but requires_approval is false")
                else:
                    add("WARN", f"{label} approval", "side effect runs without approval; confirm the blast radius is low")
            else:
                add("FAIL", f"{label} approval", "side effect tool must state requires_approval true or false")
        elif side is False and RISKY_VERBS.search(name):
            add("WARN", label, "name suggests a write, but side_effect is false; check the flag")

    # Limits and budgets
    limits = spec.get("limits") if isinstance(spec.get("limits"), dict) else {}
    steps = limits.get("max_steps")
    if isinstance(steps, int) and not isinstance(steps, bool) and 1 <= steps <= 50:
        if steps > 25:
            add("WARN", "max_steps", f"{steps} steps is high; long loops drift, check the stop conditions")
        else:
            add("OK", "max_steps", str(steps))
    else:
        add("FAIL", "max_steps", "set an integer between 1 and 50")

    cost = limits.get("max_cost_usd")
    tokens = limits.get("max_tokens")
    if isinstance(cost, (int, float)) and not isinstance(cost, bool) and cost > 0:
        add("OK", "cost budget", f"max_cost_usd {cost}")
    elif isinstance(tokens, int) and not isinstance(tokens, bool) and tokens > 0:
        add("OK", "token budget", f"max_tokens {tokens}")
    else:
        add("FAIL", "cost budget", "set limits.max_cost_usd or limits.max_tokens above zero")

    seconds = limits.get("max_seconds")
    if isinstance(seconds, (int, float)) and not isinstance(seconds, bool) and seconds > 0:
        add("OK", "time budget", f"max_seconds {seconds}")
    else:
        add("WARN", "time budget", "set limits.max_seconds so a stuck tool call cannot hold the run")

    # Stop conditions
    stops = spec.get("stop_conditions")
    if isinstance(stops, list) and stops and all(isinstance(s, str) and s.strip() for s in stops):
        add("OK", "stop conditions", f"{len(stops)} listed")
        joined = " ".join(stops).lower()
        if not re.search(r"fail|error|give up|budget|max|escalat|timeout", joined):
            add("WARN", "failure stop", "no stop condition covers failure, budget or escalation")
    else:
        add("FAIL", "stop conditions", "list at least one stop condition as text")

    # State and error recovery
    state = spec.get("state")
    if isinstance(state, dict) and state:
        add("OK", "state", "state and memory described")
    else:
        add("WARN", "state", "describe what is kept between steps and what is kept between runs")

    errors = spec.get("errors")
    if isinstance(errors, dict) and "retry" in errors and "fallback" in errors:
        add("OK", "error recovery", "retry and fallback set")
    else:
        add("WARN", "error recovery", "set errors.retry (limit and backoff) and errors.fallback (what happens after)")

    # Tracing and eval
    tracing = spec.get("tracing")
    if isinstance(tracing, dict) and tracing.get("enabled") is True:
        fields = tracing.get("fields") or []
        needed = {"step", "tool", "args", "result", "tokens", "cost", "latency_ms"}
        missing = sorted(needed - set(fields)) if isinstance(fields, list) else sorted(needed)
        if missing:
            add("WARN", "tracing", "trace fields missing: " + ", ".join(missing))
        else:
            add("OK", "tracing", "every step traced with tool, args, result, tokens, cost, latency")
    else:
        add("FAIL", "tracing", "tracing.enabled must be true; an agent without step traces cannot be debugged")

    evals = spec.get("evals")
    if isinstance(evals, dict) and evals.get("trajectory_set"):
        size = evals.get("size")
        if isinstance(size, int) and size >= 30:
            add("OK", "trajectory eval", f"{size} full trajectories in {evals['trajectory_set']}")
        else:
            add("WARN", "trajectory eval", "trajectory_set named, but size is missing or under 30")
        if evals.get("scores_final_answer_only") is True:
            add("WARN", "trajectory scoring", "scores only the final answer; also score tool choice and step count")
    else:
        add("FAIL", "trajectory eval", "evals.trajectory_set missing; eval full runs, not only the final answer")

    return results


def main():
    parser = argparse.ArgumentParser(description="Lint an LLM agent spec JSON file.")
    parser.add_argument("path", help="path to the agent spec (JSON)")
    args = parser.parse_args()

    try:
        with open(args.path, encoding="utf-8") as fh:
            spec = json.load(fh)
    except OSError as exc:
        print(f"FAIL file: cannot read {args.path} ({exc})")
        print("Score: 0/100")
        return 0
    except json.JSONDecodeError as exc:
        print(f"FAIL file: not valid JSON, line {exc.lineno}: {exc.msg}")
        print("Score: 0/100")
        return 0

    results = lint(spec)
    for level, label, detail in results:
        print(f"{level:<5} {label}: {detail}")
    fails = sum(1 for lvl, _, _ in results if lvl == "FAIL")
    warns = sum(1 for lvl, _, _ in results if lvl == "WARN")
    print(f"Summary: {fails} FAIL, {warns} WARN, {len(results) - fails - warns} OK")
    print(f"Score: {score_of(results)}/100")
    print("Status: " + ("ready for build" if fails == 0 else "not ready, fix FAIL lines first"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
