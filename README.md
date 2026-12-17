# Statum Assist Laws

Bulgarian laws and the bills that propose to change them, as Markdown and JSON. The law texts are
built from the State Gazette (Държавен вестник) by applying each amending act as printed.

This copy holds 206 laws and 134 bills. More laws are added as their history is built.

## Structure

- `laws/index.json`: the list of laws.
- `laws/<CODE>/index.json`: metadata and version history.
- `laws/<CODE>/versions/YYYY-MM-DD.md`: the text of the law at that date.
- `laws/<CODE>/diffs/PREV_to_CURR.diff`: unified diffs between versions.
- `laws/<CODE>/rewrites.json`: versions that were replaced after publication, and why.
- `bills/<CODE>/bill-<date>-<number>*`: bill text, parsed amendments, timeline and proposed law text.
- `dv/`: the archive of State Gazette issues the laws are built from.
- `votes/`: plenary votes on acts published since 2026-01-01.

The data is built automatically and may contain errors. The State Gazette is the authoritative source.

## Votes

Find the act in [votes/acts.json](votes/acts.json) by title or `gazette.material_id`. Each entry
lists the bill, committee reports and votes found on parliament.bg. Under `provisions`, each article
or paragraph has the votes that adopted it (`votes`) and other votes on it (`related`).

For example, when amending Закон за адвокатурата, Parliament [rejected § 2](votes/11099-5.json)
and [adopted § 3](votes/11099-6.json). The Gazette printed § 3 as § 2. Use `acts.json` for the
published number. In the vote file, `scope.provisions` gives the number in the original bill
(`bill`, or `null` for a new provision) and the number used in the chamber (`plenary`).

Each vote file includes the result, totals and, where available, the motion, group counts and
individual ballots. `data` records how complete the counts are. `sources` links to the transcript
and voting records.

If a match fails, `issues` explains why. The entry keeps any votes found but sets `provisions` to `null`:
one missed paragraph can shift every number that follows.

### Rebuild the votes

```sh
uv run python -m parliament.act_votes --since 2026-01-01
uv run pytest
```

Dates refer to publication in the Gazette, not the sitting. Both ends are inclusive. The defaults
are 2009-09-01 and today. To rebuild specific issues instead, use `--issue`:

```sh
uv run python -m parliament.act_votes --issue 9/2026 --issue 13/2026
```

### Backfill votes

For issues already in `dv/`, there's no need to fetch the Gazette again:

```sh
uv run python -m parliament.act_votes --since 2025-01-01 --until 2025-12-31 --missing-only
```

`--missing-only` saves each act as it finishes. Rerun the same command after an interruption.
It skips every material ID already in `votes/acts.json`, including unresolved acts. Omit the
flag to replace all entries for the selected dates or issues, for example after fixing a text.

### Matching

`parliament/act_votes.py` reads `dv/` and writes `votes/`. It matches bills by title and Gazette
issue, falling back to adoption dates when the issue is missing. It follows merged bills through
both readings and checks the roll calls against the transcript. The chair's announced result takes
precedence over a simple majority. To track renumbered provisions, the script compares the wording
in the committee report and the Gazette before relying on numbers alone.

The crawler checks robots.txt, waits a second between requests and caches responses in
`.cache/parliament/`. Recent records may change on the next run. Set `LAWS_REPO_PATH` to use
another checkout.

## License

CC BY-NC 4.0, author Todor Vasilev. See [LICENSE](LICENSE). The texts of laws and other official
acts are not subject to copyright (чл. 4 ЗАПСП); the license covers this database. For commercial
use, ask the author.
