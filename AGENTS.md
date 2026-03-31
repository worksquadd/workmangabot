# AGENTS

## About the Project

This project is focused on scraping Russian-language manga.

The goal of the project is to make it easier to read manga from popular sources for personal use.

## Development Requirements

- The project must include tests.
- Any new feature must be accompanied by tests.
- New functionality must be covered by `e2e` tests.
- `e2e` tests must run without mocks.
- Verification must confirm that everything truly loads and works correctly in a real scenario.
- Every added feature must also be verified in a production-like real environment using real data and working internet access when the feature depends on external resources.
- If verification requires downloading data, opening network connections, or calling external services, do not replace that behavior with mocks, stubs, fixtures, or simplified local substitutes. The feature must be tested end-to-end against the real integration path.
- Only after the full feature is confirmed to work correctly with no known bugs should the current branch be merged into `master`.
- For every large feature that affects a non-trivial part of the project, not a one-file change or a small bug fix, start by calling the `planner` agent to produce an execution plan.
- After the `planner` agent returns a plan for such a feature, call every subagent listed in that plan and follow the planned execution order.
- If there is no suitable agent in `.codex/agents` for a task or plan stage identified by the `planner` agent, add a new agent there before continuing. The new agent must be reasonably general-purpose and reusable for similar future work, not narrowly tailored to only the current task.
- At the end of every such feature, call the `test_harness` agent to validate the implementation unless that agent is already included in the planner output.
