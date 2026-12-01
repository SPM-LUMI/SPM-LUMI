# Changelog

All notable changes to this project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-01

### Added

- Insights page in the dashboard: events by review status, false-alarm rate, per-camera breakdown and a daily chart
  for a chosen date range.
- CSV export of a date range's events, protected against spreadsheet formula injection.
- `GET /events/stats` and `GET /events/export.csv` API endpoints.
- This changelog and a documented release process.

### Changed

- The API now reports the release version in its OpenAPI docs.

### Fixed

- Failed media and file downloads show the server's error message instead of always "File not found".

## [0.1.0] - 2026-12-01

Baseline MVP.

### Added

- FastAPI and PostgreSQL backend: authentication, stores, cameras, zones, events and edge-agent endpoints.
- React dashboard: login, store setup, live alerts, event log, event review, cameras and zone editor.
- Backend test suite and CI, test plan, Docker Compose development stack.
- Change control, branch protection and CI/CD policies, a pull request template, frontend and Docker CI workflows and
  Dependabot ([#2](https://github.com/SPM-LUMI/SPM-LUMI/pull/2)).

[Unreleased]: https://github.com/SPM-LUMI/SPM-LUMI/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/SPM-LUMI/SPM-LUMI/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/SPM-LUMI/SPM-LUMI/releases/tag/v0.1.0
