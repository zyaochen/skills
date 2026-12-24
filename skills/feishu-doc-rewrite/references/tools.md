# Scripts reference

Scripts for rewriting Feishu docs in place: snapshots, drift checks, a safe rebuild that never uses
`overwrite`, a delivery gate, and an AI-tone linter. They wrap `lark-cli` and
`writing-style-optimizer/scripts/check_draft.py`; nothing here talks to Feishu except through `lark-cli --as user`.

Core safeguards enforced by these scripts: detect online edits before writing, reject unquoted multi-flag
`$VAR` on zsh, require inline body links for cited docs, block template prose, and isolate per-task search
sources from shared `/tmp` caches.

## Quickstart

```bash
T=~/.claude/skills/feishu-doc-rewrite/scripts
python3 $T/new_task.py my-doc --doc https://example.larkoffice.com/docx/XXXX   # dir + TASK.md + first snapshot
cd my-doc
# ... write build_draft.py -> draft.xml, fig/*.json -> figure.py build ...
python3 $T/doc_gate.py . draft.xml --genre share --figures fig/ --baseline snap/orig_r*.xml
python3 $T/doc_drift.py .                       # 0 = nobody edited since the last snapshot
python3 $T/doc_rebuild.py . draft.xml            # dry-run: chunks, kept / dropped resources
python3 $T/doc_rebuild.py . draft.xml --yes      # write
```

## Scripts

| Script | What it does | Exit codes |
|---|---|---|
| `new_task.py <slug> --doc URL [--genre share] [--audience partner] [--root DIR] [--ref URL ...] [--from PARENT] [--no-fetch]` | Creates `<root>/<slug>/` (root: `--root`, `$DOC_TASK_ROOT`, or cwd) with `TASK.md`, `.docstate.json`, `ref/SOURCES.json`, `snap/ ref/ fig/out/ preview/`, and an `orig` snapshot. `--audience` (`exec`\|`partner`\|`expert`) records the disclosure tier in `TASK.md` and `.docstate.json`; `--ref` registers user-given references as approved; `--from` inherits an upstream task's sources | 0; refuses if the dir already has state or `--from` has no registry |
| `sources.py add\|approve\|revoke\|inherit\|adopt\|list` | Per-task source registry (`ref/SOURCES.json`). `add --origin user` → approved in `ref/`; `--origin search` → candidate in `ref/candidates/`; `approve` moves it to `ref/`; `revoke --reason` deletes the text and blocks it for good; `inherit --from` copies approved sources (as derived) and revocations; `adopt` registers an existing draft's links as candidates; `list --paths` prints the files a sub-agent may read | 0; exits non-zero on revoked / unknown tokens |
| `doc_snapshot.py <task> [--doc URL] [--tag X]` | Fetches with block ids into `snap/<tag>_r<rev>.xml` and makes it the drift baseline | 0 |
| `doc_drift.py <task> [--save]` | Compares online text against the baseline and prints the diff | 0 unchanged, 1 drift, 2 no baseline |
| `doc_rebuild.py <task> <draft.xml> [--yes] [--accept-drift] [--allow-drop] [--max-chars N]` | Replaces the body: append chunks → move old whiteboards / images onto `@@RES:token@@` placeholders → verify → delete the old range → update the title → snapshot | 0 ok / dry-run, 1 refused |
| `doc_patch.py <task> <draft.xml> [--yes] [--accept-drift] [--allow-delete]` | Block-level apply for polish passes: draft keeps online block ids; changed blocks → `block_replace`, id-less blocks → `block_insert_after`, missing ids → `block_delete` (opt-in). Unchanged blocks, comments and boards stay untouched | 0 ok / dry-run, 1 refused |
| `doc_gate.py <task> <draft> --genre G [--audience exec\|partner\|expert] [--figures fig/] [--baseline X.xml]` | `check_draft.py --skim` (forwarding `--audience` from CLI or `.docstate.json`, and auto-downgrading baseline-absent honest lists to `LOW`) plus `ai_tone.py` plus XML checks (**hard HIGH/MED**: `<pre>` without `<code>`, literal `&lt;br/&gt;`, `seq="auto"` combined with manual numbering, `<li>` nested in headings; **soft LOW**: body `<h1>`, multi-H2 docs missing `seq="auto"`, inline `<code>` on non-code values, table `<col width>` missing or outside ~820px/1020px band, plain `@姓名` / `tNNNN` task IDs) plus source checks (Feishu links and doc cites must be approved in `ref/SOURCES.json`: unknown / candidate → MED, revoked here or upstream → HIGH; `#NN` case ids not found in approved text or `snap/orig_*` → LOW; unregistered files in `ref/` → LOW); applies `.docgate_waivers`. Refuses to run when `--figures` is not a dir under the task. `CHECK_DRAFT` overrides the check_draft.py path | 0 only if no unwaived HIGH/MED |
| `ai_tone.py <draft> [--fail-on med\|low]` | Template prose and missing links | 1 when findings reach `--fail-on` |
| `hooks/guard_lark.py` | PreToolUse hook: blocks `docs +update --command overwrite`, multi-flag `$VAR` used unquoted on a `lark-cli` line, and `docs +fetch` / `+search` output written into `/tmp` or `$TMPDIR` (stderr `2>` is fine) | 2 blocks, 0 allows |

## Which writer to use

- Polish / add figures / edit sections in place → `doc_patch.py` (build the draft from `snap/*.xml` by editing blocks by id, e.g. a `build_*.py` with `setp(id, …)` / `after(id, fig)` helpers).
- Restructure the whole doc (reorder chapters, new skeleton) → `doc_rebuild.py`.

## Draft conventions for `doc_rebuild.py`

- The draft is DocxXML with a `<title>`; build it with a script so it can be regenerated after merging author edits.
- To keep an existing whiteboard write `<whiteboard token="TOKEN"></whiteboard>`; an existing image: `<img src="TOKEN"/>`.
  Each may appear once (a block can only move once).
- New figures go inline as `<whiteboard type="svg">…</whiteboard>` (`figure.py wrap`).
- Old resources the draft does not reference are deleted only with `--allow-drop`.
- The rebuild aborts if the online revision moved since `last_seen_revision`; run `doc_drift.py`, merge, re-snapshot.
- Rollback: the script prints the pre-write revision; use `lark-cli docs +history-revert`.

## Waivers

`<task>/.docgate_waivers`, one per line, `regex | reason`. Use for findings that contradict a deliberate author
choice (e.g. a custom legacy template). Note that when `--baseline` is passed and the original doc already lacked an
honest list, `check_draft.py` auto-downgrades `No honest list` to `LOW` so no waiver is needed. Waived findings still
print with the reason; list them in the delivery note.

## What `ai_tone.py` flags

MED: any 回到主线 / 所以第X幕要回答; 第X幕 labels; three or more 局面/决定/没走的路/结果/主张/边界/一句话
labels; meta narration; 《title》 never inside a link; reference-section URLs that never appear in the body.
LOW: two or more 不是…而是, stock connectives, jargon (赋能/抓手/打通…), hype (超越/业界领先…), 「」 > 3 per 1000 chars, bold > 0.35 per paragraph.
Style rules skip the back matter (参考文档 / 延伸阅读 / 修订记录 headings).

## Limits

- Regex and counts only. A clean result does not mean the prose is good; it means the known tells are gone.
- `doc_drift.py` diffs plain text; whiteboard content changes are invisible (fetch returns empty boards).
- `doc_rebuild.py` handles top-level whiteboards and images. Files, sheets, and other embedded blocks are not
  carried over; check the dry-run counts if the doc has them.
- Python 3.9, stdlib only.

