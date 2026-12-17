# Parliamentary votes

Run from the repository root. Select acts by State Gazette issue or publication date:

```sh
uv run python -m parliament.act_votes --issue 9/2026 --issue 13/2026
uv run python -m parliament.act_votes --since 2025-01-01 --until 2025-12-31 --missing-only
```

`--missing-only` saves each act as it finishes. Rerun to resume. It skips acts already in
[`votes/acts.json`](../votes/acts.json), including unresolved ones. Omit it to rebuild the selection.

`acts.json` uses the published numbering. For example, Parliament [rejected § 2](../votes/11099-5.json)
and [adopted § 3](../votes/11099-6.json), which the Gazette printed as § 2. The vote file gives
the provision’s number in the bill (`bill`) and at the vote (`plenary`). If any provision cannot
be matched, the act keeps its votes but `provisions` is `null`. See `issues` for the reason.
