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
Env: `UMT_WHATSAPP` (SEATRU number, digits with country code; optional: without it the WhatsApp buttons open WhatsApp's own contact chooser), `UMT_HOSTED=1` (binds 0.0.0.0:$PORT), `UMT_DATA=/data` (volume), `UMT_ADMIN_TOKEN` (secret, 16+ chars), `UMT_TRUST_PROXY=1`. Start command and health check `/healthz` are in `railway.json`. Prototype only: SQLite on a volume, use test details, no real accounts.

## v2 pages
Light theme by default (dark toggle kept). **News** (PubMed papers + news-RSS headlines, Global/Malaysia, 6 h cache, stale/unavailable states, never invented), **Map** (offline SVG of Malaysia, sites coarse to 0.1 degree), **Grants** (5 funders checked against their own pages on 2027-01-01; no deadlines or amounts stated), **Ongoing** (project steps + approved/running analyses), **Submit data** (metadata only, reviewer approves, then shown under Data and on the map), **WhatsApp** click-to-chat buttons (official wa.me links, nothing automated). Map outlines: `python3 tools/build_map.py countries.geojson`.

## Home figure
`app/static/stage.js`: one modern hero figure in the Embryo style: a sea turtle made of fine strands (flippers sway, a highlight travels the outline), an A/C/G/T letter field that lights up under the pointer, and a card stepping through Reads / Alignment / Variants / Insight. Hovering head to tail along the body picks the stage. The card numbers come from the project snapshot; letters and streams are decorative and labelled as illustrative. Pauses off-screen and when the tab is hidden; static under `prefers-reduced-motion` (hover reveal still works). Test: `tests/browser_stage.py` (scratch instance on :8796).

## Workflow and rules
- Request: submitted → under_review → approved → running → done (or rejected). Proposal: draft → submitted → under_review → accepted | changes_requested.
- Moving a request to "running" only records the decision. Nothing is launched on rack and no email is sent.
- Submitter email must end `umt.edu.my`. Sample IDs only; research data only; no personal data in the repo.

## Refreshing data
`data/turtle_snapshot.json` comes from rack (`bash /home/emz/Storage/Script/Animal/umt_dashboard/run.sh`). Replace it and restart: seeding is idempotent and never touches requests or proposals.

## Layout
`app/db.py` schema + seed · `app/ai.py` AI layer · `app/main.py` API · `app/static/` UI · `app/news.py` feeds · `tests/` (54 pytest + `browser_check.py`, `browser_check_v2.py`) · `docs/superpowers/` design and plan.

## Not done yet
File upload (submissions are metadata only), real accounts/SSO, email notifications, rack job launching, more species, production hosting. Push to `ohan-Bioinfo/Umt` (public, empty) waits for Ibrahim's approval.
