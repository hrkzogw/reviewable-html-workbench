# visual-html-renderer (English)

English counterpart of the Japanese sections in `../SKILL.md`. The two say the same thing; when they differ, `SKILL.md` wins. Read this only if you cannot work from the Japanese sections. Section names quoted here refer to this file, and `SKILL.md` keeps the block type table, the CLI commands and the sample code.

## Role

Use this skill as the shared renderer for HTML-output workflows. It replaces one-off HTML generation logic with a fixed flow: understand the requested content, design the document model, run the shared CLI, validate the bundle, and return a preview URL. Heavy implementation stays in `scripts/html_review_workbench/`; this skill owns input handling, workflow order, gates, and verification.

Do not use this skill for plan review or plan previews (follow the environment's default plan-review route). Use `plan-preview` only when the user asks for it by name; this skill is only for final HTML artifacts, reports, and reviewable document bundles.

## Basic Workflow

0. If the request is a plan review or plan preview, do not use this skill. Use `plan-preview` only when the user names it.
1. Check the document model and rendering options.
2. If no `document-model.json` is provided, inspect the user's content or the latest artifact and design the HTML structure yourself.
3. Create the final `document-model.json` directly using the renderer-supported block types.
4. Use `build-model` only as a source-capture draft when temporary input storage is needed; never pass that draft straight to `render`.
5. Read back the model before rendering and confirm that raw or unsupported content was not dumped into the model.
6. If image blocks request generation, generate them through the environment's image-generation route and attach them with `attach-image`.
7. Run `check-model`, then `render`, then `validate`, then `preview`.
7a. **Cold read (once, before the document is first shown)**: export the rendered bundle with `export-pdf` to a neutrally named temporary directory outside the bundle, give only that PDF to a fresh subagent with no conversation context (never an external model), and ask four questions: what the document is and what the reader is asked to do (two sentences); which terms or symbols were not understandable without explanation; which paragraphs or boxes the reader would skip and why; which figure or table numbers/names disagree with or are missing from the text. Save the reader's full answer to `annotations/cold-read-1.txt`, fix the problems in the model, and re-run `check-model` → `render` → `validate`. Skip this step for re-renders after review comments, for plan previews, and when Chrome is unavailable (say so in the final response).
8. For user-facing artifacts, use `preview --mode local` (127.0.0.1) by default and include the returned `url` and `stop_command` in the final response. If the environment reports a relayed URL (such as a tailnet URL), give the user only that URL and leave out the `127.0.0.1` one. Use `--mode auto` / `tailscale` (tailnet exposure) only when the user explicitly asks to view from another device.
9. Start `watch-comments` immediately after preview startup so browser comments can be detected.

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

## HTML Information Design Rules

Treat HTML output as information design for the final bundle, not as text conversion. Identify the audience, purpose, comparison axes, chronology, dependencies, steps, decisions, assumptions, and unresolved issues before writing the model. Use tables for comparisons, ordered lists for procedures, lists for parallel items, callouts for decisions or cautions, diagrams for flows and dependencies, images for useful visual explanations, and code blocks for commands or logs. Even when the input is Markdown or a list, restructure it into readable HTML blocks instead of mechanically converting the symbols.

## When No Input Model Is Provided

Natural requests that carry review-iteration intent, such as `make this a reviewable HTML document`, should still trigger this skill even without a `document-model.json`. Requests for generic HTML output without a review loop should not. Use the explicitly named file, pasted content, or latest artifact as the HTML source. Ask only when the target cannot be identified. If the target is clear, proceed into HTML information design and create `<output-root>/tmp/<purpose>/document-model.json` or `<output-root>/<YYYY-MM-DD>_<name>/document-model.json` directly (the output root is the operator-configured persistent directory outside this repository).

## Pre-render Self Review

Before calling `render`, read the model back and confirm the heading hierarchy, introductory paragraphs, supported block types, table semantics, ordered steps, callouts, diagram sources, attached images, and absence of raw unstructured dumps. Do not render until requested images have been attached and unsupported block types have been removed.

## CLI Usage

Call only the shared CLI. Resolve the renderer repo root from this `SKILL.md`: two levels above `skills/visual-html-renderer/SKILL.md`. Run every `python3 -m scripts.html_review_workbench.cli ...` command from that repo root. If the current workspace does not contain `scripts/html_review_workbench/cli.py`, move to the renderer repo root instead of creating fallback HTML. Outputs are exempt from this rule: pass `--output` and `--root` as absolute paths under the operator-configured persistent output root outside this repository, and never write outputs inside the renderer repo root or a plugin cache. Use `--mode off` only for explicit no-preview requests or tests; user-facing artifacts should default to `--mode local`, with `auto`/`tailscale` reserved for explicit cross-device viewing requests.

## Preview URL and Lifecycle

When `preview` returns `status: running`, include the `url` in the final response (only the relayed URL when one was reported); a file path alone is not completion. If preview is off or failed, state the reason and retry with the same mode when appropriate. Do not pass `--owner-pid` by default; the preview server stops after 2 hours without access (override with `--idle-timeout`). Use the returned `stop_command` only when manual cleanup is needed.

## Real Scenario Verification

Passing unit tests and receiving valid CLI JSON are prerequisites, not real scenario verification. When the user asks for an operational check, create a real `document-model.json`, run `render` -> `validate` -> `preview`, provide the preview URL, and have the user confirm the rendered HTML in the browser. Verification is complete only after the browser-visible result is accepted.

Final responses must include: HTML design choices, generated `index.html` and `renderer-manifest.json` paths, validation result, preview URL/bind/PID/`stop_command`, and any unperformed verification layers with reasons.

## Guards

The renderer does not invent content decisions. Diagrams only support the provided structure. Do not open the browser automatically; return the URL. Never bind Preview Runtime to `0.0.0.0`. Any external posting, upload, or service transmission requires the appropriate approval gate.
