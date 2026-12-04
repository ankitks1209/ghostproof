# GhostProof UI design: the Counterfactual Workbench (frozen, approved at Task 14)

Product: GhostProof, the Counterfactual Workbench. Identity: **Night Bench**. Wordmark: gh○stpr●●f (hollow circle, then two filled circles, set in IBM Plex Mono Medium; the accessible name is "GhostProof"). Favicon: a hollow circle and a filled circle (`frontend/public/favicon.svg`). Tagline: **Would your tests notice?** Positioning: **Trust evidence, not green checkmarks.**

The product is a professional repository investigation workspace, not an analytics dashboard. There are no cards, gradients, blur, decorative glows or looping animation. Regions are separated by surface tone.

Approved by the project owner on 2026-12-04. This file records the approved decisions and the measured verification of the implementation. Items not implemented or not verified are listed at the end.

## 1. Visual tokens

| Token | Value | Role |
|---|---|---|
| `--bg` | `#121315` | Page background |
| `--surface-1` | `#18191C` | Panels, top bar, dock |
| `--surface-2` | `#202226` | Controls, table headers, cards |
| `--band` | `#2A2620` | Selected line band |
| `--bone` | `#E6E1D6` | Primary text and detected glyphs |
| `--bone-2` | `#A8A196` | Secondary text, inconclusive glyphs, **essential control boundaries on surface 2 and the band** |
| `--amber` | `#E0A458` | Current focus, selection, mutated source |
| `--violet` | `#B69CFF` | Surviving mutations |
| `--border` | `#6E6A62` | Region borders on the page background and surface 1 only |

Amber means current focus, selection or mutated source. Violet means surviving mutations. Meaning never rests on colour alone: every outcome class also has its own shape or line style and its exact outcome code in the accessible name.

**Note on `bone-2`.** The approved brief says to use "bone-2" for essential control boundaries on surface 2 and the band, but it does not give a value. The implementation maps `bone-2` to the existing secondary text tone `#A8A196` so that no new colour is invented. If a different `bone-2` was intended, change one custom property.

Outcome classes: filled bone glyph and solid underline = KILLED (detected); hollow violet glyph and dashed violet underline = SURVIVED; hatched neutral glyph and wavy underline = inconclusive (INVALID_MUTANT, TIMEOUT, INFRASTRUCTURE_ERROR, COLLECTION_ERROR, TEST_ERROR, INCOMPLETE_EXECUTION, NO_EXECUTED_TESTS); dotted glyph and dotted underline = not executed (NOT_RUN, EMPTY_CLAIM). All 11 exact codes are preserved.

## 2. Typography, spacing, focus, motion

- IBM Plex Sans 14px/20px for the interface (Regular and SemiBold). IBM Plex Mono 14px/22px for code and 12px/16px for graph labels. IBM Plex Mono Medium for the wordmark. IBM Plex Serif Italic 20px/28px for the central question.
- Fonts are self-hosted from `frontend/src/fonts/` under the SIL Open Font License 1.1 (`OFL.txt`, `THIRD_PARTY_NOTICES.md`). Local fallbacks are system UI, system monospace and Georgia. No font service is contacted: the browser check recorded 0 external requests.
- 4px base unit. 12px and 16px panel padding. Focus ring: 2px amber with 2px offset (measured in Chrome: `rgb(224, 164, 88)`, 2px, solid, offset 2px).
- Motion: selection highlight and Flow strand emphasis 120ms, original/mutated changed-span crossfade 160ms. `prefers-reduced-motion: reduce` disables all animation and transition (measured: animation `none`, transition `0s`; with motion allowed: `fade` 0.16s and 0.12s). Nothing simulates execution progress.

## 3. Contrast (measured, not assumed)

Tool 1: `wcag-contrast` 3.0.0 (WCAG 2.x formula), run in a temporary folder outside the repository.

| Colour | on `#121315` | on Surface 1 `#18191C` | on Surface 2 `#202226` | on band `#2A2620` |
|---|---|---|---|---|
| Bone `#E6E1D6` | 14.26 | 13.48 | 12.22 | 11.53 |
| Secondary / bone-2 `#A8A196` | 7.26 | 6.87 | 6.22 | 5.87 |
| Amber `#E0A458` | 8.52 | 8.05 | 7.30 | 6.89 |
| Violet `#B69CFF` | 8.13 | 7.69 | 6.97 | 6.58 |
| Border `#6E6A62` | 3.45 | 3.27 | **2.96** | **2.79** |

The Surface 1 column matches the ratios in the brief (13.48, 6.87, 8.05, 7.69, 3.27). The border token is below 3:1 on Surface 2 and on the band, so essential control boundaries there use bone-2 (6.22 and 5.87).

