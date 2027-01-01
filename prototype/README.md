# UMT Sea Turtle Genomics Hub: prototype (first page)

Built on rack by embryo-genomics on 2027-01-01. Status: **prototype, first page only**. Handoff target: **embryo-dev**.

## Contents
| Path | What |
|---|---|
| `index.html` | Self-contained first page. Opens straight from disk: data inlined, no server needed. |
| `brand/umt_logo.png` | UMT logo as supplied by Ibrahim. |
| `data/turtle_snapshot.json` | Read-only snapshot of the rack turtle project: headline values, the 6 samples, literature, project progress, and all 54 manuscript facts, each with its source file and derivation. Sample IDs only. |

Rebuild from the latest rack results: `bash /home/emz/Storage/Script/Animal/umt_dashboard/run.sh`
Pipeline: `01_export_snapshot.py` (rack results to JSON), `02_build_page.py` (JSON into `templates/index.template.html`).

## UMT brand kit (measured from the logo pixels)
| Token | Hex | Use |
|---|---|---|
| UMT purple | `#49307C` | primary, headers, wild group |
| Deep purple | `#26006A` | gradients |
| UMT red | `#C7181F` | call-to-action, "unhealthy" group |
| UMT orange | `#FAA61A` | accents, tags, "healthy captive" group |
| UMT grey | `#A7A9AC` | secondary lines |

## First page sections
Header and navigation, hero (project intro), project progress (A–E), 4 key numbers, genome table, species cards (ready for more species), Malaysian literature, and a student analysis-request form. The form is a dummy: nothing is sent.

## Future enhancements, for embryo-dev
1. A real backend: database tables for species, projects, samples, runs, QC, results, literature, public datasets and requests. Seed it from `turtle_snapshot.json`.
2. A student request queue: form to review queue to Ibrahim's approval, then the analysis runs on rack. No automatic emails or analysis without approval.
3. Per-species pages: each new department species uses the same template.
4. Result pages: mitogenome tree, PSMC, ROH plots, and the D/E comparison once finished.
5. Git: the repo github.com/ohan-Bioinfo/Umt is empty. Push only with Ibrahim's explicit approval.

## Rules carried over
No patient or personal data. Research results only, with no clinical or veterinary diagnosis. Values are never typed by hand: they come from the rack export so they stay traceable.
