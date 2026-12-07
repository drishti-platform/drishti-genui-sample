<!-- Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved. -->
# Vendored libraries

Copied unchanged (nothing is edited here), loaded from this server only: no CDN, no external URL. `refresh.py` re-vendors them; `VERSIONS.json` records
the commits.

| Item | Where | Source repository, branch, commit | Version | Licence |
|---|---|---|---|---|
| **Drishti Elements**: the complete release tree (`cli.py dist`): the libraries `drishti-core`, `-inputs`, `-grid`, `-chart` (and maps), `-data`, `-views` (the painter), `-events`, `-graph`, `-tree`, `-designer`, their parts and workers, type declarations, fixtures | `drishti-elements/3.7.0/elements/` | drishti-elements, **tag `v3.7.0`, `0e64e00c3ac002c4bdd19584e815293e90b168e2` (includes the gate fixes: ECharts patched for Trusted Types (`vendor/echarts/PATCHED.md`), the columnar row model's setRows, pack order, the settle signals of the graph and the code editor)** | 3.7.0 | Proprietary, Ashutosh Sinha (`LICENSE` in the folder) |
| Elements CSS: the design tokens with every theme (light, dark `terminal`, blue, green, wallstreet, crimson ...), the component sheets, the theme files | `drishti-elements/3.7.0/css/`, `themes/`, and the one-file sheet `drishti-elements.css` | same | 3.7.0 | same |
| Elements one-file pack: `drishti-elements.js` (all libraries + ECharts, `cli.py pack --libs all --maps --data`) and `drishti-elements-pack.json` (SRI hashes) | `drishti-elements/3.7.0/` | same | 3.7.0 | same |
| Elements brand, shared data tables (`data/`), config, tools, gallery (the demos; not loaded by the app), fixtures | `brand/`, `data/`, `config/`, `tools/`, `gallery/`, `fixtures/` | same | 3.7.0 | same |
| Fonts and icons: Elements ships no font files (system fonts); its icon set is drawn by the painter (inline SVG) and the brand SVGs are in `brand/` | | same | | same |
| Apache ECharts (one local change: `drishti-elements/3.7.0/vendor/echarts/PATCHED.md`, the innerHTML clears made replaceChildren for Trusted Types) | `drishti-elements/3.7.0/vendor/echarts/` | bundled in Elements | 6.1.0 | Apache-2.0 (`LICENSE`, `NOTICE`; `LICENSE-d3` for the d3 code inside) |
| ECharts GL (one local change, `PATCHED.md`) | `.../vendor/echarts-gl/` | bundled in Elements | 2.1.0 | BSD-3-Clause |
| Natural Earth country and admin-1 boundaries, world regions | `.../vendor/echarts/maps/` | bundled in Elements | 5.1 | Public domain |
| Apache Arrow JS | `.../vendor/apache-arrow/21.1.0/` | bundled in Elements | 21.1.0 | Apache-2.0 (`LICENSE`, `NOTICE`) |
| CodeMirror 5 | `.../vendor/codemirror/` | bundled in Elements | 5.x | MIT |
| Elements' own list of the above, with licence policy | `.../vendor/VENDOR.md` | | | |
| **Drishti console look**: the chrome's style sheets (`theme`, `terminal`, `layout`, `nav`, `gradients`, `controls`, `touch`, `phone`), the theme bootstrap script `drishti_theme-init.js`, the brand mark and icons, Bootstrap 5.3.8 and Bootstrap Icons (CSS, JS, fonts), the Cinzel and Playfair fonts. Copied unchanged; served at `/static/vendor/` because the sheets name their fonts as `/static/vendor/fonts/...`. Only files and markup are taken; no console Python is imported | `drishti-console-look/` | drishti (console), `i9d/shell-model`, `4c184b46494decb4a7103c43d1f8ea220461e85c`; refreshed by `refresh.py --console-look PATH` | console sheets as of that commit | Drishti files: proprietary, Ashutosh Sinha (same owner and terms as this app); Bootstrap and Bootstrap Icons: MIT (`bootstrap/LICENSE`, `bootstrap-icons/LICENSE`); Cinzel and Playfair Display: SIL OFL 1.1 (`fonts/OFL-*.txt`) |
| **Rachana JavaScript bundles**: `rachana.runtime.js` (compile + bind, what `<rachana-view>` loads) and `rachana.tools.js` (adds editing and doc lint; what the page uses for the browser compile check and what `mini-racer` runs), TeaVM builds, with `SHA256SUMS` | `rachana/js/bundle/` | drishti-rachana, tag `v1.6.0`, `570e15cae38fe085cb7f85ccc397735b32393cb3` (language level 1.5, contract 1.6, framed streaming `rachana.stream`) | 1.6.0 work | Proprietary, Ashutosh Sinha (`rachana/LICENSE`) |
| Rachana runtime sources: `<rachana-view>`, the Data Protocol client over Elements' `rdpSource`, the screen and worker | `rachana/js/src/` (with `links.js`, the link-map resolver of `<rachana-view>`) | same | 1.6.0 | same |
| **Rachana Python package** (`drishti_rachana`: Data Protocol host, engine, libraries reader; its adapters and conformance runner; the bundles live in `rachana/js/bundle`) | `rachana/python/drishti_rachana/` | drishti-rachana, tag `v1.6.0`, `570e15cae38fe085cb7f85ccc397735b32393cb3` | 1.6.0 | Proprietary, Ashutosh Sinha (`rachana/LICENSE`) |
| **Framed streaming**: now part of the rows above (the bundle has `rachana.stream`; `rachana/kit/rachana_genui/framed.py`, `rachana/python/drishti_rachana/stream.py`, `rachana/js/src/stream.js`) | | drishti-rachana, tag `v1.6.0`, `570e15cae38fe085cb7f85ccc397735b32393cb3` | 1.6.0 | same |
| **GenUI kit** `rachana_genui` (catalogue, checker, boards, row sources) and the tools' definitions `schemas/*.json` (`describe_data` 0.2.0 with column `ref`, `describe_links`; `links.py`) | `rachana/kit/` | drishti-rachana `tools/sajha`, tag `v1.6.0`, `570e15cae38fe085cb7f85ccc397735b32393cb3` | 0.4.0 | same |
| **Fragment libraries**, every library of the Rachana repository: `core` 1.5.0, `finance`, `ops`, `ai`, and the domain libraries `market-risk`, `credit-risk`, `liquidity`, `regulatory`, `treasury`, `genomics` (230 fragments in all; fragments, examples, goldens, MANIFEST hashes) | `rachana/libraries/` | drishti-rachana `libraries/`, same commit | see each `*.rachana-lib.yaml` | same |
| Language tables: `rachana.lang.json`, `sutra.schema.json` | `rachana/spec/` | drishti-rachana `spec/1/`, same commit | 1.4 | specification licence (same repository) |

The separate repository `drishti-platform/drishti-rachana-libraries` was checked (cloned read-only, commit `c9e018a`): it holds only `core` 1.0.0 (the LB1 baseline, 28 fragments), older than the `core` 1.5.0 vendored here, and no other library, so nothing is taken from it. This app's own library `banking-risk` lives in `app/fragments/banking-risk/` (not vendored: written here).

Third-party code inside Elements is only under the licences its own `vendor/VENDOR.md` allows (MIT, Apache-2.0, BSD, ISC, OFL, MPL, public domain). Nothing here
is fetched at run time.
