# Database

## Engine

- SQLite (WAL mode, foreign keys ON) at `data/productforge.db`.
- SQLAlchemy 2.0 typed ORM models in `backend/app/models/`.
- Alembic manages the schema; the backend runs `alembic upgrade head` at
  startup. Manual run: `cd backend; python -c "from app.database.db import run_migrations; run_migrations()"`.

The schema uses portable types only (String, Text, JSON, DateTime,
Integer, Float, Boolean) so migrating to PostgreSQL later means changing
the URL and generating a fresh Alembic revision — no model rewrites.

## Tables

### projects
| Column | Type | Notes |
|---|---|---|
| id | String(32) PK | `prj_...` |
| name | String(200) | indexed |
| description | Text | |
| category | String(60) | one of the product categories |
| created_at / updated_at | DateTime(tz) | |

### generations
One row per provider request.
| Column | Type | Notes |
|---|---|---|
| id | String(32) PK | `gen_...` |
| project_id | FK projects (SET NULL) | indexed |
| sketch_image_id | String(32) | input sketch |
| name | String(200) | display name |
| status | String(20) indexed | pending/processing/succeeded/failed/canceled |
| provider / model | String | which adapter/model produced it |
| prompt / negative_prompt | Text | final composed prompts |
| settings | JSON | full request settings (category, material, colour, finish, lighting, background, camera, style, size, seed, strength, …) |
| provider_job_id | String | provider-side job id (Replicate prediction, fal request, Gemini interaction) |
| batch_id | String indexed | groups variation sets |
| parent_generation_id | String | base for variations/regenerations |
| attempt | Integer | regeneration counter |
| error / error_code | Text / String | classified failures |
| cost_estimate / currency / cost_is_estimate | Float/String/Bool | documented-pricing estimate |
| duration_ms | Integer | wall time |
| started_at / completed_at / created_at / updated_at | DateTime(tz) | |

### images
Metadata only — bytes live on disk.
| Column | Type | Notes |
|---|---|---|
| id | String(32) PK | `img_...` |
| kind | String(20) indexed | sketch / processed / generated / reference |
| project_id | FK projects (SET NULL) | indexed |
| generation_id | FK generations (CASCADE) | output link, indexed |
| source_image_id | String | preprocessing provenance |
| stored_path | String(500) | relative to data dir |
| mime_type, width, height, size_bytes | | |
| meta | JSON | ops applied, provider used, … |

### materials
| Column | Type | Notes |
|---|---|---|
| id | String(32) PK | `mat_...` |
| name | String(120) | 20 defaults seeded on first run |
| category | String(60) | wood/metal/glass/… |
| description, colour, finish, prompt_description | Text/String | prompt_description feeds generation |
| is_custom | Boolean | user-created flag |

### provider_configs
| Column | Type | Notes |
|---|---|---|
| provider_id | String(40) PK | adapter id |
| api_key_encrypted | Text nullable | Fernet ciphertext |
| enabled, default_model | | |
| last_test_at / last_test_ok / last_test_message | | connection-test bookkeeping |

### saved_prompts, activity_logs, app_settings
- `saved_prompts` — reusable prompt snippets (`prm_...`).
- `activity_logs` — audit trail (generation created/succeeded/failed);
  feeds Overview + Analytics activity.
- `app_settings` — JSON key/value store (default_provider,
  default_model, default_settings).

## Relationships & integrity

- `images.generation_id → generations.id ON DELETE CASCADE` — deleting a
  generation removes its output records (files are deleted explicitly
  first).
- `*.project_id → projects.id ON DELETE SET NULL` — deleting a project
  keeps its images/generations accessible but unassigned.
- WAL + `check_same_thread=False` + short transactions keep concurrent
  reads (frontend polling) from blocking the generation writer.

## Migrations

```powershell
cd backend
alembic revision --autogenerate -m "describe change"   # after model edits
alembic upgrade head
alembic downgrade -1
```

The initial revision is `0001_initial`. `render_as_batch=True` is enabled
in `alembic/env.py` so SQLite ALTER TABLEs work in future revisions.
