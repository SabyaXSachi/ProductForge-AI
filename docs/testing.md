# Testing

## Test suite

```powershell
cd backend
python -m pytest tests\ -v
```

Current state: **15 passed, 5 skipped** (skips are the optional real-API
tests below). Runtime ≈ 6 s, no network access needed.

| File | What it covers |
|---|---|
| `tests/conftest.py` | isolated app instance per session: temp `PF_DATA_DIR`, mock provider enabled, TestClient with lifespan |
| `tests/test_api_surface.py` | health; project CRUD + search; material seeding/search/custom CRUD; upload validation (magic bytes, bad kind); preprocessing ops list, preview (data URL, nothing saved), apply (saved processed image); 404s |
| `tests/test_generations_mock.py` | end-to-end generation with the offline mock provider: prompt composition, queued→succeeded lifecycle, output files on disk and servable, status endpoint; validation errors (unknown provider/model, missing sketch, unsupported seed → fail-fast 422); variations batch (shared batch_id, settings overrides); regenerate attempt counter; history filters; delete; analytics computed from real data |
| `tests/test_registry.py` | provider registry shape; every provider documents models, capabilities, sketch conditioning, pricing notes; the mock provider is clearly labelled as not-AI |
| `tests/test_providers_and_units.py` | key store/clear via API with masking (full secret never appears in responses); connection-test endpoint behaviour; defaults endpoints; Fernet roundtrip + key masking; prompt builder composition (attributes, enhancement part, negatives) |
| `tests/test_real_api.py` | **optional, PAID** — one real generation per provider |

## Mock vs real — never confused

- The offline mock provider is registered as `mock` / "Offline Test
  Provider", its capability dict carries `is_mock: true`, and every image
  it returns is stamped **"MOCK RENDER — OFFLINE TEST PROVIDER (NOT AI)"**.
- Real provider tests live in their own file, are skipped by default, and
  require `RUN_REAL_API_TESTS=1` **plus** the relevant key(s). They assert
  that a real image (>10 KB) came back from the provider.
- Nothing in the mock path can be reported as a real generation: history
  rows record `provider="mock"` and cost `—`.

## Real generation verification (optional, consumes credits)

```powershell
cd backend
$env:RUN_REAL_API_TESTS = "1"
$env:STABILITY_API_KEY = "sk-..."        # whichever provider you enable
python -m pytest tests\test_real_api.py -v
```

Each parametrised case uploads a synthetic sketch (rounded rectangle +
guideline — machine-generated, not claimed as a real product sketch) and
runs the full app pipeline against the live API.

## Frontend checks

```powershell
cd frontend
npm run build        # TypeScript strict typecheck + production build
npm run lint         # oxlint
```

## Manual smoke checklist (performed during development)

- [x] Backend boots; `/api/health` OK; Alembic migration applied
- [x] Overview renders live stats from real data
- [x] Design Studio: upload → generate (mock) → live progress → result, compare mode, output strip, download
- [x] Sketch Lab: pipeline preview + save-as-new-sketch
- [x] Materials: search, category chips, detail panel, custom material CRUD
- [x] Variations: build batch → polled comparison grid fills in
- [x] Providers: capability chips, encrypted key save, connection test, defaults
- [x] History: filters, detail dialog with prompt/settings/cost, regenerate, delete
- [x] Analytics: real aggregates; Settings: diagnostics + logs
- [x] Light/dark themes across all pages
