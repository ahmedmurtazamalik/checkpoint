# Deploying Checkpoint

[Checkpoint](https://findmynextgame.app/) runs on Cloudflare Workers Static Assets.
The preview and production Workers both serve `dist/client/`. The
[catalog workflow](CATALOG_UPDATES.md) deploys verified releases after owner
review and merge. For other changes, use the manual process below.

## Prepare a release

Run the following commands from the repository root with the [test environment](../README.md#validation)
set up and Wrangler authenticated to the configured Cloudflare account.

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

```sh
npx --yes wrangler@4.173.1 deploy --config wrangler.preview.json
```

Open the `checkpoint-preview` URL printed by Wrangler. The [preview configuration](../wrangler.preview.json)
uses a separate `workers.dev` address. Check these interactions there and repeat
them on the public site after deployment.

1. Search for **Hollow Knight** and open its details. Reload the page to check that the link restores the selection.
2. Change a preset in **Refine map** and confirm that **Similar Games** updates.
3. Pan and zoom, select a neighbor, then switch between the 2D map and 3D globe in Atlas.
4. Try another theme and click the **Checkpoint** wordmark to return home.

## Publish and verify

From the same checkout, deploy the tested files and confirm the active version.

```sh
npx --yes wrangler@4.173.1 deploy --config wrangler.production.json \
  --message "Checkpoint release $(git rev-parse HEAD)"
npx --yes wrangler@4.173.1 deployments list --config wrangler.production.json
```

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
