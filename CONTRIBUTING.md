# Contributing to Checkpoint

## Report an issue

To [report a problem or suggest an improvement](https://github.com/ahmedmurtazamalik/checkpoint/issues/new),
describe what you expected and what happened. For a game correction, include
the title, platform, release year if known and a source for the correction.

## Submit a pull request

Open every pull request against **`main` in `ahmedmurtazamalik/checkpoint`**.
Only [@ahmedmurtazamalik](https://github.com/ahmedmurtazamalik) can give the
required code owner approval. New changes require a fresh approval.

1. Start a new branch from the latest `main`. If you have write access, create
   the branch in this repository. Without write access, you can still
   [submit a pull request from a fork](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request-from-a-fork).
2. Follow the [build instructions](README.md#run-and-rebuild). Edit frontend
   files directly under `dist/`. The build regenerates `dist/client/` and
   `dist/server/`.
3. Run the [relevant checks](README.md#validation), then commit and push your
   changes to your branch. Do not push directly to `main`.
4. [Open a pull request](https://github.com/ahmedmurtazamalik/checkpoint/compare)
   and describe what changed and how you tested it. Push any revisions to the
   same branch so they appear in the same pull request.

## Licensing

By submitting original code or documentation, you agree to license it under
the [MIT License subject to the Commons Clause v1.0](LICENSE). You keep your
copyright. For data, images or other third-party material, include the source
and the terms that permit redistribution. See the [content notices](THIRD_PARTY_NOTICES.md).
