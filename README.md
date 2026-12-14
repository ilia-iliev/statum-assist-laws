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
- `votes/`: the plenary votes that passed each act in `dv/`, for acts published since 2026-01-01.

The data is built automatically and may contain errors. The State Gazette is the authoritative source.

## Votes

`parliament/` links each act in `dv/` to the parliament.bg votes that passed it and writes `votes/`. It
reads `dv/` and parliament.bg; it does not change `laws/` or `bills/`.

- `acts.json`: each act with its bill, second-reading report and votes. `provisions` maps the act's
  paragraphs to the votes that adopted them; `issues` says what could not be matched. An act with
  issues maps no provisions.
- `<sitting>-<n>.json`: one vote: topic, motion, result, the provisions it covers, totals, group counts
  and every MP's vote. `data` says where each number came from.

    uv run python -m parliament.act_votes --since 2026-01-01   # --until defaults to today; votes are published from 2009-09-01
    uv run pytest

A run replaces its period; rerunning it gives the same files. It ends by printing every act's issues.
Files parliament.bg fails to serve are warnings on stderr. Requests go one a second as the scraper's
`StatumAssist/1.0` crawler, within robots.txt, and are cached in `.cache/`. Set `LAWS_REPO_PATH` to run
it against a checkout elsewhere.

## License

CC BY-NC 4.0, author Todor Vasilev. See [LICENSE](LICENSE). The texts of laws and other official
acts are not subject to copyright (чл. 4 ЗАПСП); the license covers this database. For commercial
use, ask the author.
