# PROJECT_STATUS.md

**Last updated:** 2026-11-11 · **Version:** 1.0.0 · **Phase:** complete (pending user API keys for real-generation verification)

## What works (verified)

- ✅ Frontend and backend run successfully (`scripts\dev.ps1` or manual).
- ✅ Database operations: Alembic-managed schema, full CRUD for projects,
  materials, generations; WAL SQLite; PostgreSQL-ready types.
- ✅ Sketch upload with content-sniffing validation (JPG/PNG/WebP, ≤20 MB,
  ≤8192 px); files on disk, metadata in DB.
- ✅ Image preprocessing (Sketch Lab): 11 real OpenCV/Pillow operations,
  live before/after preview, ordered pipeline, save-as-new-sketch.
- ✅ Multi-provider AI layer: Replicate, fal.ai, Stability AI, OpenAI,
  Google Gemini adapters written against their **verified** APIs
  (async queue vs sync, polling, error mapping, timeouts, cost capture).
- ✅ Generation pipeline: prompt builder, fail-fast setting validation,
  live progress notes, typed error classification, output storage,
  interrupted-run reconciliation on restart.
- ✅ Design Studio three-column layout with capability-driven controls;
  compare mode; output strip; download.
- ✅ Variations: batch builder across material/colour/finish/lighting/
  background/style with polled side-by-side comparison.
- ✅ Generation History with filters, full request detail, regenerate,
  delete. Material library (20 seeded + custom). Projects library.
- ✅ AI Providers page: encrypted key storage, masked display, zero-cost
  connection tests, capability chips, model pricing notes, defaults.
- ✅ Analytics and Overview statistics computed from real database data.
- ✅ Security: keys encrypted at rest (Fernet) or via env vars; masked in
  API responses; never logged or committed.
- ✅ Tests: 15 passing (mock end-to-end, API surface, units); 5 optional
  real-API tests correctly skipped without keys.
- ✅ Light/dark themes; responsive layout; empty/error/loading states.

## Requires user action

1. **Add at least one provider API key** (AI Providers page or `.env`) —
   generation is real and needs credentials with credits.
2. Optionally run the real-generation verification:
   `RUN_REAL_API_TESTS=1` + a key → `pytest tests\test_real_api.py -v`
   (makes one paid call per enabled provider).

## Known limitations

- **Structure fidelity is provider-dependent** (by design, honestly
  labelled): Canny-conditioned models (Replicate/fal FLUX Canny, Stability
  sketch) track sketch edges closely; OpenAI/Gemini follow layout via
  high-fidelity editing but are not edge-locked. The UI states this per
  model and never overclaims geometry preservation.
- **Cost figures are estimates** except where providers document fixed
  per-image pricing (Stability credits) or return usage (OpenAI tokens);
  Analytics labels them as estimates.
- **Stability multi-output** is implemented as sequential requests (the
  endpoint returns one image per call).
- **SQLite** is single-writer; fine for a single-user academic tool.
- **fal connection test** uses a validation-error probe (no model run);
  if fal changes unauthenticated behaviour the test message may need
  adjustment.
- **OpenAI model roster** changes over time (gpt-image-1 was retired
  2026-10-23); adapters expose the currently documented models
  (gpt-image-1.5 / gpt-image-2 / gpt-image-2.5-sunburst) and are easy to
  update in one list.
- Background generation runs in-process; restart marks in-flight runs as
  interrupted (documented, regenerable).

## Verification trail

- Mock end-to-end (project → upload → generate ×N → files → history →
  analytics) verified via pytest AND via the running UI in a browser.
- Real-generation end-to-end is implemented but **not executed** (no
  credentials used; no purchases made) — see the point above.