Tool 2: rendered check in Google Chrome 158 (headless), `scripts/browser-checks/contrast.mjs`. It reads the computed colour and the effective opaque background of every visible text node and every control border, on all dock tabs at 1440px and on all mobile tabs at 390px. Results are in `docs/ui-verification/rendered-contrast.json`.

- Lowest rendered text contrast: **5.87:1** (`#a8a196` on the band). Every text pair is at least 4.5:1.
- Lowest rendered control-border contrast: **6.87:1** (bone-2 on Surface 1). Every border is at least 3:1.
- Violet is used only for glyph strokes and the dashed underline, never for text (6.97 on Surface 2, 7.69 on Surface 1, both above 3:1).
- Table cell borders on Surface 2 and the band also use bone-2.

Tool 3: axe-core 4.14.1 (WCAG 2.0 A and AA, 2.1 AA, 2.2 AA and best-practice rules) found **0 violations** at 1440, 1280, 1024, 900, 768 and 390px on the recorded view. The earlier build had four findings (ARIA table roles without rows, an unfocusable scrollable region, an empty header, a missing favicon request). They were fixed and re-measured. axe covers only what automation can check. It is not a certification.

## 4. Layout

| Width | Layout |
|---|---|
| 1440px and wider | Persistent top bar. Central question and Mutation DNA strip. Three columns: Repository Explorer, Ghost Lens, Parallel Realities inspector. Bottom evidence dock with Evidence Flow, Provenance, Tables and Limitations. |
| 1024 to 1439px | Explorer becomes a drawer opened by the visible **Files** button (closes with Esc). |
| 768 to 1023px | Source and Inspector are tabs. DNA and the dock stay. |
| below 768px | Compact top bar with the persistent evidence label. Horizontally scrollable DNA with 44px buttons. Tabs: Code, Realities, Flow, More. Code wraps with hanging indentation. Vertical Evidence Flow. Previous, Next and Next ghost controls in the Code tab. |

Targets: desktop controls at least 24px (measured smallest 24px, a summary toggle; selects and buttons 28px), DNA buttons 28px. Mobile controls and DNA buttons 44px (measured smallest 44px). Measured page overflow: 0px at 390, 768, 900, 1024, 1280 and 1440. Horizontal scrolling is used instead of shrinking targets.

## 5. Mandatory features (implemented)

- **Mutation DNA**: real buttons in a CSS grid, rows Weak and Improved, grouped by qualified symbol in inventory order, per-requirement counts, adequacy denominators, incomplete-analysis markers and discard counts. CC-1 appears after a labelled divider and is excluded from counts and adequacy. Hover and focus previews only repeat recorded results. Groups with more than 40 mutants collapse into a summary button instead of shrinking targets.
- **Repository Explorer**: lists the verified fixture files and the requirement-to-symbol associations from the manifest, with a note that association is not specificity or coverage.
- **Ghost Lens**: verified source, UTF-8 byte offsets converted to string indexes, outcome-specific underlines (up to three lanes with overflow counts), Both mode with paired gutter marks, an inline counterfactual card (original lines, modified lines, exact change, both outcomes), and an Original/Mutated switch that is enabled only when the rebuilt file's SHA-256 equals `mutant_source_sha256` (or the challenge `source_sha256`). Otherwise only the recorded diff is shown. If fixture context fails verification the report stays valid and the viewer says why the source is unavailable.
- **Parallel Realities**: a real two-by-two table. Original code shows baseline results shared by the claim. Mutated code shows exact outcomes, failing node IDs and measured phase states. No durations are shown because the payload has none.
- **Evidence Flow**: handwritten SVG, one strand per mutant and requirement, left half by weak outcome and right half by improved outcome, zero-count nodes hidden in the graph, CC-1 in a separate figure, vertical on mobile, and a transition matrix table (non-zero rows plus the full 11 by 11 grid).
- **Recorded and live evidence**: the recorded report loads with no Backend. The Backend client uses only the six approved operations. The state machine covers starting, retry, unavailable, busy 409, accepted, polling with the Backend's actual finished and planned counts, completed, failed, HTTP errors, unreadable report and withheld snapshot. A completed live run offers **Open in workspace**. It never replaces the selected report on its own. Changing the report remounts the workbench, which resets all selection.
- **Provenance and limitations**: separate tables for the hashed Evidence_Payload and the unhashed Run_Metadata, hash verification status, digests and revision. A permanent Limitations link opens the five contextual limitations.
- **Shared selection** across DNA, Lens, inspector, Flow and tables. **Shortcuts**: F6 and Shift+F6 between regions (verified: topbar, DNA, explorer, lens, inspector, dock), n, p, g, l, w, b, i, o, ? and Esc. Each has a visible control. Single-key shortcuts can be turned off and are ignored in fields and with modifier keys. Selection, availability and errors are announced in polite live regions.
- Every visualization has an equivalent table. Nothing relies on hover or colour alone.

