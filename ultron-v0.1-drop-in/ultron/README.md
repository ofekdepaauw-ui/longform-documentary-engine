# Ultron 0.1 — local, permissioned repository agent

This is the first implementation slice for the Long-form Documentary Engine. It is intentionally a **single agent**, not a swarm. It sits above the existing production pipeline; it does not replace `tools/auto.py`, `tools/run.py`, the renderer, or the episode approval gates.

## What it can do

- Inspect and list repository files.
- Read UTF-8 source and documentation files.
- Search text in the repository.
- Read Git status and diff summary.
- Run the repository's fixed `bash tests/check.sh` command after asking you.
- Create or replace a source/documentation/test file only after asking you for approval for that exact write.

## What it cannot do in 0.1

- Run arbitrary shell commands or install packages.
- Read likely secret files or Git internals.
- Write to `episodes/` or `library/`.
- Commit, push, create branches, open PRs, upload videos, publish, spend money, or change repository settings.
- Send repository content to a remote model unless you deliberately configure a remote OpenAI-compatible endpoint. Local Ollama is the default.

## Setup

Python 3.12+; no new Python dependencies.

1. Install Ollama and pull a coding model that fits your machine. Example: `ollama pull qwen2.5-coder:7b`.
2. From the repository root, set:

   ```bash
   export ULTRON_BASE_URL=http://localhost:11434/v1
   export ULTRON_MODEL=qwen2.5-coder:7b
   export ULTRON_API_KEY=ollama
   ```

3. Start an interactive session:

   ```bash
   python3 -m ultron
   ```

   Or run one task:

   ```bash
   python3 -m ultron "Inspect the repo and report the highest-priority reliability issue. Do not edit anything."
   ```

For an OpenAI-compatible hosted endpoint, set `ULTRON_BASE_URL`, `ULTRON_MODEL`, and `ULTRON_API_KEY`. A hosted endpoint may receive prompts and any repository excerpts the agent reads; use it only if you accept that data transfer.

## Safety model

The model does not get a shell. It can call only six fixed tools. Path traversal and common secret-file names are blocked. Writes and test execution require a fresh interactive yes/no approval. The approval is per operation, not a blanket session grant. No operation commits or publishes anything.

This is a prototype, not a security boundary against a malicious model or a compromised local machine. Review proposed diffs and run the existing checks before merging changes.
