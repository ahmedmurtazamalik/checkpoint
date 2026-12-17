# Development history

If you're tracing a change with `git blame`, a few early dates need context.

- **November 17–19, 2026.** The first ten commits preserve the original
  development history.
- **November 20 and 23.** Work from these days was still uncommitted when
  it was imported on November 23. The import grouped related changes into
  separate commits.
- **During the import.** The Checkpoint rename, repository housekeeping
  and a validation fixture fix use their actual commit times.

Try `git show -s c9e8738` to see an imported commit. Look for the
`Source-Modified` lines. They record file timestamps captured before the
import and checked against dated research notes where possible. The latest
edit in each group supplied both Git timestamps in Karachi time (UTC+05:00).
Only the final version of each file was available, so earlier edits to the
same file may be missing from the history.
