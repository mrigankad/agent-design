# Contributing

## Adding a lint rule
1. Add the check in `lint()` in `scripts/lint_agent.py`, returning OK, WARN or FAIL with a label and a short detail.
2. Document the field and the rule in the table in `references/agent-spec-schema.md`.
3. Add a case to `scripts/examples/agent.bad.json` that triggers the rule, and confirm the sample still scores 98 or more.

## Adding a risky verb
Add it to `RISKY_VERBS` in `scripts/lint_agent.py`. Keep the list to verbs that change money, messages, data or live systems.

## Testing
```sh
python -I scripts/lint_agent.py scripts/examples/agent.sample.json
python -I scripts/lint_agent.py scripts/examples/agent.bad.json
```

The sample must lint with no FAIL. The bad sample must keep at least five FAIL lines.

## Style
Plain words, no em or en dashes. Examples are invented business cases, never client material.
