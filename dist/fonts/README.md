# Map typography and font licenses

All bundled font software is licensed under the SIL Open Font License 1.1.
The complete license and copyright notices for each family are included beside
the WOFF2 files as `*-OFL.txt`. `sources.json` records the original Google Fonts
stylesheet, exact font and license URLs, byte counts, and SHA-256 checksums.

The WOFF2 files are unchanged Latin subsets supplied by Google Fonts. Fonts load
only when a theme uses them; no third-party font request is required at runtime.
Fallback fonts cover scripts and symbols outside those subsets.

## Theme assignments

| Theme | Interface | Display / headings | Relationship to the game |
| --- | --- | --- | --- |
| Atlas | DM Sans | Manrope | Original app theme; no game font is implied. |
| Night City | Rajdhani | Rajdhani | The freely licensed face identified in Cyberpunk 2077's interface. |
| Frontier | Libre Baskerville | Rye | Licensed visual matches for the period serif UI and rugged western headings, not Rockstar's modified fonts. |
| Wasteland | Share Tech Mono | Share Tech Mono | Licensed visual match for Pip-Boy terminal text; not Monofonto. |
| Elden Ring | EB Garamond | Cinzel | Licensed visual matches for bookish map labels and carved capitals; neither is an original game font. |
| Sheikah | Fira Sans | Fira Sans | Licensed visual match for the clear, softly geometric map UI; not Nintendo's original font or a fan font. |
| Skyrim | Jost | Jost | Licensed geometric visual match; not Futura Condensed. |
| Mass Effect | Jost | Jost | Share Tech Mono adds instrument-style counts to the star chart. |
| Tsushima | Jost | Cinzel | EB Garamond labels the ink landscape inspired by Ghost of Tsushima. |

The bundled Cormorant Garamond files retain their source and license records.
They are available for use but no active theme requests them.

These are game-inspired map interfaces. Except for the noted Rajdhani match,
the typography must not be described as the exact fonts from the games.

## Research and embedding restrictions

Reviewed November 25, 2026:

- [Indian Type Foundry's Rajdhani source](https://github.com/itfoundry/rajdhani)
  and [Google Fonts' Rajdhani license](https://github.com/google/fonts/blob/main/ofl/rajdhani/OFL.txt)
  establish the freely redistributable font source. Independent typographic
  identification associates it with the Cyberpunk interface; this is not a
  claim of endorsement by CD Projekt Red.
- [Typodermic's Chinese Rocks history](https://typodermicfonts.com/between-the-lines/stories/chinese-rocks/)
  confirms a textured variant appeared in Red Dead Redemption. Its
  [current font licensing terms](https://typodermicfonts.com/license/) expressly
  exclude website embedding from the free desktop download. A font file with a
  separate webfont license is required before replacing Rye with Chinese Rocks.
- [Typodermic's Monofonto history](https://typodermicfonts.com/between-the-lines/stories/monofonto/)
  confirms an earlier version was licensed for Fallout. Its free desktop
  download has the same current web embedding restriction; it is not bundled.
- [Futura Medium Condensed](https://www.myfonts.com/products/t-medium-condensed-futura-332752/)
  and [Perpetua](https://www.myfonts.com/collections/perpetua-font-monotype-imaging/)
  are sold with distinct webfont license options. No evidence of an applicable
  license for this project was supplied, so neither is bundled. Their association
  with the corresponding game is a visual identification, not confirmed by the
  foundry license pages.
- [Mantinia's official Adobe Fonts listing](https://fonts.adobe.com/fonts/mantinia)
  describes subscription and web-project use. Mantinia is a display/title face;
  it should not be presented as Elden Ring's map-label UI font. No Mantinia font
  software is copied into this project.
- No primary-source license permitting redistribution and web embedding was
  established for Breath of the Wild's original UI font or the fan-made
  Calamity font. Fira Sans is used instead.

To switch to any proprietary original later, obtain the precise webfont files
and a license covering the published domain, then replace the corresponding
`@font-face` and theme variables in `theme-fonts.css`. Owning a game or finding
a download of a game font does not supply that website license.
