# Feishu Rendering — safe write and known gotchas

Read and write Feishu docs through `lark-cli docs ...` **as a low-level XML
transport only**. When creating or editing a doc authored under
`writing-style-optimizer`:

- Create an empty doc (`lark-cli docs +create --title ...`) or import your
  finished DocxXML verbatim (`lark-cli docs +create --doc-format xml`), then
  apply edits block by block (`lark-cli docs +update`).
- Do not let external formatting workflows impose fixed rich-block density
  quotas, mandatory opening `<callout>` / inter-section `<hr/>`, or multi-agent
  section rewrites that fragment the spine into `<table>` / `<grid>` /
  `<callout>` shells.

This file covers what bit us while writing and rewriting whole docs in place.

## Table of Contents

- [Safe-write workflow (rewriting a live doc)](#safe-write-workflow-rewriting-a-live-doc)
- [Whiteboard gotchas](#whiteboard-gotchas)
- [Layout conventions](#layout-conventions)

## Safe-write workflow (rewriting a live doc)

1. **Snapshot first.** `+fetch --detail with-ids` → save the XML locally, and
   download embedded images and whiteboards (`+media-download`,
   `whiteboard +query --output_as image`). Keep this copy until the user accepts.
   On a later round, fetch again and diff against the copy you wrote last time:
   edits made online by the author or anyone else are the author's intent. Carry
   them into your source, keep deleted content deleted, do not reorder what
   someone else moved, and confirm strikethrough text or unresolved comment
   threads before promoting them into body conclusions.
2. **Build the new body in parts** (for example, one file per 2–3 chapters), so a
   bad chunk can be fixed and re-sent on its own.
3. **Test risky blocks in a scratch doc** (new SVG or mermaid whiteboards). Delete
   the scratch doc afterwards with `drive +delete --type docx --yes`.
4. **Write block by block**: replace, insert, or delete the blocks that change,
   by block id. For a whole-doc rebuild, append the new body after the old one
   with a placeholder paragraph where each kept whiteboard goes, move the old
   whiteboard after its placeholder (`block_move_after`), delete the placeholder,
   check the new body, then delete the old range by its start and end block ids.
   Do not overwrite the doc: it replaces the body wholesale, so edits made online
   since your snapshot are lost and kept whiteboards have to be redrawn.
5. **Post-write readback and snapshot verification**: immediately after writing,
   re-fetch the live doc via `lark-cli docs +fetch --as user --doc <url> --detail with-ids`
   and run `check_draft.py new.xml --baseline orig.xml`:
   - headings keep `<h2 seq="auto">` (no manual double numbering, no `<li>` inside headings);
   - table `<col width>` values match ~820px default width without cramped tall rows;
   - `@doc` (`<cite type="doc"/>`), `@user` (`<cite type="user"/>`), and `<task/>` blocks
     mounted cleanly with no rendering warnings;
   - counts of headings, whiteboards, tables, and images have no unexpected drops,
     every original link is present, and no leftover placeholders (`[need a real figure here]`,
     `TODO`, `TBD`, `示意` without a figure) or literal `&lt;br/&gt;` remain;
   - export each whiteboard (`whiteboard +export --output-type preview`) to `.jpg`
     and inspect it visually for overlap, clipping, or excess whitespace.
6. **Rollback path.** If needed, use `+history-revert`. Tell the user it exists.

CLI hygiene: always pass `--as user`, and set `LARKSUITE_CLI_NO_UPDATE_NOTIFIER=1
LARKSUITE_CLI_NO_SKILLS_NOTIFIER=1`. Keep `@file` drafts inside the current task
directory (pass a relative `@./...` path from cwd); avoid caching fetched docs
or drafts in `/tmp` where unrelated tasks can pick them up.

## Whiteboard gotchas

| Symptom | Cause / status | Workaround |
|---|---|---|
| SVG text renders black regardless of `fill` | Unresolved platform behaviour | Keep text dark. Carry colour on shapes: stripes, swatches, tinted bands |
| Gradients / `filter` / `mask` / `clipPath` / `<marker>` break | Not supported in Feishu whiteboard SVG | Use solid fills and hand-drawn triangle polygons |
| Whole SVG falls back to plain black | Malformed SVG (an unclosed `<g>`) | Validate the XML before upload |
| Labels overflow their boxes | No text measurement | Estimate width (CJK ≈ 1.06–1.2em, Latin ≈ 0.6–0.7em) and centre with `text-anchor="middle"` |
| Mermaid fails to render | Parentheses in labels; raw `>` or `"` | Drop the parentheses; escape `&gt;` / `&quot;` |
| Exported preview "file not found" | The export is written asynchronously | Retry the read after a moment |
| Overwritten whiteboard looks clipped or stale in Feishu | Client container height & viewport lag after overwrite | **Remind the user to refresh the Feishu page** after overwriting; **never overwrite again once the user has manually adjusted the board** |

## Layout conventions

- **Headings and native auto-numbering**: start body headings at `<h2>` (`<title>`
  is reserved for the doc title) and keep Feishu's native blue auto-numbering
  (`<h2 seq="auto">标题</h2>`). Never combine `seq="auto"` with manual leading
  numbers (`1.` / `一、`), never nest `<li>` inside headings, avoid colloquial
  questions or stacked `"A 与 B"` templates in major headings, and avoid blunt
  phrases like `"请某人拍板"` as section titles.
- **Content width (~820px default, ~1020px wide; older layouts ~720px).**
  Allocate table `<col width="..."/>` by content weight (for example, label 140 /
  claim 420 / source 260 = 820px): narrow short columns (name, status, owner) and
  give width to long paths, detailed changes, screenshot notes, or `<task/>`
  columns so no single cramped column inflates row height.
- **Restrain inline `<code>`**: use `<code>...</code>` only for real field names,
  API paths, file paths, code identifiers, and CLI commands/flags. Write currency
  amounts, token counts, model names, product/tool names, and status labels in
  plain text or **bold**.
- **Emphasis and color**: use **bold** for numbers and verdicts; keep semantic
  text/highlight colors consistent across the same page (same meaning = same color).
- **Native doc, task, and member references**:
  - Cite whole Feishu docs inline with `<cite type="doc" doc-id="TARGET_TOKEN"/>`
    (for wiki URLs, extract the token after `/wiki/` and add `file-type="wiki"`).
    Summarize approver, verdict, and link in place rather than replaying chat logs.
    When a parent doc already embeds a sub-document catalog, do not repeat an
    "关联文档" list at the bottom of the parent or child docs.
  - Mount existing Feishu tasks directly with `<task task-id="TASK_GUID"/>` (also
    supported inside table cells) instead of `t`-prefixed IDs or plain titles.
  - Mention collaborators with real `<cite type="user" user-id="ou_xxx"/>` instead
    of plain-text names.
- Always wrap code blocks inside `<code>` — `<pre lang="..." caption="..."><code>a<br/>b</code></pre>` —
  with `<br/>` for line breaks. Omitting `<code>` causes Feishu to store `<br/>`
  as literal `&lt;br/&gt;`.
- Use grid or column layouts for side-by-side comparisons of two figures. Don't use
  them for text.
