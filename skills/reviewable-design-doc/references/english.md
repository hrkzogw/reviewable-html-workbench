# reviewable-design-doc (English)

English counterpart of the Japanese sections in `../SKILL.md`. The two say the same thing; when they differ, `SKILL.md` wins. Read this only if you cannot work from the Japanese sections. Section names quoted here refer to this file, and `SKILL.md` keeps the CLI commands and the sample code.

## Role

Create a design document that can be reviewed in the browser. This skill owns design structure, review intent, comment ingestion, and comment-thread replies. Final HTML rendering is delegated to `visual-html-renderer`. After review, read `annotations/comments.json`, apply clear resolved feedback, and write clarification replies back into the same HTML comment thread with `add-reply`.

## Basic Workflow

1. Clarify the design target, audience, review purpose, and completion criteria.
2. Split the material into requirements, constraints, architecture, alternatives, decisions, unresolved issues, and review points.
3. Create `document-model.json` from the start; do not create a `.md` draft as the design body.
4. Choose renderer-supported HTML blocks for each design unit.
5. Generate requested images through the environment's image-generation route and attach them before rendering.
6. Run `check-model`, `render`, and `validate`. Once, before the document is first shown, do the cold read described in step 7a of `../../visual-html-renderer/references/english.md`; skip it when re-rendering after comments. Then run `preview`. If the environment reports a relayed URL (such as a tailnet URL), give the user only that URL and leave out the `127.0.0.1` one.
7. Start `watch-comments` after preview startup.
8. When the user adds comments, ingest them, reply in the HTML thread to every thread listed in `needs_agent_review_threads`, and apply resolved feedback only after gates allow it.

<!-- BEGIN SHARED: html-style-classes -->
## Style Classes Available in html Blocks

The bundled `style.css` ships ready-to-use presentation classes for `html` blocks. When the content contains comparisons, ratings, recommendations, or decisions, do not stop at bare `<table>` / `<p>`: use `table-wrap` + `table-cap` (numbered table captions), `axis-sub` (header sub-labels), `rate good|mid|low r1..r5` with five `pip` elements (dot ratings), `tag-yes` / `tag-no` / `tag-cell-note` (availability cells), `num` (tabular figures), `reco` + `reco-tag` (recommendation panel), `decision-panel` (decision box), `language-*` on `<pre><code>` for automatic syntax highlighting via bundled highlight.js (default for new docs; keep `tok-k` / `tok-f` / `tok-s` / `tok-c` / `tok-n` only for compatibility with manually colored spans), `pre.diff` with `.add` / `.del` / `.ctx` for code diffs (explain the change in prose first, then show only the needed fragment), and `dl.glossary` for term definitions at the top of the document. Automatic highlighting skips `pre.diff`, `.nohighlight`, and any `code` that already has `tok-*` descendants. Reference numbered tables from body text as "表 1" / "Table 1". These work by class alone; do not re-implement the same look with inline `style` attributes. Do not emphasize a paragraph by making its type larger — if a paragraph deserves emphasis it is a recommendation, a decision, or a warning, so use `reco`, `decision-panel`, or a `callout` block instead. The document-level intro is `metadata.deck`; do not add an intro paragraph to each `heading_level: 3` section. Each `heading_level: 2` chapter still opens with an intro paragraph.

For comparisons with three or more axes, use `<table class="cmp">` inside `table-scroll`: the header row stays sticky while scrolling, `axis` on the first column keeps the comparison axis pinned during horizontal scroll, and `pick` on a `<col>`, `th`, or `td` tints the recommended option's column green. Keep plain `<table>` for narrow two-column comparisons — the sticky behavior and 720px minimum width get in the way there.
<!-- END SHARED: html-style-classes -->

<!-- BEGIN SHARED: html-design-guidance -->
## Design Quality Guidance

