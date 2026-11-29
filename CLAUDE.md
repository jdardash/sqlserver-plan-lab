# sqlserver-plan-lab

Five SQL Server performance pathologies (implicit conversion, non-sargable predicate, parameter sniffing, missing covering index, key-lookup tipping point), each reproduced against a seeded database in a SQL Server 2022 Docker container. A Python harness measures a slow and a fast variant of each, captures the actual execution plan, and rewrites the README tables from the measurements. The repo is also a GitHub Pages site (Jekyll, `jekyll-readme-index`).

## Commands

The harness is stdlib-only Python; the one dependency is pytest. There is no `requirements.txt`, `pyproject.toml`, linter, type checker or build step. `make` is not installed on this Windows machine, so call the underlying commands directly.

- Start SQL Server: `docker compose up -d` (container `planlab-mssql`, host port 11433, wait for the healthcheck)
- Seed: `python -m lab seed` (creates database `PlanLab`, 1,000,000 Customers, 2,000,000 Orders)
- Measure everything: `python -m lab run` (needs the container; exits 1 if any pathology cuts logical reads by less than 2x)
- Regenerate the per-pathology plan tables from the committed captures, no database needed: `python -m lab plans`
- Tests: `python -m pytest tests/ -q`
- Stop: `docker compose down`

`tests/test_sqlcmd.py` and `tests/test_measure.py::test_measure_returns_plan_and_runs` run real SQL and carry the `needs_db` marker. With the container stopped they skip, and the skip reason names the commands that start it (`tests/conftest.py`); when `CI` is set nothing is skipped, so they fail unless the container is up and seeded. `test_plans.py`, `test_report.py` and `test_median_is_the_middle_not_the_mean` are offline. CI seeds before running the tests for this reason.

## Layout

- `lab/`: `__main__.py` (CLI), `sqlcmd.py` (all SQL goes through `docker exec ... sqlcmd`), `measure.py` (timing, `SET STATISTICS IO`, plan capture), `report.py` (results table), `plans.py` (plan XML to README table)
- `pathologies/NN-name/`: `slow.sql`, `fast.sql`, optional `setup.sql`, `slow_setup.sql`, `fast_setup.sql`, and a `README.md`
- `schema/`: `01_schema.sql`, `02_seed.sql` (deterministic, deliberately skewed: `CustomerId = 1` owns about a third of the orders)
- `results/`: captured `.sqlplan` files, committed on purpose

## Conventions

- Logical reads are the pass/fail metric; milliseconds are reported as context only. Do not gate anything on time.
- DDL never goes inside a timed statement. A variant that needs an index creates it in `fast_setup.sql`/`slow_setup.sql`.
- Any index a new pathology creates must be added to `OPTIONAL_INDEXES` in `lab/measure.py`, or it leaks into later pathologies and changes their read counts.
- A pathology that depends on a warm plan cache carries a marker file named `KEEP_PLAN_CACHE` (only its existence matters); the harness then skips `DBCC FREEPROCCACHE` and re-runs `setup.sql` before each phase.
- Pathology directories are numbered and sorted; `python -m lab run` walks every directory under `pathologies/`.

## Gotchas

- Generated regions, never hand-edit: the table between `<!-- RESULTS:START -->` and `<!-- RESULTS:END -->` in `README.md`, and the section between `<!-- PLAN:START -->` and `<!-- PLAN:END -->` in each pathology README. `python -m lab run` rewrites both and overwrites `results/*.sqlplan`.
- CI (`.github/workflows/lab.yml`, on push to main and PRs) runs seed, tests, then `python -m lab run`, but does not commit anything back. Regenerated README tables and captures are committed by hand.
- Plan capture needs `sqlcmd -y 0`; the default display width silently truncates the showplan XML.
- The SA password (`PlanLab!Passw0rd`) is hardcoded in `docker-compose.yml` and `lab/sqlcmd.py`. It is a throwaway lab credential for a local container.
- `Makefile` target `up` had literal `\n` sequences inside its `until` loop; they became real line continuations on 2026-11-15 and the loop passes `sh -n`. `make` itself has still never been run here (it is not installed), and CI uses its own wait loop instead, so treat `make up`, `make seed` and `make run` as unverified.
- Deploy: GitHub Pages, legacy Jekyll build from `main` at the repo root, so a push to `main` publishes. `_config.yml` excludes `lab/`, `tests/`, `Makefile`, `docker-compose.yml` and `LICENSE` from the site. The pathology READMEs are linked as directories, which only work because of the `jekyll-readme-index` plugin.
