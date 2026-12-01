# LUMI – Retail Theft Detection

CS363 Software Project Management, Fall 2026, Team LUMI.

LUMI connects to a store's existing Hikvision cameras (RTSP), flags likely
"left without paying" behaviour with an ML pipeline, and sends an alert
(dashboard + Telegram/email) with a short clip and snapshot.
**A human always reviews the alert.** The system never accuses anyone or acts by itself.

## Repo layout

```
ml/          notebooks + inference code (shared with the edge agent)
backend/     FastAPI + PostgreSQL API
frontend/    React + Vite dashboard
edge-agent/  store-side RTSP reader that runs inference and posts events
docs/        SRS, architecture, DB schema, backlog
scripts/     helper scripts (e.g. creating GitHub issues from the backlog)
```

See [docs/architecture.md](docs/architecture.md) and [docs/db-schema.md](docs/db-schema.md).

## Quick start (backend)

From the repo root (docker-compose.yml lives here so it can read the root `.env`):

```bash
cp .env.example .env          # then fill in real values
docker compose up --build     # Postgres + API (runs migrations) on http://localhost:8000
# Health check: http://localhost:8000/health
# API docs:     http://localhost:8000/docs
```

Run the tests locally:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
pytest
```

## Insights and CSV export

Added in version 0.2.0. The dashboard's **Insights** page (owners and staff) summarises a store's events for up to
366 days. It uses two endpoints, both limited to the user's own store:

| Endpoint | Returns |
|---|---|
| `GET /events/stats` | Counts by status and false-alarm rate: totals, per camera and per day |
| `GET /events/export.csv` | The events as a CSV file, oldest first |

Both accept `date_from` and `date_to` (`YYYY-MM-DD`, inclusive; default: the last 30 days). Days and CSV times are
in Tashkent time. False-alarm rate = dismissed ÷ (confirmed + dismissed), empty until something is reviewed.

## Versioning and releases

LUMI uses [Semantic Versioning](https://semver.org/) (`MAJOR.MINOR.PATCH`) and keeps a [changelog](CHANGELOG.md).
Before 1.0.0, new features raise MINOR and bug fixes raise PATCH.

- Every PR with a user-visible change adds a line under **Unreleased** in `CHANGELOG.md`. A PR that raises the
  version lists its changes under that version instead.
- The version lives in `backend/app/version.py` and `frontend/package.json`; a test keeps them equal.

To release:

1. Make sure the changelog on `main` has a `## [X.Y.Z] - YYYY-MM-DD` section, an empty **Unreleased** section above
   it and up-to-date links at the bottom. If not, add them in a PR and merge it.
2. Tag the merge commit and push the tag: `git tag -a vX.Y.Z -m "LUMI vX.Y.Z"`, then `git push origin vX.Y.Z`.
3. On GitHub, open **Releases → Draft a new release**, choose the tag, paste the changelog section and publish.

## Team

| Person | Role |
|---|---|
| Temur Erkinov | PM & requirements, alerts, docs |
| Shohruh Mamatov | Backend, architecture, ML lead |
| Abdurahmon Abdurazzoqov | Frontend & UI/UX, zone rule |
| Shamsiddinxoja Abduraximov | QA & DevOps, edge agent, CI |

## Working rules

- Branch names and commits include the Jira key, e.g. `feature/SCRUM-12-auth-api`; PR titles look like `SCRUM-12: Add auth API`. See [docs/change-control-policy.md](docs/change-control-policy.md).
- `main` is protected: open a PR, 1 review required.
- Never commit secrets or camera credentials. Use `.env` (copied from `.env.example`).
- No face recognition; store only flagged clips.
