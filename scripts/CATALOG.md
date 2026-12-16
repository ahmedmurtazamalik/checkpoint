# Game catalog

For ongoing additions, see the [daily scan and weekly handoff](../docs/CATALOG_UPDATES.md).
The counts below describe the original catalog before those batches.

The source snapshot contains 35,977 games: 30,209 eligible Steam games plus
5,768 separately attributed console and non-Steam games. The latest expansion
adds 2,428 complete-metadata console/handheld records while preserving all
33,549 pre-expansion identities and original source prose. Current coverage is
5,257 source-reported console-only records, including 5,249 metadata-ready
records. Review of the other eight is complete with the available evidence.
All new additions have complete,
source-linked authored summaries. Exact guarded corrections cover release
hardware, names, years, credits, modes, genres and artwork. Summary identity or
hardware-scope corrections require explicit reviews and original-record hashes. Official playable PC collections and
faithful remasters exclude their original cores from the console-only count.
This is researched coverage rather than an exhaustive historical release list.

The follow-up review completes 274 previously pending legacy profiles, raising
metadata-ready coverage from 4,726 to 5,000 and passing the 5,000-record milestone.
It adds no new identities and preserves the existing 2,428-record cohort and its
authored summaries. It left 261 console profiles in the review queue.
Vixen 357 remains in the catalog with a confirmed Windows release, reducing
console-only coverage from 5,262 to 5,261. The full independent evidence and
preservation audit passed with zero errors. Accepted sidecars feed the normal
catalog/runtime build. Deployment is outside this metadata pass.

The November 19 expansion previously added 2,500 source-checked console/handheld
records in two batches while preserving all 31,049 earlier records. Two
first-batch records received publisher-backed PC platform corrections.
The initial source import
links 738 Steam records to cross-platform metadata; 628 of those have at least
one reported platform outside the three Steam desktop operating systems. The
maintained review layer then updates 2,698 platform records across the catalog.
`dist/data/catalog-meta.json` is the authoritative count and provenance
record; console coverage is meaningful but not exhaustive.

## Maintained metadata

Source imports are inputs to the maintained catalog, rather than the final word
on gameplay or platform coverage. The November 20 enrichment workflow applies
exact-identity reviews after the imports and the existing publisher corrections:

- `gameplay-enrichment.json` contains reproducible, conservative extraction from
  original source descriptions and identity-checked Wikipedia introductions,
  gameplay sections and explicit game modes.
- `gameplay-reviews.json` contains separately researched gameplay annotations
  for weak records whose mechanics need more specific evidence.
- `release-platform-enrichment.json` records release hardware from dated,
  identity-checked article revisions. Structured Wikidata platform claims alone
  do not establish a release. Unknown hardware, ambiguous products, edition
  mismatches and unresolved release dates remain in its audit queue.
- `platform-reviews.json` supplies publisher/developer/platform-holder reviews
  for missing ports and corrections, taking precedence over automatic reviews.

The completed pass changes 8,108 distinct games: 6,476 receive 9,597 gameplay
annotations, including 6,007 play-mode tags and 3,590 mechanic/style tags;
2,698 receive platform updates with 7,901 added and 81 removed claims, including
source-confirmed alias normalization. Platform research examined 9,639 exact
identity candidates and accepted release evidence for 6,724 of them. All 33,549
records were checked for enrichment candidates. This combines conservative
extraction with 30 curated gameplay reviews and 42 curated platform reviews;
it is not exhaustive manual verification of every record.

`catalog_enrichment.py` validates identity, original description fingerprints,
public source references and evidence coverage before applying any changes.
Each game retains `gameplayEnrichment.originalTags` and/or
`metadataEnrichment.originalPlatforms`, together with the added facts and review
sources. Stable IDs, source descriptions, authored discovery summaries, measured
review counts, reception and audience data remain inspectable. Steam desktop OS
support uses the imported storefront snapshot and records later native Linux or macOS additions
when the exact Steam listing, native executable, and public depot agree. A later console release
does not imply a native release on every backwards-compatible machine.
Automatic reviews preserve earlier hardware claims when an article omits them;
absence from an infobox does not retract a release. Those retained claims stay
in a separate review queue and are not presented as newly verified facts.
Source-confirmed aliases can be normalized, and known distribution channels,
peripherals and processor architectures are excluded from hardware lists.

`steam-product-reviews.json` records exact Steam AppIDs whose imports returned a
parent product or shared package. Archived Valve AppInfo and publisher manuals
identify the RailWorks Class 20 DLC and the two independently playable games in
the Ben and Dan double pack. Imported reception figures stay in the review
provenance. Search, ranking, and details use each game's reviewed fields and
manual-backed gameplay summary.

### Profile review status

