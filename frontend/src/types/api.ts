/* API types — mirror the FastAPI schemas. */

export interface ImageOut {
  id: string
  kind: "sketch" | "processed" | "generated" | "reference"
  project_id: string | null
  generation_id: string | null
  original_filename: string
  mime_type: string
  width: number
  height: number
  size_bytes: number
  url: string
  created_at: string
}

export interface Project {
  id: string
  name: string
  description: string
  category: string
  created_at: string
  updated_at: string
  sketch_count: number
  render_count: number
}

export interface ProjectDetail extends Project {
  sketches: ImageOut[]
  renders: ImageOut[]
}

export interface Material {
  id: string
  name: string
  category: string
  description: string
  colour: string
  finish: string
  prompt_description: string
  reference_image_id: string | null
  is_custom: boolean
  created_at: string
}

export interface GenerationSettings {
  product_category: string
  product_name: string
  material: string
  colour: string
  finish: string
  lighting: string
  background: string
  camera_angle: string
  style: string
  prompt: string
  negative_prompt: string
  auto_enhance_prompt: boolean
  aspect_ratio: string
  width: number
  height: number
  num_outputs: number
  quality: "draft" | "standard" | "high"
  seed: number | null
  strength: number | null
  extra: Record<string, unknown>
}

export interface Generation {
  id: string
  project_id: string | null
  sketch_image_id: string | null
  name: string
  status: "pending" | "processing" | "succeeded" | "failed" | "canceled"
  provider: string
  model: string
  prompt: string
  negative_prompt: string
  settings: Partial<GenerationSettings>
  provider_job_id: string | null
  batch_id: string | null
  error: string | null
  error_code: string | null
  cost_estimate: number | null
  currency: string
  cost_is_estimate: boolean
  duration_ms: number | null
  created_at: string
  started_at: string | null
  completed_at: string | null
  sketch: ImageOut | null
  outputs: ImageOut[]
}

export interface GenerationStatus {
  id: string
  status: Generation["status"]
  error: string | null
  error_code: string | null
  provider_job_id: string | null
  duration_ms: number | null
  progress_note: string
}

export interface ModelInfo {
  id: string
  label: string
  description: string
  capabilities: Record<string, unknown>
  pricing_note: string
  is_default: boolean
}

export interface ProviderInfo {
  id: string
  name: string
  description: string
  docs_url: string
  capabilities: Record<string, any>
  models: ModelInfo[]
  configured: boolean
  has_env_key: boolean
  key_masked: string
  enabled: boolean
  is_default: boolean
  default_model: string | null
  last_test_ok: boolean | null
  last_test_at: string | null
  last_test_message: string | null
}

export interface ProviderTestResult {
  ok: boolean
  latency_ms: number | null
  message: string
  details: Record<string, any>
}

export interface PreprocessOpParam {
  type: "integer" | "number"
  min?: number
  max?: number
  default?: number | null
}

export interface PreprocessOp {
  op: string
  label: string
  description: string
  params: Record<string, PreprocessOpParam>
}

export interface AnalyticsSummary {
  totals: {
    projects: number
    generations: number
    images: number
    materials: number
    sketches: number
    renders: number
    success_rate: number | null
    avg_duration_ms: number | null
  }
  by_status: Record<string, number>
  by_category: Record<string, number>
  by_material: Record<string, number>
  by_provider: Record<string, number>
  timeline: { date: string; total: number; succeeded: number; failed: number }[]
  cost: {
    total: number
    currency: string
    is_estimate: boolean
    by_provider: Record<string, number>
    avg_per_generation: number | null
  }
  recent_activity: { type: string; message: string; created_at: string }[]
}

export interface AppSettings {
  default_provider: string | null
  default_model: string | null
  default_settings: Record<string, any>
  storage: { data_dir: string; max_upload_mb: number }
  mock_provider_enabled: boolean
}

export interface Diagnostics {
  version: string
  python_version: string
  database_path: string
  database_size_bytes: number
  data_dir: string
  counts: Record<string, number>
  providers_configured: number
  recent_errors: { message: string; created_at: string; meta: Record<string, any> }[]
}

export interface Health {
  status: string
  app: string
  version: string
  environment: string
  database: string
  providers_configured: number
}

export class ApiError extends Error {
  code: string
  status: number
  details: Record<string, any>

  constructor(message: string, code: string, status: number, details: Record<string, any> = {}) {
    super(message)
    this.code = code
    this.status = status
    this.details = details
  }
}
