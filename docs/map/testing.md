# How the MAP features are tested

This page says what is tested in each MAP feature, which command runs the test,
and what happened when the test was last run. It separates three states:

- **Passed** — I ran the command and saw it pass.
- **Not run** — a test file exists, but I could not run it here. The page says why.
- **None** — no test file exists yet.

## Results on 14 December 2026

Environment: Linux, Python 3.14.4, Node 22.22.1, pnpm 12.23.0. All runs used a
throw-away virtual environment or a copy of the owner's branch, never a shared
database.

| Feature | Test file | Result | Command |
|---|---|---|---|
| 21 — PostGIS schema | `services/locations/tests/test_postgis_schema_and_seed.py` | **13 passed** | `PYTHONPATH=src python -m pytest -q` in `services/locations` |
| 24 — Viewport endpoint | `tests/e2e/test_viewport_e2e.py` (branch `test/obj2/viewport-e2e`) | **Not run** | `MAP_BASE_URL=http://localhost:8002 pytest tests/e2e/test_viewport_e2e.py` |
| 25 — Palette | `services/map/tests/test_palette.py` | **48 passed** | `python -m pytest -q` in `services/map` |
| 26 — Road style and legend | `frontend/src/components/map/road-layer.test.tsx`, `map-legend.test.tsx` | **Not run** | `pnpm vitest run` (no `package.json` on that branch) |
| 27 — Clustering | none found | **None** | — |
| 28 — MVT tiles | `services/map-tiles/tests/test_main.py` | **10 passed** | `pip install -r requirements-dev.txt`, then `pytest -q` in `services/map-tiles` |
| 29 — Stale rendering | none found | **None** | — |
| Docs build | `mkdocs.yml` | **Passed (exit 0)** | `mkdocs build --strict` |

## What each passing suite proves

### Feature 21 — schema and seed (13 tests)

The suite needs no database. It checks that the amount buckets and road
conditions carry the palette identifiers, that each enum has its expected values,
and that the seed has 6 waste rows and 4 road segments with unique UUIDs and valid
coordinates, covering all buckets, all conditions, one `active` row and one
`stale` row. It also reads the SQL and migration files to confirm the extension,
the schema, both geometry types, the GiST indexes, the `ON CONFLICT (id) DO
NOTHING` clause, and an `upgrade` and `downgrade` pair.

It does **not** prove that the migration runs. No test starts PostgreSQL.

### Feature 25 — palette (48 tests)

The suite loads `palette.json`, validates it against the JSON Schema, and checks
the rules the loader enforces: unique glyphs, unique dash signatures, no gap or
overlap in the amount ranges, ascending marker size, uppercase hex, contrast
floors, and the staleness fallback. It also checks that the ETag follows the file
content.

It does **not** prove that the map draws the palette correctly. No browser runs
in the suite.

### Feature 28 — MVT tiles (10 tests)

The suite starts the FastAPI app in-process with a test client. It checks the
route shape, the `404` for an unknown tile, the authentication path, and the
`Content-Type` of a tile response.

It does **not** prove the tiles hold real data. The service uses placeholder
points until it reads real locations, and no cache exists yet.

## Why the other suites did not run

- **Feature 24.** The end-to-end tests call a running service at `MAP_BASE_URL`
  on port 8002. No runnable viewport service exists on a branch that I can start
  here, so the test would fail at the first request, not on a real defect.
- **Feature 26.** The owner's branch holds only `frontend/src`. There is no
  `package.json`, no lock file and no test runner configuration, so `vitest`
  cannot start.
- **Features 27 and 29.** I found no branch with code for these features
  when this page was written.

## Run the suites yourself

```bash
# Feature 21
cd services/locations
PYTHONPATH=src python -m pytest -q

# Feature 25 (palette branch)
cd services/map
python -m pytest -q

# Feature 28
cd services/map-tiles
pip install -r requirements-dev.txt
pytest -q
```

Each suite needs no database, no network and no credentials.

## Documentation checks

The site is checked with the same command as CI:

```bash
pip install -r docs/requirements.txt
mkdocs build --strict
```

`--strict` turns any warning into a failure. It catches a broken relative link, a
missing page, a bad navigation entry and a configuration error. It does not catch
a wrong fact: that is why this page states the last real test result instead of a
green badge.

To rebuild the PDF presentation pack, run `python3 scripts/build_map_pack.py`. Add `--format all` to also write the HTML, EPUB and DOCX files.

## Preview on Read the Docs

Each pull request that changes the docs gets a preview build on Read the Docs. Open it with this URL pattern, where `<PR>` is the pull request number:

```
https://sas-bergson-distributed-waste-management-system--<PR>.org.readthedocs.build/en/<PR>/
```

You can also open it from the pull request: find the check named
`docs/readthedocs.org:sas-bergson-distributed-waste-management-system` and click
**Details**. A push to the pull request branch rebuilds the preview in about
40 seconds. The preview shows only that branch. If the build fails, the last
good copy stays online and new pages return `404`.

!!! note "Planned"
    A CI job that runs the Feature 21, 25 and 28 suites on every pull request is
    **planned**. The palette workflow in PR #243 already runs the Feature 25 suite
    and the contrast gate; the other two suites have no workflow yet.
