# Game catalog

The current export contains 33,549 games: 30,209 eligible Steam games plus
3,340 separately attributed console and non-Steam games. The November 19
expansion adds 2,500 source-checked console/handheld records in two batches
while preserving all 31,049 original catalog records. Two first-batch records
received publisher-backed PC platform corrections. The platform audit reports
2,902 records with only console/handheld hardware in their supplied sources;
this is not an independent guarantee of exclusivity. The export links 738 Steam
records to cross-platform source metadata; 628 of those have at least one
reported platform outside the three Steam desktop operating systems. `dist/data/catalog-meta.json` is the authoritative count and provenance
record; console coverage is meaningful but not exhaustive.

Authored discovery summaries are a separate source-linked layer, documented in
[DESCRIPTIONS.md](DESCRIPTIONS.md). Original descriptions stay intact as model
inputs; finished summaries appear in rich game details after vector preparation.
Generated deployment metadata reports actual authored coverage. The production
coverage gate rejects an incomplete rewrite instead of representing excerpts or
generic fallback text as finished descriptions.

The tracked catalog snapshot is `dist/data/games.json.gz`, a deterministic
zero-timestamp gzip of the complete UTF-8 JSON. The uncompressed JSON exceeds
the source host’s per-object Git limit and is a local, ignored development
artifact. `build_catalog.py` writes both forms from identical bytes. Catalog
readers support a gzip-only checkout, so a fresh clone does not require the
401 MB upstream download or an untracked JSON file. `refresh_metadata.py`
also reads either form and only sends Steam records to Steam's metadata API.

## Build and expand

Run from the `game-atlas` directory:

```sh
python3 scripts/build_catalog.py
python3 scripts/build_catalog.py --limit 5000
python3 scripts/build_catalog.py --refresh --limit 0
python3 scripts/refresh_wikidata.py
python3 scripts/build_catalog.py
```

`--limit 0` (the default) exports all Steam records with at least 50 reviews.
`--min-reviews` changes that threshold. A positive limit selects a popularity
core with genre coverage and explicit benchmark anchors; those anchors control
inclusion only, never scores. Open-data console supplements are added after
Steam selection and are not subject to a nonexistent Steam review count.

The first Steam import downloads the roughly 401 MB public CSV. It resumes
`.cache/*.part` downloads and checkpoints normalized records in
`.cache/games.sqlite`. Changing export size reuses this cache without network
access. `--refresh` resolves the newest upstream revision; a new revision gets
its own cached file. `--source /path/to/games.csv` supports offline imports.

