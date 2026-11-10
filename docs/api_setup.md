# AI Provider Setup

All facts below were verified against each provider's official documentation
in November 2026. Capabilities differ — the app reads them from each
adapter and adapts the UI accordingly. **Do not assume identical features.**

## Recommended configuration for sketch-to-render work

| Rank | Provider | Model | Why |
|---|---|---|---|
| 1 | Replicate | `black-forest-labs/flux-canny-pro` | Purpose-built edge-conditioned FLUX; follows sketch edges closely; simple poll API |
| 2 | Stability AI | sketch conditioning | Dedicated sketch endpoint designed for hand drawings; output matches input size; fixed $0.05 |
| 3 | fal.ai | `fal-ai/flux-canny` / `.../pro` | Same FLUX Canny family with a queue API; data-URI inputs are convenient |
| 4 | OpenAI | `gpt-image-1.5` | Best prompt understanding via high-fidelity edits; layout-following rather than edge-locked; no seed control |
| 5 | Google Gemini | `gemini-3.1-flash-image` | Fast contextual editing; strong prompt following; structure preservation is softer |

For maximum sketch fidelity, preprocess the sketch in **Sketch Lab**
(Canny edges / line art) when using fal endpoints that expect a clean edge
map; Replicate's `flux-canny-dev` and Stability's sketch endpoint accept
raw sketches directly.

## API keys

| Provider | Where to get the key | Environment variable |
|---|---|---|
| Replicate | https://replicate.com/account/api-tokens | `REPLICATE_API_TOKEN` |
| fal.ai | https://fal.ai/dashboard/keys | `FAL_KEY` |
| Stability AI | https://platform.stability.ai/account/keys | `STABILITY_API_KEY` |
| OpenAI | https://platform.openai.com/api-keys | `OPENAI_API_KEY` |
| Google Gemini | https://aistudio.google.com/apikey | `GEMINI_API_KEY` |

Two ways to configure (both supported):

1. **Environment / `.env`** — copy `.env.example` to `.env`, fill in keys.
   Env keys take precedence and cannot be cleared from the UI.
2. **In-app (AI Providers page)** — paste, Save. Stored encrypted
   (Fernet, `data/secret.key`) in the local database; masked everywhere in
   the UI; never returned by the API.

Use **Test connection** after saving. Each provider uses a check that makes
no paid generation call:

| Provider | Check |
|---|---|
| Replicate | `GET /v1/account` (account name) |
| fal.ai | empty submit to a queue endpoint → expects validation error (422), never runs a model; auto-cancels if a request was accidentally created |
| Stability AI | `GET /v1/user/balance` (reports remaining credits) |
| OpenAI | `GET /v1/models` (also reports whether image models are visible) |
| Gemini | `GET /v1beta/models` (reports image-model availability) |

## Capabilities matrix (as implemented)

| Capability | Replicate (Canny) | fal.ai (Canny) | Stability (sketch) | OpenAI (edits) | Gemini (interactions) |
|---|---|---|---|---|---|
| Sketch conditioning | Canny edges (auto from sketch) | Canny control image | Dedicated sketch control | High-fidelity image edit | Image+text editing |
| Negative prompt | ✗ | ✗ | ✓ | ✗ (folded into prompt) | ✗ |
| Seed | ✓ | ✓ | ✓ | ✗ | ✗ |
| Sketch influence (strength) | ✗ | ✗ | ✓ (0.3–1.0) | ✗ | ✗ |
| Multiple outputs | dev: up to 4 | up to 4 | 1 per request (app loops) | up to 4 | 1 |
| Aspect control | follows input | dev: custom size; pro: presets | follows input | 3 size presets | aspect presets |
| API pattern | async (poll) | async (queue) | sync | sync | sync |
| Cost visibility | fixed per-output price (approx) | per-image (approx) | exact credits | token usage returned | per-image (approx) |

## Pricing snapshot (verify before heavy use)

- **Replicate** FLUX Canny: ≈ $0.05/image (pro), ≈ $0.025/image (dev).
- **fal.ai** FLUX Canny: ≈ $0.025–0.04/image depending on variant.
- **Stability AI**: exactly 5 credits = **$0.05** per successful sketch
  generation; failed requests are not charged; new accounts include 25
  free credits.
- **OpenAI**: token-based; roughly $0.02 (low) – $0.25 (high) per image
  depending on quality/size; the response's `usage` object is recorded.
- **Gemini**: flash-tier ≈ $0.04/image; pro-tier higher (see Google AI
  pricing page).

The app stores an estimate per generation and aggregates spending in
**Analytics**; estimates are marked as such and may differ from invoices.

## Error handling

Adapters map HTTP failures to typed internal errors:

- `401/403` → `provider_auth_error` (bad/expired key)
- `429` → `provider_rate_limit`
- `408/504` and network timeouts → `provider_timeout`
- `5xx` → `provider_unavailable`
- anything else → `provider_error` (message preserved)

The classification is stored on the generation record and shown in History;
the Design Studio links to the Providers page when the failure is
`missing_api_key`.

## Adding a new provider

1. Create `backend/app/services/ai_providers/<name>.py` implementing
   `ImageGenerationProvider` (see `base.py`; reuse `make_client`,
   `raise_for_provider_response`, `download_bytes`, `data_uri`).
2. Add the class to `ALL_PROVIDERS` in `registry.py`.
3. Optionally add its env var to `secrets.py::_ENV_VARS`.
4. Restart the backend — the provider, its models, capabilities, and
   pricing notes appear automatically in the UI and in per-generation
   selection. No frontend changes required.
