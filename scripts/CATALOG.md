# Game catalog

Every dot on the map has a stable ID. Use that ID to follow a game from its
original listing through corrections, scoring and the summary you see on its
card. Two releases can share a name and still be different games.

| What do you want to do? | Start here |
| --- | --- |
| Look up one game without rebuilding anything | [Inspect a game](#inspect-a-game) |
| Correct a tag, port, credit or edition | [Maintained metadata](#maintained-metadata) · [Steam corrections and franchises](#steam-corrections-and-franchises) |
| Explain a missing review score | [Audience and reception fields](#audience-and-reception-fields) |
| Add a recent release or change the text on a card | [Weekly handoff](../docs/CATALOG_UPDATES.md#weekly-handoff) · [Discovery descriptions](DESCRIPTIONS.md) |
| Research an older console game | [Console and handheld expansion](CONSOLE_EXPANSION.md) |
| Recreate the original import | [Build and expand](#build-and-expand) |

## Inspect a game

Run this from the repository root with Node.js. It reads the compressed
catalog already in the checkout. Try replacing the ID with `steam-367520`
for *Hollow Knight*.

```sh
node --input-type=module <<'JS'
import {readCatalog} from './scripts/catalog-source.mjs'
const game = readCatalog().find(g => g.id === 'wikidata-Q3561681')
console.log(game.name, game.id)
console.log('Imported platforms', game.metadataEnrichment?.originalPlatforms)
console.log('Listed platforms', game.platforms)
console.log('Added tags', game.gameplayEnrichment?.addedTags)
console.log('Steam reviews', game.reviewCount, game.rating)
JS
```

For *Vixen 357*, the original list includes Sega Genesis, Nintendo Switch
and PlayStation 5. The reviewed list also includes Windows. Its
[Windows release](https://store.steampowered.com/app/4365560/) changes which
platform filters find it and takes it out of the console-only count. The
record keeps its Wikidata ID and its Steam review fields stay `null`.

The optional fields above appear when a review added evidence. To see the
sources, inspect `game.metadataEnrichment` and `game.gameplayEnrichment`.
To follow the next step into recommendations, run
`node scripts/build-gameplay-profiles.mjs --game wikidata-Q3561681`.

## What is in the snapshot?

[Catalog metadata](../dist/data/catalog-meta.json) records the counts, source
revisions and selection rules. The snapshot before [ongoing additions](../docs/CATALOG_UPDATES.md)
contains **35,977 games**, including **30,209 Steam** and **5,768 other records**.

| Stage | What changed |
| --- | --- |
| November 17 baseline | 31,049 games. Cross-platform sources enriched 738 Steam entries, 628 with at least one platform outside Steam’s three desktop operating systems. |
| November 19 | Two batches added 2,500 console and handheld records. Publisher evidence corrected PC releases for two games in the first batch. |
| November 20 | A further 2,428 additions brought the total from 33,549 to 35,977. Earlier IDs and original descriptions stayed intact. |
| Later reviews | 5,257 games qualify as console-only on the available evidence. Of those, 5,249 have complete metadata. The remaining eight have [documented gaps](#profile-review-status). |

A platform means a source documents a release. Check current availability
for your region and storefront separately.

## Maintained metadata

[The importer](build_catalog.py) starts with Steam, merges other sources by
exact identifiers, then applies corrections and reviewed facts. Change the
supporting record when fixing a mistake. Editing the exported JSON alone
would lose the fix on the next rebuild.

| Evidence file under `scripts/` | What it contributes |
| --- | --- |
| `gameplay-enrichment.json` | Mechanics, styles and play modes from original descriptions or the right Wikipedia article’s introduction, gameplay section and mode fields. |
| `gameplay-reviews.json` | Researched annotations for games with little gameplay evidence. |
| `release-platform-enrichment.json` | Dated, edition-specific hardware evidence. Ambiguous products, unknown hardware and uncertain release dates stay in the review queue. |
| `platform-reviews.json` | Publisher, developer and platform-holder corrections that take precedence over automatic reviews. |
| `steam-product-reviews.json` | Exact AppIDs where a package or parent product obscured the individual listing. |

[The validation code](catalog_enrichment.py) checks identity, a fingerprint
of the original description, public references and supporting evidence for
each claim. It preserves the imported values in `gameplayEnrichment.originalTags`
and `metadataEnrichment.originalPlatforms`. It also keeps the stable ID,
original text and measured review and audience data available for inspection.

### How to judge a correction

- **Ports.** Look for evidence that the exact game shipped on the named
  hardware. Wikidata claims alone are insufficient. Steam desktop support
  starts with the storefront snapshot. Later native Linux or macOS additions
  require agreement between the listing, native executable and public depot.
  Backwards compatibility alone does not establish a new release.
- **Missing platforms.** Automatic checks keep earlier claims when an article
  leaves them out and queue them for review. Remove a claim only with
  supporting evidence. Normalize confirmed aliases and keep distribution
  channels, peripherals and processor architectures out of hardware lists.
- **Packages.** Archived Valve AppInfo and publisher manuals identify the
  RailWorks Class 20 DLC and both playable games in the Ben and Dan double
  pack. Search, ranking and details use the reviewed fields. The review
  history keeps the original reception figures.
- **Gameplay.** Cite the actions the player can take. A sparse tag list can
  guide research. It never justifies guessing at mechanics. Spelling variants
  such as `Rogue-like` and `Roguelike`, or `Rogue-lite` and `Roguelite`, each
  count once in scoring even if both source labels remain visible.
- **Other products.** For software tools, physical board-game companions and
  linear VR films, `gameplay-product-role-reviews.json` can establish
  `no-standalone-gameplay`. Release platforms still need their own evidence.

<details>
<summary>Results of the November 20 metadata review</summary>

The review considered all 33,549 games then in the catalog and changed
8,108 distinct records. It added 9,597 gameplay annotations to 6,476 games
(6,007 play modes and 3,590 mechanics or styles). It also updated 2,698
platform lists with 7,901 additions and 81 removals, including confirmed
aliases. Researchers examined 9,639 possible identities and accepted release
evidence for 6,724. The work combined automatic checks with 30 curated
gameplay reviews and 42 curated platform reviews.

</details>

### Profile review status

`metadata-review-backlog.json` lists the original 7,488 profiles and the open
questions for each stable ID. A review receipt records the claim, its
evidence and the result. A gameplay receipt explains what the player does.
A platform receipt covers each listed or retracted release. Console profiles
also go through the [complete metadata audit](CONSOLE_EXPANSION.md#complete-metadata-cohort).

The report counts 7,484 profiles as verified and all 7,488 as complete.
Completion allows an explicitly recorded gap when the available evidence
runs out. Look under `acceptedGaps` to see what remains uncertain. The
review notes cover eight legacy console games and *Snake*.

After rebuilding the catalog, write the current report with the
[project Python environment](../README.md#validation).

```sh
.venv/bin/python scripts/catalog_review_queue.py \
  --output .cache/metadata-review/progress.json
```

<details>
<summary>Examples of conflicting or incomplete sources</summary>

The December 2, 2026 review of *Snake* (Q1130125) found conflicting identity
details in the imported Wikidata item. Its English description says 1978, its
publication statement says October 1976, and its Linux, Windows and TRS-80
Model I claims have no references. The item explicitly distinguishes itself
from *Blockade*. [Wikidata revision](https://www.wikidata.org/w/index.php?title=Q1130125&oldid=2403802885)

Gremlin’s flyer names the arcade game *Blockade*, and the December 11, 1976
issue of *Cash Box* reports that it was shipping. Peter Trefonas recalls writing
*Worm* for the TRS-80, where the player steers a growing line that becomes an
obstacle. The CLOAD archive lists *Worm* in its March 1979 issue. These sources
document those releases. The review found no source linking the imported date,
platforms or gameplay to a single release under Q1130125.
[Gremlin flyer](https://flyers.arcade-museum.com/videogames/show/4138) ·
[*Cash Box*, December 11, 1976](https://www.worldradiohistory.com/Archive-All-Music/Cash-Box/70s/1976/Cash-Box-1976-12-11.pdf#page=40) ·
[Interview with Peter Trefonas](https://cen.acs.org/articles/94/i36/CEN-talks-Peter-Trefonas-photolithography.html) ·
[CLOAD issue archive](https://www.trs-80.com/sub-mag-cload.htm)

- *The Uncanny X-Men* (Q3989775). The issued NES manual documents solo play with
  a computer-controlled partner and simultaneous two-player co-op. Nintendo’s
  release list establishes LJN’s publishing role. The Game Developer Research
  Institute lists the game under Pixel without a cited developer credit. A
  preservation database attributes the sound driver to Bothtec. The game’s
  development studio remains unverified. [Issued manual](https://www.digitpress.com/library/manuals/nes/Uncanny%20X-Men.pdf#page=5) ·
  [Nintendo release list](https://web.archive.org/web/20140611225644id_/http://www.nintendo.com/consumer/downloads/nes_games.pdf) ·
  [Pixel listing](https://gdri.smspower.org/wiki/index.php/Pixel) ·
  [Sound driver research](https://www.vgmpf.com/Wiki/index.php?title=Famicom/NES_Sound_Driver_List#Bothtec_-_Unknown_Programmer)
- *The Punisher* (Q4051248). The November 1990 and January 1991 release records
  disagree. Sears advertised the NES cartridge in its 1990 order catalog, and
  Nintendo Power listed it among upcoming games in both its November/December
  1990 and January 1991 issues. In February 1991, Nintendo Power covered it as
  a recent release, and VideoGames & Computer Entertainment reviewed it. The
  NES manual supports the rail-shooter and solo-play labels. The first retail
  shipment month remains unverified. [Nintendo release list](https://web.archive.org/web/20140611225644id_/http://www.nintendo.com/consumer/downloads/nes_games.pdf) ·
  [January 1991 listing](https://manuals.plus/m/caccae61e84b0ba9986e9762585ca3c4d63cd4735978ccbecb7e4f184a8cf20d.pdf#page=8) ·
  [Sears catalog](https://spritecell.com/wp-content/uploads/2020/06/Sears-1990-sears-catalog-1990-pg1446-NES_full.jpg) ·
  [November/December Nintendo Power](https://fliphtml5.com/zrdmcs/fqfx/101/) ·
  [January Nintendo Power, p. 97](https://fliphtml5.com/zrdmcs/mvfo/) ·
  [February Nintendo Power](https://www.lolsuite.org/npower/Nintendo%20Power%20Issue%20021%20%28February%201991%29.pdf#page=100) ·
  [February 1991 review](https://assets.reetroz.com/pages/videogames-computer-entertainment-25/read/042.webp?v=3)
- *Ayakashi no Shiro* (Q554247). SETA’s own catalog establishes its publishing
  role and the May 25, 1990 Game Boy release. Gameplay footage supports the
  dungeon-crawler label. The Game Developer Research Institute lists the game
  under Minamimachi Bugyousyo, and its technical discussion compares shared
  code with other Game Boy games. The development credit remains unverified.
  [SETA’s published-game catalog](https://web.archive.org/web/19981212032653id_/http://www.seta.co.jp:80/menu/frmain.htm) ·
  [Gameplay footage](https://www.youtube.com/watch?v=aOj1OLDo76k) ·
  [Minamimachi Bugyousyo listing](https://gdri.smspower.org/wiki/index.php/Minamimachi_Bugyousyo) ·
  [Code comparison discussion](https://gdri.smspower.org/wiki/index.php/Talk:Biox)

The same console review ledger records the original release and publisher for
*Final Fantasy III*, *Persona 4*, and *Forza Motorsport 6*, regional publishers
and edition-specific modes for *Mario & Sonic at the Olympic Winter Games*, and
the distinct home-console and DS development credits for *The Legend of Spyro:
Dawn of the Dragon*. The five records retain their existing platform decisions.

</details>

### Research a missing claim

`review-non-console-gameplay.py` prepares Steam AppIDs from the pinned CSV
and exact article revisions for other games. Use
`--prompt scripts/gameplay-source-review-prompt.md` for a source-only review.
`review-gameplay-proof.py` checks the claims independently.
`import-gameplay-source-review.py` replays both archived reviews before
`--apply` updates the ledger.

The repository includes the accepted evidence. Run the following only to
research new facts or refresh the evidence. The first command contacts public
services and caches responses. Both can update tracked research files.

```sh
.venv/bin/python scripts/enrich-release-platforms.py --acquire --discover-steam
.venv/bin/python scripts/enrich-gameplay-metadata.py
```

A failed or rate-limited request tells you nothing about whether a port or
mechanic exists. Keep the previously supported facts until you can check.
Retain Wikipedia revision links, attribution and the CC BY-SA license for
excerpts. Paraphrase publisher statements and link to them.

### Audit a metadata change

Save the compressed catalog *before* applying the changes. For an update
limited to gameplay and platform enrichment, rebuild and run
`python3 scripts/audit-metadata-enrichment.py --baseline PATH`, replacing
`PATH` with your saved catalog. The audit replays those changes, compares
every record, and writes the differences and review queue to
`dist/data/metadata-enrichment-audit.json`. Changes to the set of game IDs
require a separate expansion or release audit.

[Discovery summaries](DESCRIPTIONS.md) have their own review process.
Ranking uses the underlying evidence. The build attaches the summaries
after it prepares the vectors, and production requires full coverage.

## Build and expand

**For a local preview, use [the quick start](../README.md#run-and-rebuild).**
It reads the tracked `dist/data/games.json.gz` directly. The importer writes
the same UTF-8 bytes as plain JSON and deterministic gzip with a zero
timestamp. Only the compressed file fits the source host’s per-file limit.
The uncompressed file is ignored.

### Recreate the Steam import

Run from the repository root. A first import downloads the roughly 401 MB
[Fronkon Games Steam Games Dataset](https://huggingface.co/datasets/FronkonGames/steam-games-dataset).
The pinned revision is `6c21457b9ebf0a6a7f5b91e11281d65d456ea30e`
(November 8, 2026). The dataset card lists MIT and credits the Steam Store
and SteamSpy. Counts, tags and availability reflect that date. Linked
artwork retains its owners’ rights.

For a first look, direct the output to a scratch directory. The limit applies
to the Steam selection. Console supplements come afterward.

```sh
python3 scripts/build_catalog.py --limit 5000 --output .cache/catalog-sample
```

The importer resumes `.cache/*.part` downloads and saves normalized rows in
`.cache/games.sqlite`. Changing the export size reuses those rows.
`--source /path/to/games.csv` uses an existing CSV offline.

| Option | Effect |
| --- | --- |
| `--limit 0` (default) | Include every Steam game with at least 50 reviews. Use `--min-reviews` to change the cutoff. |
| A positive `--limit` | Start with popular games and reserve places for genre coverage and benchmarks. These choices affect inclusion only. |
| `--refresh --limit 0` | Resolve the latest upstream revision and cache it separately. Check for changed records before adopting it. |

The parser repairs the joined `DiscountDLC count` header and excludes
software, demos, playtests, soundtracks, servers and records missing names or
tags. Of 125,855 distinct app records, 81,899 survived normalization and
30,208 met the threshold. The separately sourced *Silksong* record brought
the Steam total to 30,209.

### Rebuild the published files

Set up the [Python environment and build tools](LAYOUT.md#rebuild) first.
The following commands replace the catalog and derived files in your checkout.
Save a baseline before you start. The full import reconstructs the original
sources. For later additions, use the
[weekly release workflow](../docs/CATALOG_UPDATES.md#weekly-handoff).

```sh
python3 scripts/build_catalog.py
scripts/rebuild-release.sh --refit
```

The [rebuild script](rebuild-release.sh) checks summary coverage, regenerates
the embeddings, refits the overview, builds the interactive graph, redraws
the backgrounds and packages the site. It runs the tests and ranking evaluation
locally. See [layout rebuild steps](LAYOUT.md#rebuild) for the individual
commands, including `node scripts/build-layout.mjs`,
`build-dynamic-layout.py` and `npm run build:production`.

## Console and other storefronts

To refresh the original [Wikidata](https://www.wikidata.org/wiki/Wikidata:Data_access)
import, run `python3 scripts/refresh_wikidata.py` and then
`python3 scripts/build_catalog.py`. The importer uses public CC0 structured
data, caches responses and backs off after rate limits. It selects games by
Wikimedia sitelink count and requires known platforms and mapped genres.
A failed request leaves a gap. The checked-in `wikidata-catalog.json` lets
later imports reuse the results offline.

Records retain entity IDs, URLs, available revisions, original genre labels,
year, platforms, developer, series, official site and any Steam or IGDB IDs.
Wikidata P136 genre claims map into the same vocabulary as Steam tags.
These claims tend to be less detailed than community tags. The short source
descriptions come from Wikidata.

`console-annotations.json` adds linked editorial descriptions and gameplay
tags for 32 benchmark games. Year checks distinguish remakes and originals.
These annotations leave ratings, review counts and ranking weights alone.
`refresh_console_art.py` saves external Wikipedia thumbnail URLs, attribution
and rights notes in `console-art.json`. Each linked image has its own terms.

### When two sources describe the same game

- An exact Steam ID can add a console release to an existing point. Steam
  remains authoritative for its desktop operating systems. The importer
  ignores external Windows, macOS and Linux claims for Steam listings,
  including exact Wikidata and IGDB merges.
- A Steam game below the eligibility threshold stays out even when another
  source knows its Steam ID.
- Independent Wikidata entries use stable `wikidata-Q…` IDs. Remakes and
  distinct versions keep their own identities. Similar titles alone never
  trigger a merge.

## Additive console and handheld expansion

[The expansion guide](CONSOLE_EXPANSION.md) covers the two frozen inputs,
`console-expansion.json` and `console-expansion-3.json`. Each addition needs
an exact Wikidata and Wikipedia match, evidence of a past console or handheld
release, a substantive account of the game and linked artwork. The importer
checks for possible collisions against all 81,899 normalized Steam games,
including those below the review cutoff. It holds uncertain editions,
compilations, conflicting identities and known PC releases for review.

Each record preserves the article revision and platform field alongside the
structured claims. Gameplay tags rely on quoted introduction or gameplay
passages. Game details link the article, its CC BY-SA 4.0 license and the
artwork file page. Wikidata’s CC0 terms apply only to the structured claims.

In `catalog-meta.json`, look under `consoleCoverage` for two distinct counts.

- `reportedConsoleOnlyCount` includes games whose available release evidence
  supports that classification. A released playable PC collection or
  faithful remaster can exclude an original even when the PC record has a
  separate ID.
- `metadataReadyConsoleCount` also requires a matching quality reference and
  complete supporting evidence for the selected product and gameplay.
  Earlier games with unresolved evidence remain in the catalog.

The full evidence lives in `console-metadata-quality.json.gz` and the
corrections in `console-metadata-reviews.json`. The audit checks dates,
product identity, supporting material and preservation of earlier records.
Only reviewed corrections to identity or hardware scope can change earlier
summaries.

## IGDB ingestion

The [IGDB importer](import_igdb.py) is optional. To fetch live data from the
[IGDB API](https://api-docs.igdb.com/), supply `TWITCH_CLIENT_ID` and
`TWITCH_CLIENT_SECRET` or `IGDB_CLIENT_ID` and `IGDB_ACCESS_TOKEN` through
your environment or secret manager. Keep credentials out of command
arguments, files and logs. Check the IGDB terms before commercial use.

Choose one import command. Inspect its output before rebuilding the catalog
with `python3 scripts/build_catalog.py`.

```sh
# Import a sample
python3 scripts/import_igdb.py --limit 5000

# Resume a full import using cached pages
python3 scripts/import_igdb.py --limit 0

# Start a fresh dated cache to pick up changed metadata
python3 scripts/import_igdb.py --refresh --limit 0

# Normalize an existing array of expanded records offline
python3 scripts/import_igdb.py --from-json /path/to/export.json
```

The importer saves complete pages in `.cache/igdb/`, waits at least 0.3 seconds
between requests and backs off on temporary errors or rate limits. Main games,
remakes and remasters keep separate IDs. It excludes editions, bundles, DLC,
mods, episodes and seasons when the source identifies them.

Exact Steam IDs link storefront listings. IGDB slugs connect to Wikidata.
Records keep source descriptions, mapped genres, themes, keywords, franchises,
platforms, artwork and relationships between remakes, remasters and ports.

## Audience and reception fields

A game can be well known and have no Steam rating. **A missing rating means
we have no measurement.** Keep that value separate from zero.

| Field | What it measures |
| --- | --- |
| `positive`, `negative`, `reviewCount` | Steam review totals. All three are `null` without Steam reviews. |
| `rating` | The percentage of positive Steam reviews, `100 × positive / (positive + negative)`. Also `null` without reviews. |
| `popularity` | On Steam, log review volume scaled to the most reviewed eligible game. This helps decide which points stand out on the map. |
| `audience` | An estimate for other sources. Wikidata counts Wikimedia project links. IGDB counts user ratings. Each retains its source, definition, count, confidence and score. |
| `crossPlatformAudience` | Extra coverage data for Steam games. Their review-based signal still takes priority. |
| `reception` | IGDB’s rating with its own source and sample size, kept separate from Steam’s positive percentage. |

### How the estimates work

When at least 15 games appear in both sources, the importer compares their
log source counts with `1 - exp(-Steam reviews / 25000)`. It groups similar
counts and fits a curve through their medians that can only rise or stay
flat. That gives other games from the same source an audience score from
0 to 1. A second curve estimates how prominently a game should appear in
labels, search and map landmarks.

You can inspect the sample counts and points on each curve in
`additionalSources[].audienceCalibration` in the catalog metadata. When
there is too little overlap or no measured count, both estimates default
to 0.5 with low confidence. Neither estimate measures sales or active players.

## Steam corrections and franchises

- **Missing tags or reviews.** `catalog-supplements.json` fills gaps in the
  *Silksong* row with official app details, store tags and global review
  totals. It records the URLs, timestamp, fields and reason. Refresh it with
  `python3 scripts/refresh_supplements.py --appid 1030300`.
- **Missing descriptions or artwork.** `python3 scripts/refresh_metadata.py`
  reads either catalog format and queries Steam listings only. Add
  `--anchors` to prefer official short descriptions for benchmark games or
  `--appid 367520` to do so for *Hollow Knight*. The script still checks other
  missing fields. Inspect `replaceFields` and `sourceFields` in
  `metadata-patches.json` for replacements.
- **Series membership.** AppID mappings in `franchise_overrides.json` take
  priority over Wikidata P179 and IGDB franchises and collections. A blank
  means unclassified. A shared title prefix alone cannot establish membership.

## Current validation and known identity gaps

**Duplicate editions.** [The identity review](identity-review.json) links six
pairs across *Arkham City*, *Company of Heroes*, *Operation Flashpoint/ARMA*,
*Splinter Cell Conviction*, *OpenTTD* and *Dwarf Fortress*. The runtime groups
them in search and related results while keeping the original records and map
points. The review also fills missing Sonic franchise assignments. Other
remakes and ambiguous series still need individual checks.

**Platform corrections.** `catalog-corrections.json` adds Windows to two
Goemon games in Konami’s Steam collection and records the sources. Their
descriptions stay intact. A separate audit removed externally supplied
desktop OS claims from 153 Steam records while preserving native support,
IDs, tags, descriptions, model inputs, ratings and audience data. For
example, *Batman: Arkham Knight* lists Windows, PlayStation 4 and Xbox One.
The cancelled macOS and Linux ports stay out of desktop filters.

**Baseline checks.** The November 17 export passed checks for 31,049 unique
IDs, preserved Steam tags and review figures, null Steam fields on the 840
other entries, bounded audience and map scores, and benchmark mechanics,
platforms and artwork. The supplement had 1,726 eligible records, with 735
overlapping games for calibration. Of 32 benchmarks, 31 received richer
metadata and art. The *Pokémon Red/Blue* entry represents the 1998
international release, so its 1996 annotation did not apply. Changing that
year check requires rebuilding the catalog and layout together.
