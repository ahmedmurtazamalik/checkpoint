# Contributing to Checkpoint

Found a missing game, a broken link or a recommendation that feels off?
[Open an issue](https://github.com/ahmedmurtazamalik/checkpoint/issues/new).
A short example is enough to get started.

## Report an issue

- **A game has the wrong details.** Include the game link, edition, platform
  and release year if you know it. A source for the correction helps us
  distinguish the original release from a port or remaster.
- **A match looks odd.** Share the game you started with, the result you got
  and what you expected them to have in common. Include your preset or slider
  settings, popularity level and filters. A game link only saves the selection.
- **Something broke on the map.** Tell us what you clicked, what happened and
  which browser, device and view you used. A screenshot can help.

## Make a change

[Build and run the map](README.md#run-and-rebuild) first. Frontend source lives
directly in [`dist/`](dist/). The build replaces `dist/client/`, so edits there
will disappear the next time you build.

| If you're changing… | Start here |
| --- | --- |
| A control, theme or map label | [Map rendering](scripts/LAYOUT.md#rendering) and [theme fonts](dist/fonts/README.md) |
| Which games appear in Similar Games | [Recommendation ranking](scripts/LAYOUT.md#recommendation-ranking) |
| A game, platform or source | [Catalog guide](scripts/CATALOG.md) |
| The summary on a game card | [Description guide](scripts/DESCRIPTIONS.md) |

Run the [checks for your change](README.md#validation). For a visible change,
try it in the browser too. Include a screenshot or a short before-and-after
example so someone else can check the result.

## Submit a pull request

Contributors need code owner review. The repository owner can push ordinary
changes directly to `main` without opening or approving a pull request.
[Weekly catalog releases](docs/CATALOG_UPDATES.md#configuration-and-publication)
have a separate review step that ties the published files to the tested preview.

1. Start a branch from the latest `main`. If you don't have write access,
   [use a fork](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request-from-a-fork).
2. Commit your changes, push your branch and
   [open a pull request](https://github.com/ahmedmurtazamalik/checkpoint/compare)
   against `main` in `ahmedmurtazamalik/checkpoint`.
3. Describe what changed and how you tested it. Push revisions to the same
   branch. New commits need a fresh review from the code owner.

## Licensing

By submitting original code or documentation, you agree to license it under
the [MIT License subject to the Commons Clause v1.0](LICENSE). You keep your
copyright. For third-party material, include the source and the terms that
permit redistribution. See the [content notices](THIRD_PARTY_NOTICES.md).