When unsure about visual choices, follow four rules; explicit user direction always wins. (1) Avoid stereotypical AI-generated looks — cream (#F4F1EA) with serif display and terracotta accent, near-black with a lone acid-green pop, emoji as section markers, centering everything, uniformly large border radii, accent bars on rounded cards. (2) Structural devices must encode facts: numbered markers (01/02/03) only when the content truly is a sequence; rules, eyebrows, and labels only when they mark real divisions. (3) Documents are read, dashboards are scanned: put summaries before detail and encode state in form (rating dots, tag colors, callout stripes), not numbers alone. (4) Create spacing with `gap` in flex/grid rather than stacked per-element margins, and give wide tables/code/diagrams their own `overflow-x: auto` container (`table-scroll` for tables) so the page body never scrolls sideways.

Diagram and procedure guidance: (a) Prefer citing an original figure with attribution over redrawing it. (b) Do not use arrow characters or emoji as diagram symbols — use a Mermaid diagram block or inline SVG when a figure is needed. (c) Do not turn a simple linear procedure into a flowchart; use a numbered list. (d) Do not use Mermaid `mindmap`: it mis-measures CJK labels so text overflows and overlaps its node boxes (observed 2026-08-06); express radial groupings as a `flowchart` with a central node and branches. (e) In inline SVG, draw text and strokes that sit directly on the page (axis labels, row/column headings, legend captions, rules) with `fill="currentColor"` / `stroke="currentColor"` instead of hard-coded colors such as `#333`, which are legible only in the light theme and disappear against the dark theme's paper; fills of shapes and the text placed on top of those fills may keep fixed colors as long as both themes can read them.

Print and PDF: browser print (`@media print`) hides chrome (topbar, toc, comment rail) and unwraps horizontal-scroll tables/code so content is preserved. Produce a PDF for the user with `export-pdf` only when they explicitly ask (the temporary PDF for a cold read is outside this rule) (`python3 -m scripts.html_review_workbench.cli export-pdf --root <output-dir>`); preview URLs remain the default. Headless Chrome is required; missing Chrome returns an error JSON (no external service fallback).
<!-- END SHARED: html-design-guidance -->

<!-- BEGIN SHARED: html-interactive-controls -->
## Interactive Controls (Try Values, Return the Result to the Session)

For documents where the reader decides by manipulating rather than only reading, write controls directly into an `html` block: sliders for trying values, toggles, reorderable cards.

Inline `<script>` and inline event handlers are allowed inside `html` blocks. Loading from an external host is rejected by `check-model` — both `<script src="…">` and `<link rel="stylesheet" href="https://…">` — so the bundle stays self-contained. Use the `diagram` block when you need diagram rendering.

To persist what the reader manipulated, use the bundled `RHWState`. With a preview server it saves through `PUT /annotations/state/<name>.json` so state is shared across devices; without one (published standalone, opened via `file://`) it falls back to localStorage, and to memory when neither is available. The interaction never breaks.

```html
<label>duration <input type="range" id="dur" min="0" max="2000" value="300"></label>
<output id="durOut">300</output>ms
<script>
  (async function () {
    var dur = document.getElementById("dur");
    var out = document.getElementById("durOut");
    var saved = await window.RHWState.load("tuning");
    if (saved && saved.duration) { dur.value = saved.duration; out.textContent = saved.duration; }
    dur.addEventListener("input", function () {
      out.textContent = dur.value;
      window.RHWState.save("tuning", { duration: dur.value }, { debounce: 300 });
    });
  })();
</script>
```

`<name>` accepts alphanumerics, hyphens, and underscores (64 chars max). Saved state is readable by the agent at `annotations/state/<name>.json` — that is the path by which a decision made in the browser returns to the session. Use distinct names per purpose (`tuning`, `priority-order`). For continuously moving controls (sliders, text inputs) pass `{ debounce: 300 }`: local storage is written on every call, while the server write is coalesced into one after input stops. Omit `debounce` for one-shot interactions (buttons, `dragend`, checkboxes). While a debounced write is waiting, `save()` resolves with `saved: "superseded"` — treat that as "saving" in any status display; only the final call reports the real result.

Add controls only when the reader needs to try values, decide an order, or narrow options; leave them out of read-only documents. If the agent must receive the outcome, `RHWState.save()` is required — otherwise the result stays on screen and disappears. Verify interactive documents through `preview` over the server, since opening via `file://` exercises the fallback path instead.
<!-- END SHARED: html-interactive-controls -->

<!-- BEGIN SHARED: mermaid-kinds -->
## Mermaid Kinds and Minimal Samples

Use Mermaid source supported by mermaid.js v11. The bundled `mermaid.min.js` renders diagram blocks into SVG in the browser, and rendered Mermaid diagrams can be opened from the zoom button for full-screen pan / zoom inspection. Common kinds include `flowchart` / `graph`, `sequenceDiagram`, `stateDiagram-v2`, `classDiagram`, `erDiagram`, `gantt`, `journey`, `timeline`, `mindmap` (avoid: see diagram guidance), `pie`, `gitGraph`, `requirementDiagram`, `quadrantChart`, `sankey`, `xychart-beta`, `architecture-beta`, `block-beta`, `packet-beta`, `kanban`, `radar`, `treemap`, and `zenuml`. If syntax is uncertain, check the Mermaid docs. The schema `diagram_kind` is a display grouping label and does not need to match Mermaid's internal kind name.
<!-- END SHARED: mermaid-kinds -->

## Design Document Model Rules

This skill does not convert a `.md` draft into HTML. It designs a reviewable HTML bundle from the beginning. Store new models under `<output-root>/tmp/<purpose>/document-model.json` or `<output-root>/<YYYY-MM-DD>_<name>/document-model.json`, where the output root is the operator-configured persistent directory outside this repository (never inside the renderer repo root or a plugin cache). If temporary natural-language input must be saved, use plain text filenames such as `source.txt`, `input.txt`, or `source-content.txt`. Use `heading_level: 2` for major sections and `heading_level: 3` for detailed subsections. Never put chapter numbers in `title`: the renderer numbers headings automatically from `heading_level` and block order, so `"3. Comparing alternatives"` ends up doubled in both the body and the table of contents. Represent comparisons with tables, steps with ordered lists, parallel items with lists, commands and logs with code blocks, flows and dependencies with diagrams, and decisions or cautions with callouts.

## Handling Review Comments

Start this workflow when the user says comments were added or asks to `ingest review comments`, `process review comments`, `reply to review comments`, or `apply resolved comments`. Always run `ingest-review` to write review-cycle state only, inspect each comment's `comment`, `selected_text` and full `replies`, write substantive answers with `add-reply` for every thread in `needs_agent_review_threads`, and apply resolved feedback only when the review gates allow it. Do not answer only in chat; the durable answer belongs in the HTML comment thread.

## Automatic Comment Reply and Resolution Gate

After preview startup, monitor browser comment events with `watch-comments`. Each event line carries a `gate` object; `gate.needs_agent_review_threads` lists the threads that are waiting for your reply. On each `comment_updated` event, read those threads in full (including user replies posted after your own), run `ingest-review`, and write same-thread replies with `add-reply`. Threads in `rework_ids` were reopened after an applied record: read their previous entry in `annotations/applied.json`, say in the reply what the previous reading missed, propose a clearly bigger change than last time, and when recording it set `previous_cycle` to that earlier cycle number. When `rework_counts` is 2 or more, the same point keeps coming back: also save it as a preference for this kind of document in the environment's memory, if any, and read it before writing the next one. The gate is `blocked` while any thread has status `needs_agent_review`; `gate: open` only means design edits are allowed, never that there is nothing addressed to you. Before applying any document changes, run `check-gates`, take the threads listed as `pending` by `check-applied`, apply them to the document model, re-render, record a one-line reading and outcome for every one of them (plus any unrequested changes, `[]` when none) with `record-applied`, confirm `check-applied` exits 0, and only then use `notify-update` so the browser shows an update notice without forcing an automatic reload.

## CLI Usage

Use the same shared CLI as `visual-html-renderer`. Resolve the renderer repo root from this `SKILL.md`: two levels above `skills/reviewable-design-doc/SKILL.md`. Run every `python3 -m scripts.html_review_workbench.cli ...` command from that repo root. If the current workspace does not contain `scripts/html_review_workbench/cli.py`, move to the renderer repo root instead of creating fallback HTML. Use `ingest-review`, `add-reply`, `check-gates`, `record-applied`, `check-applied`, `watch-comments`, and `notify-update` for review cycles.

## Real Scenario Verification

Passing unit tests and receiving valid CLI JSON are prerequisites, not real scenario verification. For an operational check, the user must add a browser comment, the agent must ingest it, read `comment` and `selected_text`, write the actual answer with `add-reply`, and the user must confirm in the browser that both the reply text and display are correct.

## Guards

Separate unresolved design ideas from confirmed decisions. Keep review comments enabled. Answer review comments as in "Handling Review Comments" above, with `add-reply`. Do not duplicate low-level HTML implementation inside this skill.

IMPORTANT: Never edit `comments.json` directly with the Edit tool or any file-writing tool. All comment mutations must go through the `add-reply` CLI, which enforces schema validation and prevents malformed data from being written.

The following actions are explicitly prohibited. Violations cause data corruption or review process breakdown.

1. Editing `comments.json` directly with Edit/Write tools. Use `add-reply` CLI only.
2. Modifying `document-model.json` while `check-gates` returns `blocked`.
3. Starting design changes when `ingest-review` output contains `"gate": {"gate": "blocked", ...}`.
4. Ignoring `render` stderr warnings and proceeding to the next step.
5. Concluding "nothing is addressed to me" from `gate: open` without reading the comments. Reply obligations are decided by `needs_agent_review_threads`.
