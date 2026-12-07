# Extract records from source papers

Install [the Marker MCP server](../marker_pdfs/) and register it with the agent that will coordinate extraction. The [publication inventories](../data/publications/) identify the source papers. Supply the PDFs locally in numbered folders, for example `papers/1/article.pdf`.

## Document conversion

From the repository root, set the input and output locations and install the conversion environment.

```bash
export PDF_BASE_DIR="$PWD/papers"
export OUTPUT_BASE_DIR="$PWD/build/parsed"
uv sync --project marker_pdfs
export MARKER_CHUNK_CONVERT_BIN="$PWD/marker_pdfs/.venv/bin/marker_chunk_convert"
```

Register the stdio server from the repository root. For Claude Code:

```bash
claude mcp add --transport stdio --scope project \
  --env PDF_BASE_DIR="$PDF_BASE_DIR" --env OUTPUT_BASE_DIR="$OUTPUT_BASE_DIR" \
  --env MARKER_CHUNK_CONVERT_BIN="$MARKER_CHUNK_CONVERT_BIN" \
  marker-pdfs -- "$PWD/marker_pdfs/.venv/bin/python" "$PWD/marker_pdfs/main.py"
```

For Codex:

```bash
codex mcp add marker-pdfs \
  --env PDF_BASE_DIR="$PDF_BASE_DIR" --env OUTPUT_BASE_DIR="$OUTPUT_BASE_DIR" \
  --env MARKER_CHUNK_CONVERT_BIN="$MARKER_CHUNK_CONVERT_BIN" \
  -- "$PWD/marker_pdfs/.venv/bin/python" "$PWD/marker_pdfs/main.py"
```

In the agent session, ask for `convert_all_pdfs_to_markdown` to process the collection, or `convert_pdfs_to_markdown` with selected folder numbers. Each output folder contains Markdown, extracted figures and a conversion log. For document-level extraction, assign each worker its document and domain schema, then aggregate the returned JSON records into a CSV. The [study index](../studies/) links to the actual study protocols and scoring code.

## Subagents In Claude Code

Claude Code supports built-in and custom subagents. Custom subagents are Markdown files with YAML frontmatter plus a system prompt body.

Recommended setup:

```text
.claude/agents/doc-writer.md
.claude/agents/csv-writer.md
```

Project-scoped agents live in `.claude/agents/`. User-scoped agents live in `~/.claude/agents/`.

Minimal `doc-writer` example:

```markdown
---
name: doc-writer
description: Extracts structured material data from one parsed paper folder.
tools: Read, Grep, Glob, Write
model: inherit
---

Read every markdown and image file in the assigned paper folder together.
Extract only material data supported by the source files.
Write one inference.txt file containing valid JSON in the requested schema.
Return a short summary of extracted rows and any uncertain fields.
```

Minimal `csv-writer` example:

```markdown
---
name: csv-writer
description: Consolidates material JSON inference files into a clean CSV.
tools: Read, Grep, Glob, Write
model: inherit
---

Read every inference.txt file requested by the main agent.
Validate JSON structure, normalize units where instructed, preserve nulls for missing data, and write one CSV with the requested column order.
Do not call PDF conversion MCP tools during CSV aggregation.
```

Use `/agents` in Claude Code to create, edit, inspect, and manage these subagents. You can invoke them naturally:

```text
Use the doc-writer subagent on every folder in pdfs_markdown_meltpoolnet, one folder per subagent, then summarize which folders produced inference.txt.
```

Claude Code can also use `@` mentions for a specific agent, and `claude --agent <name>` can start a session where the main thread itself uses that agent's prompt. Subagents start with isolated context, inherit available tools by default, can run in foreground or background, and cannot spawn nested subagents.

Official docs:

- https://code.claude.com/docs/en/sub-agents
- https://code.claude.com/docs/en/mcp

## Subagents In Codex

Codex supports subagent workflows when you explicitly ask for parallel agents. It does not spawn subagents automatically. This is useful for MDA because each paper folder can be processed independently and the main thread only needs the final summaries.

Project-scoped custom agents live in:

```text
.codex/agents/
```

Personal custom agents live in:

```text
~/.codex/agents/
```

Each custom agent is a standalone TOML file. Required fields are `name`, `description`, and `developer_instructions`.

Example `.codex/agents/doc-writer.toml`:

```toml
name = "doc-writer"
description = "Extracts structured material data from one parsed paper folder."
model = "gpt-5.5"
model_reasoning_effort = "medium"
developer_instructions = """
Read every markdown and image file in the assigned paper folder together.
Extract only material data supported by the source files.
Write one inference.txt file containing valid JSON in the requested schema.
Return a short summary of extracted rows and uncertain fields.
"""
```

Example `.codex/agents/csv-writer.toml`:

```toml
name = "csv-writer"
description = "Consolidates material JSON inference files into a clean CSV."
model = "gpt-5.5"
model_reasoning_effort = "medium"
developer_instructions = """
Read inference.txt files, validate JSON, normalize units where instructed, preserve nulls for missing data, and write one CSV with the requested column order.
Do not call PDF conversion MCP tools during CSV aggregation.
"""
```

Example prompt:

```text
Spawn one doc-writer subagent per folder in pdfs_markdown_meltpoolnet. Each subagent should write inference.txt in its assigned folder. Wait for all agents, then summarize completed and failed folders.
```

Use `/agent` in the Codex CLI to inspect and switch between active agent threads. You can tune concurrency in Codex config:

```toml
[agents]
max_threads = 6
max_depth = 1
```

Official docs:

- https://developers.openai.com/codex/subagents
- https://developers.openai.com/codex/mcp
