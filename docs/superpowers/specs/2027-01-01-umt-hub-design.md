# UMT Sea Turtle Genomics Hub: design

Approved by Ibrahim in chat on 2027-01-01 ("yes go ahead"), plus the addition "add intelligence AI touch, modern".

## Intent
SEATRU (Sea Turtle Research Unit, Universiti Malaysia Terengganu) gets a working hub in place of the one-page prototype. Students and staff can (1) ask for a bioinformatics analysis, (2) retrieve the genomic results and public accessions, (3) submit research proposals. An AI layer explains the data and helps with requests and proposals.

## Goals
- Three menus: Analysis, Data retrieval, Proposals. Plus Overview, Track, Team, Admin.
- Request and proposal queues with a reviewer workflow. Nothing runs on rack and no email is sent without Ibrahim's approval.
- AI layer: (a) "Ask the Hub": answers only from hub data with numbered citations; (b) request triage: suggests an analysis and lists missing information; (c) proposal check: completeness score and gaps. Works without any model; a local model (Ollama, on tower) only rewrites the answer when available. No data leaves tower.
- Modern UI in the UMT brand (purple #49307C, red #C7181F, orange #FAA61A, grey #A7A9AC), light and dark, keyboard command bar (Ctrl+K).
- Seeded from `data/turtle_snapshot.json`. Values are never typed by hand.

## Non-goals
Real user accounts/SSO, file upload, email sending, launching jobs on rack, clinical or veterinary interpretation, other species data (structure is ready for them), production deployment.

## Anti-goals
An AI that states anything not in the hub data; personal data in the repo or in public pages; a "Run" button that reaches rack.

## Constraints
- Tower only, binds 127.0.0.1. Production exposure, systemd unit and Tailscale serve need Ibrahim's approval.
- Repo `ohan-Bioinfo/Umt` is public and empty: no push without Ibrahim's explicit approval; the DB and admin token are git-ignored.
- Research data only; sample IDs only; no turnaround times or prices are stated (unknown).
- Team page shows roles, not personal details.

## Approaches
1. **Static page + JS only.** Cheap, but no queues, so it cannot meet the goals.
2. **FastAPI + SQLite + vanilla-JS single-page app (chosen).** Tower already runs this stack; no build step; one file database is easy to back up; same model can later move to Postgres.
3. **Next.js + Postgres.** Heavier, more to maintain for a prototype handoff.

## Design as decided
- Tables: species, samples, facts (with source + derivation), literature, pipeline, analyses (catalogue), datasets (ENA accessions), requests, proposals, events (audit trail).
- Request status: submitted → under_review → approved | rejected → running → done. Proposal status: draft → submitted → reviewed. Transitions need the admin token (reviewer). Submitters track by reference code + email.
- Submitter email must end in `umt.edu.my`.
- AI: TF-IDF retrieval over facts, samples, literature, analyses and pipeline. Below a relevance threshold the answer is "not in the hub data". Clinical/diagnosis questions are declined. Each reply reports its mode (`extract` or `llm`).
- Admin token: generated once into `data/.admin_token` (mode 600).

## Left to the builder
Exact wording of UI copy, chart styling, extra catalogue entries.
