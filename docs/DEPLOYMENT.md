# Deploying Checkpoint

[Checkpoint](https://findmynextgame.app/) serves static files from a Cloudflare
Worker. For a normal site change, the repository owner can push directly to
`main`. [Deploy Checkpoint](https://github.com/ahmedmurtazamalik/checkpoint/actions/workflows/deploy.yml)
builds, tests, previews and publishes the site automatically. You can follow
the run for your commit in GitHub Actions.

| What changed? | What to expect |
| --- | --- |
| Site code or assets on `main` | Actions tests the build and sends the same files to preview and production. |
| Ordinary pull request targeting `main` | Actions builds and tests the proposed site without publishing it. |
| Weekly catalog pull request | Actions verifies the tested preview against the proposed merge. Owner review and production verification still apply. |
| Only workflows, tests, documentation or catalog automation files listed in `paths-ignore` | Both the PR and the merge skip Deploy Checkpoint automatically. |
| The daily [Updates report](CATALOG_UPDATES.md#daily-scan-and-history) | The public site reads the report from `checkpoint-updates` without rebuilding. |
| The release ledger at `scripts/catalog-releases.json` | Follow the [weekly release process](CATALOG_UPDATES.md#configuration-and-publication). Deployment needs the tested files from a merged release PR. |

The [deployment workflow](../.github/workflows/deploy.yml) shares one exclusion
list between PRs and pushes. A change that also touches a site file, catalog
data or the release ledger still follows the usual checks. Run relevant tests
locally for maintenance-only changes.

## Reproduce the checks locally

Set up the [test environment](../README.md#validation) and run these from
the repository root.

```sh
npm run build:production
npm run check
PATH="$PWD/.venv/bin:$PATH" npm test
```

The production build checks that every game has a valid summary. It packages
the browser app in `dist/client/`. Run `npm start` to try it at
[127.0.0.1:4173](http://127.0.0.1:4173/).

## Check the preview

For a site push, look for the `checkpoint-preview` URL in the deployment log.
For a weekly release, use the preview link in the PR before merging. The
[preview Worker](../wrangler.preview.json) uses a separate `workers.dev` address.

1. Search for **Hollow Knight**. Open the game and reload the page. The same
   game should open again.
2. In **Refine map**, switch from **Gameplay** to **Mood**. Check that
   **Similar Games** changes.
3. Pan, zoom and open a game from **Map neighbors**. In **Atlas**, switch to
   the 3D globe and back. Try a second theme, then click the **Checkpoint**
   wordmark to return home.
4. If the release adds games, open **Updates** and try a title under
   **Added to the map**. Check its summary, sources and position.

## Verify production

The [production Worker](../wrangler.production.json) serves
[findmynextgame.app](https://findmynextgame.app/) on its custom domain.
Repeat the preview checks there. To see which build is live, open
[deployment.json](https://findmynextgame.app/deployment.json) and look at
`revision`.

- For a regular push, expect the commit on `main` that triggered the deployment.
  A later documentation commit with `[skip ci]` leaves that revision in place.
- For a weekly release, expect the commit you previewed on the release branch.
  The merge commit can have a different ID.

A frontend change can leave the [runtime manifest](https://findmynextgame.app/runtime-manifest.json)
unchanged. The manifest identifies the catalog, map and recommendation data.
The build marker identifies the site revision. [The deployment script](../scripts/catalog_ci.py)
compares both files and the bundled [updates.json](https://findmynextgame.app/updates.json)
byte for byte against the build after each upload.

## If a deployment stops

- **A newer commit reached `main`.** Check the latest push run. The workflow
  queues deployments and checks `main` again before publishing, so an older
  build can stop even after passing preview.
- **Cloudflare timed out or returned an error.** Check which URL failed in
  the log. For a temporary failure, open the latest `main` push run and choose
  **Re-run all jobs**. For an authorization error, check the Actions secret
  `CLOUDFLARE_API_TOKEN` and its access to both Workers and the custom domain.
- **The ledger changed.** The workflow compares the whole push. It checks the
  release PR, owner review or owner merge, preview commit, merged files and
  downloaded build checksum. If those no longer match, prepare a
  [fresh release](CATALOG_UPDATES.md#if-a-run-stalls).
- **A change needs to be rolled back.** Revert the site change on `main` and
  verify the new deployment. A ledger correction needs a new verified release.

## Other targets

- To compare browser results with the [reference API](../server/README.md),
  run `node scripts/dev-server.mjs --reference-api`. The build writes the
  reference Worker's configuration to `dist/server/wrangler.json`.
- To package the existing Sites project, run `node scripts/prepare-deployment.mjs`
  after building. Give its `projectRoot` to the Sites `package-site.mjs` helper.
  This stages the browser files and [hosting metadata](../.openai/hosting.json).
  The full `dist/` directory includes the source catalog and graph inputs,
  which would exceed the 256 MiB expanded archive limit.
