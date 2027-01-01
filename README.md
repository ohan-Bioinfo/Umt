# UMT Sea Turtle Genomics Hub

Working hub for SEATRU (Universiti Malaysia Terengganu), built from the first-page prototype (`prototype/`).
Three menus: **Analysis** (catalogue + request queue), **Data** (genomes, ENA accessions, key results, literature, CSV), **Proposals** (draft, AI check, submit, review). Plus Overview, Track, Team and Reviewer.

## AI layer ("Ask the Hub", request triage, proposal check)
Grounded, not generative by default. It retrieves from the hub database (facts with their source file, samples, literature, analyses, datasets, progress) and answers with numbered citations.
- Unknown question or a price/turnaround question: "not in the hub data". Clinical or veterinary question: declined.
- Optional local model: `UMT_LLM_MODEL=<ollama model>` rewrites the retrieved text, must cite `[n]`, and falls back to the extract on any error or timeout. Off by default: the 22 GB `qwen36-local` timed out (>90 s) on tower's CPU.
- No data leaves tower.

## Run (local, loopback only)
```
cd ~/mega_disk/embryo/apps/Umt
python3 run.py                       # 127.0.0.1:8795, data in ./data (umt.db + .admin_token, both git-ignored)
UMT_DATA=/tmp/x UMT_PORT=8796 python3 run.py   # scratch instance for tests
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider tests
```
The reviewer token is in `data/.admin_token` (mode 600). Not installed as a service: a systemd unit and any Tailscale exposure need Ibrahim's approval.

## Hosted (Railway prototype)
Env: `UMT_HOSTED=1` (binds 0.0.0.0:$PORT), `UMT_DATA=/data` (volume), `UMT_ADMIN_TOKEN` (secret, 16+ chars), `UMT_TRUST_PROXY=1`. Start command and health check `/healthz` are in `railway.json`. Prototype only: SQLite on a volume, use test details, no real accounts.

## Workflow and rules
- Request: submitted → under_review → approved → running → done (or rejected). Proposal: draft → submitted → under_review → accepted | changes_requested.
- Moving a request to "running" only records the decision. Nothing is launched on rack and no email is sent.
- Submitter email must end `umt.edu.my`. Sample IDs only; research data only; no personal data in the repo.

## Refreshing data
`data/turtle_snapshot.json` comes from rack (`bash /home/emz/Storage/Script/Animal/umt_dashboard/run.sh`). Replace it and restart: seeding is idempotent and never touches requests or proposals.

## Layout
`app/db.py` schema + seed · `app/ai.py` AI layer · `app/main.py` API · `app/static/` UI · `tests/` (26 pytest + `browser_check.py`) · `docs/superpowers/` design and plan.

## Not done yet
File upload, real accounts/SSO, email notifications, rack job launching, more species, production hosting. Push to `ohan-Bioinfo/Umt` (public, empty) waits for Ibrahim's approval.
