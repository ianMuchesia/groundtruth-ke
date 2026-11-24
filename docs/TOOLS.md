# Tools: what we use, what for, and what we decided NOT to use

So we never forget again. First decided on 12 Nov 2026 ("why aren't we using data
engineering tools?"), updated 18 Nov 2026. Licences are in DEPENDENCIES.md.

Big idea: this is **small-data engineering**. The data is ~1.2 GB, frozen (never changes),
and must rebuild with ONE command on ONE machine at code review. So: light tools, and the
important parts are the *ideas* — a catalogue, schemas, provenance (where each number came
from) and quality checks.

## In use now

| Tool | What it does for us | Where | Since |
|---|---|---|---|
| Python 3.11 + `.venv` | Everything. Review machine uses 3.12: test on 3.12 before the final run | whole project | 10 Nov |
| pytest | Our tests, incl. the Train answers (107 tests on 18 Nov) | tests/ | 10 Nov |
| lxml | Reads ODS spreadsheets (and XML/GML later) | src/gtke/tables.py | 17 Nov |
| openpyxl | Reads XLSX spreadsheets | src/gtke/tables.py | 17 Nov |
| decimal (built in) | Exact maths, round once at the end | src/gtke/ops.py | 17 Nov |
| **DuckDB** | **SQL directly on CSV files**: big files (Montréal 136 MB, UCD 139 MB, STATS19 ~20 MB), filters, counts, group-by, joins. No server, reads in chunks. **Version 2.0: use `.fetchall()`, not `.fetchone()`** | records reader (S1, in progress) | decided 12 Nov, installed 18 Nov |
| sqlite3 (built in) | GeoPackage attribute tables (a .gpkg file is a SQLite database), Helsinki graph | tests/test_train.py; records reader | 12 Nov |
| Ollama | Runs the one small generative model locally (qwen3.5:2b on trial) | experiments only so far | 17 Nov |
| uv | Fast installs; reuses its download cache | setup | 18 Nov |

**The lock file (`requirements-lock.txt`) is built from a CLEAN environment, never with
`pip freeze` inside `.venv`.** `.venv` also sees the shared torch (via `_shared_torch.pth`) and
parked experiment packages, so a plain `pip freeze` put torch + 15 NVIDIA packages (~3 GB) in the
lock on 18 Nov, and the README tells reviewers to install the lock. Recipe:

```bash
uv venv -q -p 3.11 /tmp/lockenv
VIRTUAL_ENV=/tmp/lockenv uv pip install -q -r requirements.txt
VIRTUAL_ENV=/tmp/lockenv uv pip freeze > requirements-lock.txt
```

Check: no `torch`, `nvidia` or `sentence` lines; the tests pass in that clean env (they did: 130/130).

## Planned (decided, not built yet)

| Tool | What for | When |
|---|---|---|
| **Parquet cache** | "Stage A results cached on disk" (architecture D1): parse once, reuse | after the readers |
| **Data quality checks (invariants)** | e.g. counts per category add up to the total; a filter and its opposite split the set (architecture section 7) | with every reader |
| pyproj + shapely | Map maths: coordinate systems, areas, distances (S2) | S2 |
| rasterio, laspy | Raster tiles and point clouds (S8) | later |
| Colab (free T4 GPU) | Fast model evals, incl. thinking mode. Secret `GTKE_TOKEN` (read-only, this repo only) | when we test the model's job |

## Parked (see IDEAS.md, not approved)

| Tool | What for | Note |
|---|---|---|
| EmbeddingGemma 2 via sentence-transformers | Similarity: name the calculation, pick similar examples, find passages | Rules allow embedders (vectors only). On the laptop: shared torch from `~/.venvs/torch` through `.venv/.../_shared_torch.pth`; install sentence-transformers with `--no-deps` (otherwise uv downloads ~3 GB of GPU packages) |
| NLI classifier | "supports / contradicts / neutral" for judgement questions | Allowed by staff, 24 Nov (O15, thread 36229). Not tested, not installed |

## Maybe

| Tool | When we'd use it |
|---|---|
| Polars | Only if DuckDB + plain Python get slow or memory-heavy |

## Decided NOT to use

| Tool | Why not |
|---|---|
| Spark, Airflow, dbt, Kafka, a database server | Data is small and frozen, one machine, one command. Every heavy tool adds install risk, licence checks and things that can break in the organisers' re-run |
| PyMuPDF | AGPL licence (decision D13) |
| A second generative model | Rules: exactly ONE generative model |
| mistral (7B, installed) | Too big for the 3B-class rule |
| qwen2.5:3b (installed) | Research-only licence: practice only, never in the submission |
