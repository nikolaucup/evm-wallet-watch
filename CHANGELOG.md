# Changelog

All notable changes to this project are documented here. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- README demo with real CLI output, a Why section, and a feature table.
- `docs/USAGE.md` full usage guide with cron, systemd, and GitHub
  Actions recipes.
- Issue templates, pull request template, Dependabot for GitHub
  Actions, and a security policy.

## [0.1.0] - 2026-12-13

### Added

- `add`, `remove`, and `list` commands for managing watched wallets.
- `check` command with baseline comparison: new incoming ERC-20
  transfers and balance increases are reported as deposits.
- `watch` command for interval polling with an optional iteration cap.
- Native coin and ERC-20 balance tracking through the public
  Blockscout API, no API key required.
- Text and JSON output, with documented exit codes for scripting.
- JSON config and state files with atomic state writes.
- Unit test suite with fully mocked HTTP, plus CI on Python 3.10
  through 3.12.