## 6. Verification actually performed

Browser: Google Chrome 158 headless, driven by `puppeteer-core` 26.0.0 from a temporary folder (no repository dependency). Scripts are in `frontend/scripts/browser-checks/`, outputs in `docs/ui-verification/`, screenshots in `docs/ui-verification/screenshots/`.

- Layout, overflow, target sizes, axe: six widths (`axe-and-layout.json`). Tab views and the drawer at 390, 768 and 1024 (`tabs-and-overflow.json`).
- Keyboard-only path and motion (`keyboard-and-motion.json`): shortcuts n, g, w, i, b, o and l; F6 cycle; Shift+F6; ignored inside a select; help dialog opens and closes with Esc and returns focus to its button; single-key shortcuts can be disabled; a DNA click updates the Lens, the inspector and the Flow; reduced motion.
- Live run end to end in the browser against a **local** Backend (`live.mjs`, screenshot `live-1440.png`): states "accepted", "11 of 22 executions finished", "Open in workspace", then the live report opens with verified live sources. Only the six approved endpoints were requested.
- Unit tests (`npm test`): Canonical_JSON cross-language vectors, hash and invariants, snapshot verification, byte-offset conversion, lane assignment, Flow transitions (all 121 outcome pairs), selection, shortcuts, state machine.

## 7. Not done or not verified

- **Optional features are not implemented**: Ghost Replay, Evidence Chain layout, Detection Matrix, read-only test-file differences. Evidence Threads, the detailed Execution Timeline and K4 to K6 stay deferred.
- **Only Chrome was tested.** Firefox and Safari were not run. No screen reader (VoiceOver, NVDA) was used, so announcements are verified only as live-region text, not as spoken.
- **No component tests with a DOM test library** (task 15.7, optional). The browser scripts above are the component-level evidence.
- The hosted Pages site and the hosted Backend have not been tested with this build. The Backend was local.
- The first rendered build was reviewed by the project owner, who withheld visual acceptance. Section 8 records the correction. The corrected build has **not** yet had a human visual review.

## 8. Visual correction after the first human review (pending re-review)

Functional behaviour was accepted. Visual acceptance was withheld. Tokens, fonts, layouts by width, shortcuts, outcome shapes and evidence semantics are unchanged. Only presentation and the markup needed for it changed. No gradient, card grid, decorative graphic or metric was added.

- **Brand and hierarchy.** The wordmark is 28px with the product label "Counterfactual Workbench" under it. The header is two rows: wordmark, evidence label and actions; then the filters, Suite switch and Backend state. The evidence label is always present. Recorded evidence has a bone-2 left bar, a live run an amber one, and the words differ.
- **Mutation DNA.** Cells are 44 by 48px with 24px glyphs (mobile 44px minimum). Groups are separated by space and the symbol is set on two lines (class, method). The glyph key and the per-requirement adequacy table sit beside the strip. The table is the same data as before, now a compact table instead of six sentences.
- **Repository Explorer.** One file per row, directory in secondary tone, role and mutant count below, selected row marked by a bar. Requirements are a list, not a three-column table, and symbols break only at `.`, `::`, `/` and `_`.
- **Ghost Lens.** The widest column. No inner scrolling: the page scrolls. Wrapped code keeps a hanging indent without cutting identifiers. Gutter marks are outcome glyphs in their own column (above the line on mobile). The selected mutant has an amber box on its operator. A selection bar states the mutant and both outcomes. The counterfactual shows original and modified lines side by side with the changed operator marked. The view no longer scrolls the page on first load.
- **Parallel Realities.** A visual two by two (original and mutated code against weak and improved suite). The equivalent table remains in the page for assistive technology. Measured phase results are collapsed by default and are laid out one test per row so node ids wrap at separators.
- **Evidence Flow.** Larger figure with column headings, nodes sized to their strand count, evenly spaced strands attached to each node, and a vertical layout on mobile whose labels wrap at underscores. The transition matrix sits beside it.
- **Tables.** Every table that can overflow is a focusable, labelled scroll region. Page overflow is 0px at all six widths.

