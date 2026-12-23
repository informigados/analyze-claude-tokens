# 🧠 Analyze Claude Tokens

A local analyzer for Claude session transcripts that generates token usage reports and prompt insights.

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![Tests](https://github.com/informigados/analyze-claude-tokens/actions/workflows/tests.yml/badge.svg)](https://github.com/informigados/analyze-claude-tokens/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![DeepWiki](docs/assets/deepwiki.svg)](https://deepwiki.com/informigados/analyze-claude-tokens)

> ℹ️ **Claude** is an Anthropic product. This project is an independent local analyzer and is not an official Anthropic repository.

## 🚀 What It Does

The analyzer reads local `*.jsonl` session files and generates the following reports.

- Token totals with separate cache read and write counts
- Usage by project and rankings for sessions and subagents
- Prompt history by project with optional redaction
- Markdown and JSON output in UTF-8

It supports Claude Code transcripts (including nested subagent files), other Claude-style JSONL exports with usage records, and legacy JSONL events (`session_meta`, `event_msg`, `token_count`).

## 🗂️ Default Search Paths

By default, the tool searches these directories recursively.

- `~/.claude/projects`
- `~/.claude/sessions`
- `~/.config/claude/projects`
- `~/.config/claude/sessions`
- `%APPDATA%\Claude\local-agent-mode-sessions` on Windows
- `%LOCALAPPDATA%\AnthropicClaude\local-agent-mode-sessions` on Windows

Use these options to control the scan.

- `--claude-home PATH` (changes the base `~/.claude` equivalent)
- `--session-dir PATH` (repeatable, adds extra transcript folders)
- `CLAUDE_SESSION_DIRS` env var (multiple folders separated by OS path separator)
- `--only-session-dirs` limits scanning to the directories supplied by those two settings

To scan only explicitly configured directories, run the following in PowerShell.

```powershell
py analyze-claude-tokens.py --only-session-dirs --session-dir "D:\ClaudeLogs" --session-dir "E:\Backups\Claude"
```

```powershell
$env:CLAUDE_SESSION_DIRS="D:\ClaudeLogs;E:\Backups\Claude"
py analyze-claude-tokens.py
```

## ⚙️ Requirements

- Python 3.10+
- No external dependencies

## ▶️ Run

```bash
python analyze-claude-tokens.py
```

On Windows PowerShell, use `py`.

```powershell
py analyze-claude-tokens.py
```

## 📂 Output

Reports go into a timestamped directory by default.

```text
./reports/<lang>-YYYY-MM-DD_HHMMSS/
```

The console prints the location of each output.

- `token_report.md`
- `token_report.json` (unless disabled)
- `prompts/*.md`

If a custom output directory already contains analyzer output, the next run writes to a fresh timestamped subdirectory. A repeated run keeps the previous report intact.

Prompt text appears in reports and console excerpts by default. Use `--redact-prompts` to replace it with character counts. Reports can still include project names, local paths, session identifiers, and timestamps. Review files before sharing. See the [Security Policy](SECURITY.md).

## 🧩 CLI Options

```bash
python analyze-claude-tokens.py \
  --since-days 7 \
  --lang pt-br \
  --output-dir ./reports \
  --redact-prompts \
  --json
```

| Option | Behavior |
| --- | --- |
| `--since-days N` | Includes sessions started in the last **N** days. Use `0` for all time. |
| `--since-date YYYY-MM-DD` | Includes sessions started at or after midnight UTC on the specified date. |
| `--claude-home PATH` | Changes the base directory for `projects` and `sessions`. |
| `--session-dir PATH` | Adds a transcript directory. Repeat for multiple paths. |
| `--only-session-dirs` | Searches only directories supplied by `--session-dir` or `CLAUDE_SESSION_DIRS`. |
| `--output-dir PATH` | Sets the report destination. |
| `--lang LANG` | Sets the report language to `en`, `pt-br`, `pt-pt`, or `es`. |
| `--redact-prompts` / `--no-redact-prompts` | Controls whether output includes prompt text. |
| `--json` / `--no-json` | Enables or disables JSON output. |
| `--version` / `--help` | Shows the installed version or command help. |

## 🔧 Environment Variables

- `CLAUDE_HOME` (falls back to `CLAUDE_CONFIG_DIR`, then `~/.claude`)
- `OUTPUT_DIR`
- `CLAUDE_SESSION_DIRS` (extra directories separated by `;` on Windows, `:` on Linux/macOS)
- `SINCE_DAYS`
- `SINCE_DATE`
- `REDACT_PROMPTS`
- `WRITE_JSON`
- `REPORT_LANG`

CLI options override their environment defaults. Choose one date option per run. With neither option on the command line, `SINCE_DATE` takes precedence over `SINCE_DAYS`.

```powershell
$env:CLAUDE_HOME="C:\Users\you\.claude"
py analyze-claude-tokens.py --lang pt-br
```

## ✅ Tests

```bash
python -m unittest discover -s tests -v
```

On Windows PowerShell, use `py`.

```powershell
py -m unittest discover -s tests -v
```

GitHub Actions runs the suite on Linux, macOS, and Windows. The test inputs are synthetic and require no Claude installation.

## ⚠️ Notes

- Reports include sessions with positive recorded usage. Date filters use the session start and require a valid timestamp. Timestamps without an offset are interpreted as UTC.
- Repeated Claude message IDs count once per session, and the last recorded usage values for a message are used. When the same session is found in multiple files, the copy with the highest recorded usage is used.
- Claude usage includes regular input, cache reads, cache writes, and output. Legacy transcripts use their reported cumulative total when available. Input/output ratios use the recorded input and output fields, with cache reads shown as a separate ratio.
- Rankings reflect recorded token counts. Billing depends on model prices and cache rates.
- The tool reads JSONL files. Claude Desktop cache or database formats require a JSONL export.
- If no JSONL files are found, the console lists the configured directories. Use `--session-dir` to point to another location.
- Unsupported language values fall back to English.

## 📚 Data Source Reference

- [Claude Code hooks and transcript paths](https://code.claude.com/docs/en/hooks)
- [Claude prompt caching and usage fields](https://platform.claude.com/docs/en/build-with-claude/prompt-caching#tracking-cache-performance)

## 📝 Changelog

### 2026-12-23 (1.1.0)

- Fixed Claude usage aggregation across messages and added separate cache-write totals.
- Linked nested Claude Code subagents to their parent sessions and deduplicated overlapping scans.
- Preserved multiline prompts and UTF-8 output, handled incomplete JSONL records, and improved date filters and output errors.
- Added explicit-only scanning, `--version`, and fresh report folders when reusing an output directory.
- Added regression coverage and automated cross-platform testing.

### 2026-04-10 (1.0.0)

- Initial release.

## 👥 Authors

- [Alex Brito](https://github.com/alexbritodev)
- [INformigados](https://github.com/informigados)

## 📄 License

This project is licensed under the [MIT License](LICENSE).
