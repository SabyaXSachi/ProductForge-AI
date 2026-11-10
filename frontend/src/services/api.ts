/* API client — typed fetch wrapper over the FastAPI backend. */
import type {
  AnalyticsSummary,
  AppSettings,
  Diagnostics,
  Generation,
  GenerationSettings,
  GenerationStatus,
  Health,
  ImageOut,
  Material,
  PreprocessOp,
  Project,
  ProjectDetail,
  ProviderInfo,
  ProviderTestResult,
} from "@/types/api"
import { ApiError } from "@/types/api"

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, {
      headers: options.body instanceof FormData ? undefined : { "Content-Type": "application/json" },
      ...options,
    })
  } catch {
    throw new ApiError("Cannot reach the ProductForge server. Is the backend running?", "network_error", 0)
  }
  if (!response.ok) {
    let message = `Request failed (HTTP ${response.status})`
    let code = "http_error"
    let details: Record<string, any> = {}
    try {
      const body = await response.json()
      if (body?.error) {
        message = body.error.message ?? message
        code = body.error.code ?? code
        details = body.error.details ?? {}
      } else if (body?.detail) {
        message = typeof body.detail === "string" ? body.detail : message
      }
    } catch {
      /* keep defaults */
    }
    throw new ApiError(message, code, response.status, details)
  }
  return (await response.json()) as T
}

function qs(params: Record<string, string | number | undefined>): string {
  const entries = Object.entries(params).filter(([, v]) => v !== "" && v !== undefined)
  if (!entries.length) return ""
  return "?" + new URLSearchParams(entries.map(([k, v]) => [k, String(v)])).toString()
}

/* --- health --- */
export const getHealth = () => request<Health>("/api/health")

/* --- projects --- */
export const listProjects = (search = "", category = "") =>
  request<Project[]>(`/api/projects${qs({ search, category })}`)
export const getProject = (id: string) => request<ProjectDetail>(`/api/projects/${id}`)
export const createProject = (body: { name: string; description?: string; category?: string }) =>
  request<Project>("/api/projects", { method: "POST", body: JSON.stringify(body) })
export const updateProject = (id: string, body: Partial<{ name: string; description: string; category: string }>) =>
  request<Project>(`/api/projects/${id}`, { method: "PATCH", body: JSON.stringify(body) })
export const deleteProject = (id: string) =>
  request<{ ok: boolean }>(`/api/projects/${id}`, { method: "DELETE" })

/* --- images --- */
export async function uploadImage(file: File, kind: "sketch" | "reference", projectId?: string | null) {
  const form = new FormData()
  form.append("file", file)
  form.append("kind", kind)
  if (projectId) form.append("project_id", projectId)
  return request<ImageOut>("/api/images/upload", { method: "POST", body: form })
}
export const listImages = (kind = "", projectId = "") =>
  request<ImageOut[]>(`/api/images${qs({ kind, project_id: projectId })}`)
export const deleteImage = (id: string) =>
  request<{ ok: boolean }>(`/api/images/${id}`, { method: "DELETE" })

/* --- preprocessing --- */
export const listPreprocessOps = () => request<PreprocessOp[]>("/api/preprocessing/ops")
export const previewPreprocess = (imageId: string, ops: { op: string; params: Record<string, any> }[]) =>
  request<{ data_url: string; width: number; height: number }>("/api/preprocessing/preview", {
    method: "POST",
    body: JSON.stringify({ image_id: imageId, ops }),
  })
export const applyPreprocess = (
  imageId: string,
  ops: { op: string; params: Record<string, any> }[],
  name = "",
  projectId?: string | null,
) =>
  request<ImageOut>("/api/preprocessing/apply", {
    method: "POST",
    body: JSON.stringify({ image_id: imageId, ops, name, project_id: projectId ?? null }),
  })

/* --- materials --- */
export const listMaterials = (search = "", category = "") =>
  request<Material[]>(`/api/materials${qs({ search, category })}`)
export const createMaterial = (body: Partial<Material>) =>
  request<Material>("/api/materials", { method: "POST", body: JSON.stringify(body) })
export const updateMaterial = (id: string, body: Partial<Material>) =>
  request<Material>(`/api/materials/${id}`, { method: "PATCH", body: JSON.stringify(body) })
export const deleteMaterial = (id: string) =>
  request<{ ok: boolean }>(`/api/materials/${id}`, { method: "DELETE" })

/* --- generations --- */
export const createGeneration = (body: {
  project_id?: string | null
  sketch_image_id: string
  name?: string
  provider: string
  model: string
  settings: Partial<GenerationSettings>
}) => request<Generation>("/api/generations", { method: "POST", body: JSON.stringify(body) })

export const createVariations = (body: {
  base_generation_id: string
  variations: Record<string, string>[]
  provider?: string
  model?: string
}) => request<Generation[]>("/api/generations/variations", { method: "POST", body: JSON.stringify(body) })

export const regenerateGeneration = (id: string) =>
  request<Generation>(`/api/generations/regenerate/${id}`, { method: "POST" })

export const listGenerations = (params: {
  project_id?: string
  status?: string
  provider?: string
  batch_id?: string
  search?: string
  limit?: number
  offset?: number
}) => request<{ total: number; items: Generation[] }>(`/api/generations${qs(params)}`)

export const getGeneration = (id: string) => request<Generation>(`/api/generations/${id}`)
export const getGenerationStatus = (id: string) =>
  request<GenerationStatus>(`/api/generations/${id}/status`)
export const deleteGeneration = (id: string) =>
  request<{ ok: boolean }>(`/api/generations/${id}`, { method: "DELETE" })

/* --- providers --- */
export const listProviders = () => request<ProviderInfo[]>("/api/providers")
export const updateProviderConfig = (
  id: string,
  body: { api_key?: string; clear_api_key?: boolean; enabled?: boolean; default_model?: string },
) => request<ProviderInfo>(`/api/providers/${id}/config`, { method: "PUT", body: JSON.stringify(body) })
export const testProvider = (id: string) =>
  request<ProviderTestResult>(`/api/providers/${id}/test`, { method: "POST" })
export const setDefaultProvider = (provider: string, model?: string | null) =>
  request<{ default_provider: string | null; default_model: string | null }>(
    "/api/providers/defaults/current",
    { method: "PUT", body: JSON.stringify({ default_provider: provider, default_model: model ?? undefined }) },
  )

/* --- settings / analytics --- */
export const getAppSettings = () => request<AppSettings>("/api/settings")
export const updateAppSettings = (body: Record<string, any>) =>
  request<AppSettings>("/api/settings", { method: "PUT", body: JSON.stringify(body) })
export const getDiagnostics = () => request<Diagnostics>("/api/settings/diagnostics")
export const getLogs = (tail = 120) =>
  request<{ lines: string[] }>(`/api/settings/logs${qs({ tail })}`)
export const getAnalyticsSummary = () => request<AnalyticsSummary>("/api/analytics/summary")
export const getDefaultGenerationSettings = () =>
  request<{ default_provider: string | null; default_model: string | null; default_settings: Record<string, any> }>(
    "/api/settings/defaults",
  )
export const updateDefaultGenerationSettings = (body: Record<string, any>) =>
  request<{ default_settings: Record<string, any> }>("/api/settings/defaults", {
    method: "PUT",
    body: JSON.stringify(body),
  })
