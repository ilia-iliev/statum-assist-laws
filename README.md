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

The data is built automatically and may contain errors. The State Gazette is the authoritative source.

## Votes

`parliament.act_votes` writes `votes/`, which is not kept in the repo. `votes/acts.json` lists the acts
Parliament published in the State Gazette, each with its parliament.bg bill, the committee's
second-reading report and the plenary votes on it. `provisions` maps each paragraph of the act to the
votes that adopted it; `issues` lists what could not be mapped, or the bill and votes it could not
find. An act with any issue maps no provisions; it is tried again with the sittings a week either side of
its bill's plenary stages, since the bill's record may list only the day a debate began. A run ends
by printing every act's issues; files and records parliament.bg fails to serve are warnings on stderr.

Each `votes/<sitting>-<n>.json` is one plenary vote: the roll-call topic, the chair's motion, the
announced result, the provisions it covers, totals, group counts and every MP's vote. `data` says
where the numbers come from: `totals` from the per-group sheet, the per-MP list or the transcript;
`groups` published or derived from the per-MP list; `members` complete, partial (with
`members_short`) or in conflict with the published totals.

## Code

`parliament/` reads votes from parliament.bg. `reader.votes(sitting_id)` returns every vote of a
sitting, whatever form its files take: spreadsheets or PDF lists, attached to the sitting, to a
neighbouring one or named for another day, cut short or missing, each checked against the
transcript. Downloads are cached in `.cache/`.

    uv run python -m parliament.act_votes --since 2026-01-01   # votes/; --until defaults to today; a run replaces its period, a rerun changes nothing
    uv run python -m parliament.law_votes                      # preview/law-votes.html: law changes with their votes
    uv run pytest                                              # the law_votes tests read votes/ of a run --since 2026-01-01

## License

CC BY-NC 4.0, author Todor Vasilev. See [LICENSE](LICENSE). The texts of laws and other official
acts are not subject to copyright (чл. 4 ЗАПСП); the license covers this database. For commercial
use, ask the author.