`metadata-review-backlog.json` records the starting 7,488 profiles by stable ID,
with the reasons and platform claims that were open at the start. A profile
counts as reviewed once every claim recorded for it has an exact source receipt.
The report also counts reviews completed with accepted gaps as completed work.
A gameplay receipt records what the player does and cites the evidence for the
reviewed labels. A release receipt covers each listed platform and cites any
retracted claim. Console profiles use the complete-metadata audit.

Source receipts verify 7,484 profiles. The report counts all 7,488 profiles as
complete and preserves unresolved claims under `acceptedGaps`. This includes
the eight-record legacy console review and the gameplay and release-platform
claims for *Snake*.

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

`gameplay-product-role-reviews.json` records exact Steam products whose published
purpose is a software tool, a physical board-game companion, or a linear VR
film. A verified entry resolves the gameplay claim as `no-standalone-gameplay`.
Any release-platform claim still needs its own source receipt.

After rebuilding the catalog, run the queue report to write the verified counts
and the current status of every profile.

```sh
.venv/bin/python scripts/catalog_review_queue.py \
  --output .cache/metadata-review/progress.json
```

`review-non-console-gameplay.py` stages exact Steam AppIDs from the pinned CSV
and exact article revisions for non-Steam records. The source-only gameplay
runner accepts those inputs with `--prompt scripts/gameplay-source-review-prompt.md`.
`review-gameplay-proof.py` checks the proposed claims independently, and
`import-gameplay-source-review.py` replays both archived reviews before
updating the ledger with `--apply`.

Spelling aliases such as `Rogue-like`/`Roguelike` and `Rogue-lite`/`Roguelite`
resolve to the same scoring evidence. Original source labels remain visible;
equivalent labels are not independent corroboration.

The research outputs are versioned, so ordinary catalog and runtime builds remain
offline and do not require the research caches. To research or refresh evidence,
use the project Python environment with `description-requirements.txt` installed:

```sh
# Explicit, cached public-source acquisition; resumes from saved responses.
.venv/bin/python scripts/enrich-release-platforms.py --acquire --discover-steam
.venv/bin/python scripts/enrich-gameplay-metadata.py

# Apply the maintained facts, then rebuild both geometry representations.
python3 scripts/build_catalog.py
node scripts/build-layout.mjs
NUMBA_NUM_THREADS=2 NUMBA_CACHE_DIR=.cache/numba .venv/bin/python scripts/build-dynamic-layout.py
npm run build:production
PATH="$PWD/.venv/bin:$PATH" npm test
```

Public APIs can throttle or fail; incomplete acquisition is not evidence that a
port or mechanic does not exist. Frozen, supported facts remain the build inputs.
Wikipedia evidence retains its revision, attribution and CC BY-SA license where
source excerpts are used; publisher statements are recorded as factual
paraphrases with links. Authored discovery copy never supplies gameplay facts.

Before changing a published catalog, save its compressed source as an audit
baseline. `audit-metadata-enrichment.py --baseline PATH` compares every record
with the evidence-backed overlays and writes
`dist/data/metadata-enrichment-audit.json`, including the actual changes and a
priority queue for remaining sparse records. A low tag count is a research
signal, not a reason to invent tags or a claim that every simple game needs the
same metadata density.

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
platforms. These initial source claims are subsequently reviewed by the maintained
metadata layer described above. Steam remains authoritative for its desktop operating systems:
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

`console-expansion.json` and `console-expansion-3.json` add reviewed records without modifying the earlier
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
records retain original data in guarded correction history. Explicit released
playable PC counterparts exclude an original from the console-only count even
when the PC remaster has a separate identity. `metadataReadyConsoleCount` is the
stricter current milestone: a matching compact quality reference and complete
source-bound associated/gameplay proof are required. The coverage report lists
legacy records with incomplete evidence separately, including records whose
editorial review is complete with accepted gaps.
The current accepted cohort, full quality sidecar and guarded old-record
corrections are `console-expansion-3.json`, `console-metadata-quality.json.gz`
and `console-metadata-reviews.json`. The independent release audit checks every
ready record, prior-field preservation, guarded authored corrections,
actual release dates, selected-product scope and supplemental source artifacts.
Missing Steam reviews and reception remain null. Existing cross-source overlap
calibrates the new encyclopedia audience proxy without changing old records.

Existing-record maintenance keeps a complete 2,834-row legacy quality sidecar,
including explicit holds, and composes it with the unchanged 2,428-row cohort
sidecar. All 5,262 quality identities remain, including Vixen 357; that evidence
history is distinct from the 5,261-record console-only classification.
The guarded legacy review ledger applies only to existing identities;
re-running the expansion finalizer with a smaller target must never truncate
the accepted cohort. Publication preserves all baseline IDs, original source
prose, measured reviews and audience values. Only separately reviewed authored
identity or hardware-scope corrections may change discovery summaries.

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