Verified again in headless Chrome (outputs in `docs/ui-verification/`, screenshots in `docs/ui-verification/screenshots/`; the earlier build is in `screenshots/previous-design/`): axe-core 0 violations at 1440, 1280, 1024, 900, 768 and 390px; lowest rendered text contrast 5.87:1 and lowest control border 6.87:1; keyboard path, F6 cycle, reduced motion; no external requests. `live-1440.png` in `previous-design/` was taken against a local Backend on the earlier build and was not repeated.

Known limits of this correction: a single token longer than the line (`max_attempts=DEFAULT_MAX_ATTEMPTS):` at 390px) is split because the code wraps instead of scrolling. The adequacy table scrolls horizontally at 390px. Only Chrome was used. The rendered design needs the owner's visual review.

## 9. Product-led refinement (second visual pass, pending human review)

Approved by the project owner as the final presentation pass. Fallback: commit `ce6e160`. The same page, no new route, no new dependency, no external request. Engine, Backend, contracts, Report and Evidence_Hash are untouched.

- **Hero above the Workbench.** Headline "Your tests pass. Would they catch the bug?", the supporting sentence, a minimal navigation (Experiment, How it works, Limitations, GitHub), the primary call to action "Explore the experiment" (scrolls to the Workbench and moves focus there) and "How it works" (Mutate, Execute, Reveal). The question "Would your tests notice?" and "Trust evidence, not green checkmarks." stay as the Workbench's own title.
- **Measured comparison.** One block per requirement-associated generated mutant, for the weak and the improved suite, with the counts beside them. The counts, the "detected that the weak suite missed" sentence and the provenance (recorded or live, time, revision, Evidence_Hash prefix) are computed from the validated Report when the page renders. Nothing is typed in. The blocks use fill versus dashed outline, so colour is never the only cue. They appear in sequence once and the animation is disabled by `prefers-reduced-motion`.
- **Scope and wording.** The hero states that the experiment runs on one bundled synthetic fixture, shows the fixture id from the Report, and says it does not measure real-world projects. Measured facts are tagged "Recorded evidence" or "Live run". The explanation of what a surviving mutant could mean is tagged "Illustrative explanation, not measured". The controlled challenge carries "not a blind experiment" wherever it is shown.
- **Guided entry.** "Start with a mutant the weak suite missed" selects the first mutant that the weak suite did not detect and the improved suite did (found from the Report, not named in code) and scrolls to the Lens. The Selected counterfactual panel beside Mutation DNA shows the change and both outcomes in the first desktop viewport.
- **Trace.** Under the code, "From requirement to detecting test" connects the requirement text (from the verified manifest), the code change, the measured outcomes and the exact failing test ids from the Report.
- **Workbench.** Tonal surfaces with space between them instead of boxes. Borders remain only on controls. Mutation DNA has a thread between the weak and improved cell of each mutant (solid when the outcome class changed, dotted when it did not). Ghost Lens opens on the lines around the selected mutation, with the rest of the file one click away. Parallel Realities has four visibly different states. Evidence Flow dims other strands while one is hovered. File and action icons are inline SVG. The mobile bottom navigation has icons.
- **Backend unavailable.** The page, the hero and every recorded result work without the Backend, and the toolbar says so.

Verification for this pass (headless Chrome, the files in `docs/ui-verification/`): axe-core 0 violations at 1440, 1280, 1024, 900, 768 and 390px; page overflow 0 on every width and tab; lowest rendered text contrast 5.87:1 and lowest control border 6.87:1; keyboard path, F6 cycle, reduced motion and focus ring unchanged; 0 external requests; 39 of 39 frontend tests; TypeScript check, production build and bundled-evidence verification pass.

Limits: only Chrome was tested and no screen reader was used. The hero headline and the two tag labels were not part of the approved wording set before this pass and need the owner's confirmation. The first-viewport result depends on the viewport. At 1440 by 900 the DNA strip and the counterfactual panel are visible and the Lens starts below the fold. Hosted Pages and Backend were not tested with this build.

## 10. Release correction (owner-approved design, no redesign)

After the owner approved the product-led design (`bef6d8d`), one defect was fixed. At 390px the Backend status wrapped word by word in a 12px column because stale grid-area names on the toolbar groups made the grid place them in three tracks. On narrow screens the toolbar groups are now full-width rows and the status message uses the full width (`screenshots/toolbar-390.png`). Disclosure toggles are 44px tall on mobile. The file drawer (320px, closes with its button and with Esc) and the bottom navigation (56px, sticky, with scroll padding) were checked at 390px and do not hide the content they overlay (`screenshots/mobile-drawer-390.png`, `screenshots/mobile-bottom-390.png`). The 24px code-gutter mark buttons and the `Show N earlier lines` rows are the remaining controls under 44px on mobile, as before.
