# Deploying Checkpoint

[Checkpoint](https://findmynextgame.app/) serves static files from a Cloudflare
Worker. The [deployment workflow](../.github/workflows/deploy.yml) restores
the current catalog and chooses checks from the changed files.

| Change | Checks |
| --- | --- |
| Listed maintenance files, docs and tests only | No deployment workflow on PR or merge. Run relevant checks locally. |
| Styles or app shell | Startup and applicable Updates checks. Lightweight PRs skip packaging. |
| Search, map or ranking | Relevant runtime, map or ranking tests. |
| Shared infrastructure or unknown inputs | Full suite and evaluation. The scheduled monthly run also exercises these without deploying. |
| [Weekly catalog](CATALOG_UPDATES.md#configuration-and-publication) | Dedicated automated preview and publication. No PR or merge. |

Production runs on `main` for site pushes and explicit recovery requests.
Catalog snapshots are data inputs. Direct changes to their tracked baseline
files stop deployment to avoid silently overwriting the live catalog.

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
The weekly workflow verifies its preview automatically. The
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
- For a weekly release, expect the main commit used to build the snapshot. The runtime
  manifest version distinguishes different catalogs built from the same code.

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
- **Catalog recovery.** Use the [pinned snapshots](CATALOG_UPDATES.md#if-a-run-stalls)
  for a failed catalog deployment or rollback. Revert code changes separately.

## Other targets

- To compare browser results with the [reference API](../server/README.md),
  run `node scripts/dev-server.mjs --reference-api`. The build writes the
  reference Worker's configuration to `dist/server/wrangler.json`.
- To package the existing Sites project, run `node scripts/prepare-deployment.mjs`
  after building. Give its `projectRoot` to the Sites `package-site.mjs` helper.
  This stages the browser files and [hosting metadata](../.openai/hosting.json).
  The full `dist/` directory includes the source catalog and graph inputs,
  which would exceed the 256 MiB expanded archive limit.
