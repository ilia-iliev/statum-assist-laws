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
- `votes/acts.json`: parliamentary votes by act and, where available, by article or paragraph.
- `votes/<assembly>/<year>/<id>.json`: one vote: its result, by group and by member. `acts.json` refers to it as
  `<assembly>/<year>/<id>`.

The data is built automatically and may contain errors. The State Gazette is the authoritative source.

## License

CC BY-NC 4.0, author Todor Vasilev. See [LICENSE](LICENSE). The texts of laws and other official
acts are not subject to copyright (чл. 4 ЗАПСП); the license covers this database. For commercial
use, ask the author.
