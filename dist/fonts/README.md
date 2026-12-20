# Map typography and font licenses

To change a theme's type, start in [`theme-fonts.css`](../theme-fonts.css).
The `--font-ui` variable sets controls and body text. `--font-display` sets
headings. Tsushima also has a map face, and Mass Effect has a readout face.

## Theme assignments

| Theme | Interface | Headings | Where to look |
| --- | --- | --- | --- |
| Atlas | DM Sans | Manrope | The default map and game cards |
| Night City | Rajdhani | Rajdhani | Narrow labels and panel titles |
| Frontier | Libre Baskerville | Rye | Book-style text and western lettering |
| Wasteland | Share Tech Mono | Share Tech Mono | Terminal-style text |
| Elden Ring | EB Garamond | Cinzel | Map labels and carved capitals |
| Breath of the Wild (`sheikah`) | Fira Sans | Fira Sans | Controls and map labels |
| Skyrim | Jost | Jost | Geometric labels and headings |
| Mass Effect (`galaxy`) | Jost | Jost | Share Tech Mono for instrument readouts |
| Tsushima | Jost | Cinzel | EB Garamond for map labels |
| Plain | IBM Plex Mono | Manrope | Index-style labels, readouts and map labels |

These are interpretations of the games' typography. The notes below explain
which faces we could identify. Cormorant Garamond is also in the bundle with
its license, though none of the current themes use it.

## Change a font

1. Check the font's license for web use and redistribution. All bundled
   families use the SIL Open Font License 1.1. Keep the copyright notice
   and `*-OFL.txt` file beside each family's WOFF2 files.
2. Update [`sources.json`](sources.json) with the stylesheet, font and
   license URLs, byte counts and SHA-256 checksums. The current WOFF2
   files are the original Latin subsets from Google Fonts. Browsers
   fetch them locally as needed and use fallbacks for other scripts.
3. Update the `@font-face` declarations and theme variables. Run
   `npm run build` and `node tests/theme-assets.test.mjs` from the repository
   root. Check a long game title, a crowded map and the theme picker.

## Research and embedding restrictions

The project reviewed these sources on November 25, 2026. A desktop download
and a webfont license can have different terms. Before switching to a
proprietary face, obtain the webfont files and a license covering the site.

- **Night City.** [Indian Type Foundry](https://github.com/itfoundry/rajdhani)
  and [Google Fonts](https://github.com/google/fonts/blob/main/ofl/rajdhani/OFL.txt)
  document Rajdhani's source and license. Independent typographic research
  identified Rajdhani in Cyberpunk 2077's interface. This identification
  implies no endorsement by CD Projekt Red.
- **Frontier and Wasteland.** Typodermic describes a textured version of
  [Chinese Rocks](https://typodermicfonts.com/between-the-lines/stories/chinese-rocks/)
  in Red Dead Redemption and an early version of
  [Monofonto](https://typodermicfonts.com/between-the-lines/stories/monofonto/)
  in Fallout. Its [free desktop license](https://typodermicfonts.com/license/)
  excludes website embedding. Checkpoint uses Rye and Share Tech Mono.
- **Other commercial fonts.** [Futura Medium Condensed](https://www.myfonts.com/products/t-medium-condensed-futura-332752/)
  and [Perpetua](https://www.myfonts.com/collections/perpetua-font-monotype-imaging/)
  have separate webfont options. The project has no record of a license for either.
  Their associations with games are visual identifications.
  [Mantinia](https://fonts.adobe.com/fonts/mantinia) is a display face
  available through Adobe Fonts. We have no evidence that Elden Ring
  uses it for map labels. None of these files ship with Checkpoint.
- **Breath of the Wild.** The review found no primary source allowing
  redistribution and web embedding of the game's original interface font
  or the fan-made Calamity font. This theme uses Fira Sans.
