# 🔐 Security Policy

> ℹ️ **Claude** is an Anthropic product. This repository is an independent analyzer and is not an official Anthropic repository.

## ✅ Supported Versions

Security fixes target the latest stable release and the default branch.

| Version | Status |
| ------- | ------ |
| 1.1.x and `main` | ✅ Supported |
| 1.0.x | ⚠️ Best effort |

## 🚨 Reporting a Vulnerability

Use GitHub's private reporting form. If you have trouble accessing the form, contact the maintainers for a private reporting channel. [Report a vulnerability](https://github.com/informigados/analyze-claude-tokens/security/advisories/new)

Include as much of the following as possible.

- Affected file(s) and function(s)
- Reproduction steps
- Expected vs actual behavior
- Impact assessment
- Suggested fix (optional)
- A synthetic input file if the issue depends on a transcript

Keep real transcripts, credentials, and generated reports in your local workspace.

## ⏱️ Response Expectations

We aim to acknowledge private reports within **7 days** and provide updates on confirmed issues every **7–14 days**. Fix timing depends on severity and maintainer availability.

## 🛡️ Scope Notes

The analyzer reads local transcript files and writes reports locally. By default, the console and generated reports can contain prompt excerpts or full prompts. Use `--redact-prompts` to replace prompt text with character counts. The reports still include metadata such as local paths, project names, timestamps, and session IDs.

Generated files use your operating system's permissions for the destination directory. Use a directory you control, and review the report before sharing it. A redacted run creates its own output when prior reports exist. Older reports remain on disk with their original content.
