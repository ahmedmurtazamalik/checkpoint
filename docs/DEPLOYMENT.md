# Deploying Checkpoint

[Checkpoint](https://findmynextgame.app/) runs on Cloudflare Workers Static Assets.
[Deploy Checkpoint](https://github.com/ahmedmurtazamalik/checkpoint/actions/workflows/deploy.yml)
runs on **every push to main**, including merged pull requests. Pull requests
run the checks without deploying. The daily report branch updates independently.

1. For a regular push, Actions builds and tests the site, then downloads the
   checked `dist/client/` artifact on a clean runner. It verifies the Cloudflare
   preview before publishing the same files to production.
2. When a push changes `scripts/catalog-releases.json`, Actions requires the
   [approved weekly release](CATALOG_UPDATES.md#configuration-and-publication).
   It deploys the previously tested preview after verifying the PR head, merged
   tree and artifact checksum. Missing approval or a missing artifact stops the run.
3. The workflow serializes deployments and checks the latest main commit before
   publishing. It verifies the deployed build marker, runtime manifest and Updates
   feed against the local files. The [build marker](https://findmynextgame.app/deployment.json)
   identifies the commit used for preview. For weekly builds this is the approved
   release branch head, which can differ from the merge commit.

The repository secret `CLOUDFLARE_API_TOKEN` grants access to both Workers.
The account ID is in the Wrangler configurations. If a transient error stops
deployment, open the **push** run for the latest main commit and choose **Re-run
all jobs**. For a rollback, revert the change through a reviewed PR. A change to
the catalog ledger requires a new verified release.

## Reproduce the checks locally

Run the following commands from the repository root with the
[test environment](../README.md#validation) set up.

```sh
npm run build:production
npm run check
PATH="$PWD/.venv/bin:$PATH" npm test
```

The production build checks that every game has a valid discovery description.
The runtime manifest ties each build to its catalog, map and recommendation data.
Keep the generated directory intact through preview and production so both serve
the same files.

## Check the preview

Open the `checkpoint-preview` URL in the Actions log. The [preview configuration](../wrangler.preview.json)
uses a separate `workers.dev` address. Check these interactions there and repeat
them on the public site after deployment.

1. Search for **Hollow Knight** and open its details. Reload the page to check that the link restores the selection.
2. Change a preset in **Refine map** and confirm that **Similar Games** updates.
3. Pan and zoom, select a neighbor, then switch between the 2D map and 3D globe in Atlas.
4. Try another theme and click the **Checkpoint** wordmark to return home.

## Verify production

The [production configuration](../wrangler.production.json) binds the `checkpoint`
Worker to [findmynextgame.app](https://findmynextgame.app/) and disables preview
and `workers.dev` URLs. Compare the live [runtime manifest](https://findmynextgame.app/runtime-manifest.json)
with `dist/client/runtime-manifest.json` and repeat the preview checks. The manifest
identifies the catalog build, so check frontend changes in the browser too.

## Other targets

- **Reference API** — Run `node scripts/dev-server.mjs --reference-api` to compare
  the browser runtime with the [reference implementation](../server/README.md).
  Its generated Worker configuration lives in `dist/server/wrangler.json`.
- **Existing Sites project** — Run `node scripts/prepare-deployment.mjs` after the
  build. Pass the returned `projectRoot` to the Sites `package-site.mjs` helper.
  The staging directory includes the static client and [hosting metadata](../.openai/hosting.json).
  Packaging all of `dist/` would include the source catalog and graph inputs,
  exceeding the 256 MiB expanded archive limit.
