# 🤝 Contributing Guide

Thanks for your interest in contributing to **Analyze Claude Tokens**.

> ℹ️ **Claude** is an Anthropic product. This repository is an independent analyzer and is not an official Anthropic repository.

## 🎯 Contribution Scope

Good contributions include the following.

- Bug fixes
- Test coverage improvements
- Documentation improvements
- Performance and maintainability improvements
- New report insights that stay aligned with the current project goals

## 🧰 Local Setup

- Python 3.10+
- Git

To inspect the CLI without scanning your local session history, run the following.

```bash
python analyze-claude-tokens.py --help
```

On Windows PowerShell, use `py`.

```powershell
py analyze-claude-tokens.py --help
```

## ✅ Testing

Run the suite before opening a pull request.

```bash
python -m unittest discover -s tests -v
```

On Windows PowerShell, use `py`.

```powershell
py -m unittest discover -s tests -v
```

Use synthetic JSONL records to reproduce parser and report bugs. Run CLI tests with temporary directories and `--only-session-dirs` so they use only the test inputs. GitHub Actions tests the supported minimum Python version and Python 3.14 on Linux, macOS, and Windows.

## 🧭 Code Style

- Keep changes focused and small.
- Preserve current naming and structure when possible.
- Add or update tests for behavior changes.
- Keep docs in sync with code changes.
- Prefer clear, explicit logic over clever shortcuts.

## 📝 Commit Guidelines

- Use concise, descriptive commit messages.
- Group related changes in the same commit.
- Avoid mixing refactors and feature changes without reason.

Use a message such as the following.

```text
feat: add language-prefixed timestamp output folders
```

## 🚀 Pull Request Checklist

Before submitting, check the following.

- Tests pass locally.
- Documentation was updated (if needed).
- No sensitive/local files were included.
- Generated reports, real transcripts, and local settings stay in your workspace.
- Review the staging area with `git diff --cached --name-only` and `git diff --cached` before committing.
- PR description explains what changed and why.

## 🐞 Reporting Issues

When opening an issue, include the following.

- Clear summary
- Steps to reproduce
- Expected behavior
- Actual behavior
- Environment details (OS, Python version, command used)
- A minimal synthetic transcript if the issue depends on the input format

## 🔐 Security

Use the private reporting instructions in [SECURITY.md](SECURITY.md) for security issues. Use synthetic data in public issues.

## 💬 Questions

If you are unsure about an idea, open an issue first to discuss scope and approach before implementing a large change.