The original source is the
[Fronkon Games Steam Games Dataset](https://huggingface.co/datasets/FronkonGames/steam-games-dataset),
pinned to `6c21457b9ebf0a6a7f5b91e11281d65d456ea30e` (November 8, 2026).
The dataset card labels it MIT and attributes Steam Store and SteamSpy.
Review counts, tags, and release availability are a dated snapshot. Artwork is
linked and remains subject to its respective owners' rights.

The parser excludes software, demos, playtests, soundtracks, servers, and
nameless or untagged records. It repairs the upstream joined
`DiscountDLC count` header. The initial CSV has 125,855 distinct app records,
81,899 survive normalization, and 30,208 meet the review threshold. One
separately sourced Steam supplement currently adds Silksong.

## Console and other storefronts

`refresh_wikidata.py` uses public, credential-free
[Wikidata structured data](https://www.wikidata.org/wiki/Wikidata:Data_access)
under CC0. It selects prominent video-game entities by actual Wikimedia
sitelink counts, then requires known release platforms and mapped gameplay
genres. API results are cached and rate-limit responses are retried with
backoff. A failed request does not create replacement data. The generated
`scripts/wikidata-catalog.json` is committed as a reproducible input; ordinary
catalog builds use it offline.

The supplement preserves entity IDs, source URLs, any available revision, original genre labels,
release year, platforms, developer, series, official URL, and external Steam
and IGDB IDs when supplied. Tags are explicit translations of P136 genre
claims into the vocabulary also used by Steam. They are thinner than Steam's
community annotations and are not AI-generated game facts. Short descriptions
are Wikidata CC0 descriptions. `console-annotations.json` separately improves
32 benchmark games with explicit source-linked editorial descriptions and
shared gameplay tags, with release-year guards to distinguish originals from
remakes. These annotations never set ratings, review counts, or ranking boosts.
`refresh_console_art.py` obtains external Wikipedia thumbnail URLs for those
benchmarks, storing article/file attribution and copyright notes in
`console-art.json`; it does not download image bytes. Wikimedia images, when present, are linked;
each Commons file has its own copyright and licensing information.

Exact Steam external IDs enrich existing Steam points with console release
platforms. Steam remains authoritative for its desktop operating systems:
external Windows, macOS, and Linux claims never add OS support to an existing
Steam record. This prevents cancelled or historical ports from becoming current
Steam OS recommendations. The same rule applies to exact Wikidata/IGDB identity
merges. Standalone non-Steam records retain their own reported platforms. Records known to have a Steam ID but failing the current Steam
eligibility threshold are not reimported under a second identity. Independent
non-Steam entries use stable `wikidata-Q…` IDs. Remakes and separately modeled
versions keep their own entity IDs. No fuzzy title match collapses games.
Historical platform claims are not a guarantee of current availability in a
specific region or storefront.

## Additive console and handheld expansion

`console-expansion.json` adds reviewed records without modifying the earlier
catalog inputs. [CONSOLE_EXPANSION.md](CONSOLE_EXPANSION.md) describes acquisition,
the acceptance gates, description authoring and the baseline-preservation audit.
Each addition requires exact Wikidata/Wikipedia identity, a past release,
console/handheld platform evidence, a substantive source narrative and linked
artwork. Known PC releases, compilations, conflicting identities and uncertain
Steam title/edition collisions are withheld. Collision checks use all 81,899
normalized Steam records, including games below the published review threshold.

The new source retains both structured claims and the article's platform field,
revision and conservative PC/mobile-port checks. Its extra gameplay tags come
from narrow phrases in the introduction or gameplay sections, with source
excerpts retained. They never come from a title or from generated descriptions.
Wikipedia narrative is attributed separately under CC BY-SA 4.0; Wikidata's CC0
license applies only to its structured claims. Per-game details link the article,
its license and the artwork file page.

`catalog-meta.json.consoleCoverage` counts distinct non-Steam records by all
supplied platform claims. Its `reportedConsoleOnlyCount` is source-reported
coverage, not a guarantee that historical release lists are complete. Earlier
records retain their original data and may model PC editions separately.
Missing Steam reviews and reception remain null. Existing cross-source overlap
calibrates the new encyclopedia audience proxy without changing old records.

## IGDB ingestion

A resumable importer is ready for richer all-platform metadata when credentials
are configured. It follows the [official IGDB API](https://api-docs.igdb.com/)
and reads secrets only from the ingestion environment. Credentials are never
written to catalog JSON, static files, source, command arguments, or logs.

Set `TWITCH_CLIENT_ID` and `TWITCH_CLIENT_SECRET`, or `IGDB_CLIENT_ID` and
`IGDB_ACCESS_TOKEN`, through your normal environment/secret manager, then run:

```sh
python3 scripts/import_igdb.py --limit 5000
python3 scripts/import_igdb.py --limit 0
python3 scripts/import_igdb.py --refresh --limit 0
python3 scripts/build_catalog.py
```

Successful expanded pages are cached in `.cache/igdb/`; rerunning resumes by
reusing them. `--refresh` starts a dated cache generation so older IDs can be
revisited for new releases and changed metadata. The importer requests at most
one page per 0.3 seconds, backs off on transient errors/429s, and saves no partial
page as complete. `--from-json /path/to/export.json` normalizes an existing array
of expanded API records offline without credentials.

Main games, remakes, and remasters retain separate IDs. Editions, bundles,
DLC, mods, episodes, and seasons are excluded where identified by the source.
Exact external Steam IDs merge storefront listings. IGDB slugs recorded by
Wikidata connect those sources without a fuzzy title match. IGDB records
preserve source descriptions, mapped genres/themes/keywords, franchises,
platforms, artwork, and remake/remaster/port relationships. IGDB API usage is
subject to its terms; commercial use needs the appropriate agreement. No live
IGDB import is claimed when credentials are absent.

## Audience and reception fields

Steam `reviewCount`, `positive`, `negative`, and `rating` retain their source
meaning. `rating` is `100 * positive / (positive + negative)`, a raw positive
review percentage. `popularity` is a log-normalized review-volume proxy, not
sales or players. All four review/reception fields are `null` for a console
record without Steam reviews.

A non-Steam `audience` object has `source`, `count`, `definition`, `confidence`,
and a calibrated `score` in 0–1 when enough overlap exists. Wikidata's raw count
is the number of Wikimedia project sitelinks: encyclopedia coverage, not
reviews, sales, owners, or current players. IGDB uses its separate user-rating
count. With at least 15 overlap games, the builder fits monotonic medians of log source counts against
`1 - exp(-Steam reviews / 25000)` for games present in both sources. Calibration
knots and overlap sample counts appear in provenance. A second monotonic fit maps
source counts onto the Steam map-prominence scale, giving console points fair
label/search/landmark visibility without fabricated reviews. With insufficient
overlap or no measured count, both signals use an explicitly documented neutral
0.5 prior with low confidence. This puts distinct
proxies on a useful comparable scale while retaining uncertainty and source;
it does not turn those proxies into invented Steam reviews.

Steam keeps its review-based audience signal even when another source supplies
coverage. Such enrichment is stored as `crossPlatformAudience`. IGDB reception
is stored separately as `reception`, with its source and sample size, and never
substituted for a Steam positive-review percentage. Missing reception must not
be silently treated as zero or as poor reception.

## Steam corrections and franchises

`catalog-supplements.json` fills the upstream Silksong row's missing tags and
review totals using official Steam app details, store tags, and global review
statistics. Its URLs, timestamp, fields, and reason are retained. Refresh it
with `python3 scripts/refresh_supplements.py --appid 1030300`.

`metadata-patches.json` fills missing descriptions/artwork from official Steam
app details. Run `python3 scripts/refresh_metadata.py`, or add `--anchors` to
replace benchmark games' marketing-preface descriptions with official short
descriptions. `--appid 367520` refreshes a specific game. These replacements are
explicit in `replaceFields` and `sourceFields`.

Steam franchise groups are editorial app-ID mappings in
`franchise_overrides.json`; Wikidata P179 and IGDB franchises/collections add
source-based groups. Existing explicit Steam groups win over supplemental
groups. Absent membership means unclassified. Franchise coverage and edition
deduplication are incomplete; title prefixes alone never establish membership.

## Current validation and known identity gaps

The November 17 baseline export passed checks for 31,049 unique stable IDs, unchanged
Steam source tags/review totals/reception, null Steam-review fields on all 840
non-Steam entries, finite bounded audience/map signals, and correct benchmark
mechanics/platforms/art. The source supplement contains 1,726 eligible structured
records; 735 overlapping games calibrate both audience and landmark prominence.
31 console benchmarks receive richer editorial metadata and artwork. The
Pokémon Red/Blue entity represents the international 1998 release, so its 1996
annotation guard intentionally does not apply to this export. Correcting that
guard requires a coordinated catalog/layout rebuild.

Exact IDs avoid unsafe merges but do not guarantee complete deduplication.
The source-backed `identity-review.json` maps six known edition pairs, including
Arkham City, Company of Heroes, Operation Flashpoint/ARMA, Splinter Cell
Conviction, OpenTTD and Dwarf Fortress. The production runtime uses these exact
relationships to collapse duplicates in search and related-game results while
retaining each separately sourced catalog record and map point. It also fills
reviewed missing Sonic franchise assignments. Other remakes and ambiguous
series still need exact identity review; console metadata and artwork coverage
remain partial. `catalog-corrections.json` records the later Windows release of
two Goemon games in Konami's released Steam collection. Only their platforms
and correction provenance change; their original descriptions stay intact.

The final platform audit corrected 153 enriched Steam records by removing only
externally supplied desktop-OS claims. Steam-native OS values, all game IDs,
tags, descriptions, vector inputs, ratings, and audience signals remain
unchanged. Batman: Arkham Knight correctly lists Windows, PlayStation 4, and
Xbox One; the cancelled macOS/Linux ports do not enter desktop filters.
