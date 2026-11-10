# User Guide

## Workspace

### Overview
Live totals (projects, generations, renders, success rate), recent
generation runs, a 14-day activity strip, project shortcuts, and system
status (average generation time, estimated spend). Every number comes from
the application database — nothing is decorative or simulated.

### Design Studio (main screen)
Three columns:

1. **Sketch (left)** — drag & drop or click to upload (JPG/PNG/WebP,
   ≤ 20 MB). The preview shows dimensions and file size; you can replace or
   remove the sketch and jump to the Sketch Lab for cleanup.
2. **Result (centre)** — the generated render gets the most visual room.
   While generating you see the real request status ("Queued", "Contacting
   provider", "Generating image", …). After completion: download, and a
   **Compare** mode that shows sketch and render side by side. Multiple
   outputs appear as a thumbnail strip.
3. **Design settings (right)** — grouped compactly, no card clutter:
   - *Product*: category, product name, project assignment
   - *Appearance*: material, colour, finish
   - *Presentation*: lighting, background, camera angle
   - *Prompt*: your additional prompt (+ negative prompt when supported)
   - *AI provider*: provider + model with pricing notes and key status
   - *Output*: aspect ratio, quality, variations count, seed and sketch
     influence **only when the selected model supports them**

   **Generate render** is always at the bottom.

### Projects
Organise sketches and renders per product idea. Create, rename, edit
description/category, delete with confirmation. The project page shows a
sketch gallery, a renders gallery (click to enlarge) and the generation
runs table.

### Generation History
Every generation request — successful or failed — with searchable,
filterable records (status, provider). Open a record to see its prompt,
settings, provider job id, cost, duration, and error details; download
outputs, regenerate with identical settings, or delete.

## Design Tools

### Sketch Lab
Preprocess real images: grayscale, auto contrast, brightness, contrast,
line enhancement, noise reduction, Canny edge detection, line art,
background cleanup, resize, crop. Build an ordered pipeline (parameters
editable per step), watch the live before/after preview, then **Save as
new sketch** — the processed image becomes available in the Design Studio.

Typical flow for clean renders: *Noise reduction → Clean background →
Edge detection (Canny)*.

### Materials
A seeded library of 20 materials (woods, metals, plastics, glass,
ceramics, fabrics, leather, composites) plus your own custom materials.
Each has a prompt description that is automatically incorporated into the
generation prompt when selected in the Design Studio.

### Variations
Pick a successful render as the base, then configure up to 12 variations
across material, colour, finish, lighting, background, and style. Each
variation is a separate real generation request; the comparison grid
polls until all finish and shows them side by side with their overrides.

## System

### AI Providers
All five integrations plus the offline test provider (when enabled) with:
configuration status, masked key display, connection test (no paid call),
model list with descriptions and pricing notes, capability chips
(sketch conditioning, negative prompt, seed, multi-output, …), and
default-provider selection. Keys can also come from `.env`.

### Analytics
Real database statistics: generation volume per day (completed vs failed),
provider usage, category and material rankings, estimated spend per
provider, and recent activity. No invented metrics.

### Settings
Default provider/model for the Design Studio, theme toggle (top bar),
storage information, diagnostics (versions, record counts, recent
failures), and the application log tail.

## Good to know

- **Errors are explicit.** If a generation fails (bad key, rate limit,
  timeout, provider outage) the Result panel and History say exactly why.
  `missing_api_key` failures link straight to the provider page.
- **Nothing is charged automatically.** Generation happens only when you
  click Generate; the estimated cost is stored with each run.
- **The offline test provider** (if enabled) produces images stamped
  "MOCK RENDER — NOT AI"; use it to explore the workflow without keys.
- **Interruption safety:** if the backend restarts mid-generation, the run
  is marked *Failed (interrupted)* — regenerate to retry.
