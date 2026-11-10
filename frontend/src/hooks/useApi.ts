/* Shared TanStack Query hooks. */
import { useQuery, useQueryClient } from "@tanstack/react-query"
import * as api from "@/services/api"

export function useHealth() {
  return useQuery({ queryKey: ["health"], queryFn: api.getHealth, refetchInterval: 30_000 })
}

export function useProviders() {
  return useQuery({ queryKey: ["providers"], queryFn: api.listProviders })
}

export function useMaterials(search = "", category = "") {
  return useQuery({
    queryKey: ["materials", search, category],
    queryFn: () => api.listMaterials(search, category),
  })
}

export function useProjects(search = "", category = "") {
  return useQuery({
    queryKey: ["projects", search, category],
    queryFn: () => api.listProjects(search, category),
  })
}

export function useProject(id: string | undefined) {
  return useQuery({
    queryKey: ["project", id],
    queryFn: () => api.getProject(id!),
    enabled: !!id,
  })
}

export function useGenerations(params: {
  project_id?: string
  status?: string
  provider?: string
  batch_id?: string
  search?: string
  limit?: number
}) {
  return useQuery({
    queryKey: ["generations", params],
    queryFn: () => api.listGenerations(params),
  })
}

export function useGeneration(id: string | undefined, pollWhileActive = true) {
  return useQuery({
    queryKey: ["generation", id],
    queryFn: () => api.getGeneration(id!),
    enabled: !!id,
    refetchInterval: (query) => {
      const status = query.state.data?.status
      if (!pollWhileActive) return false
      return status === "pending" || status === "processing" ? 1500 : false
    },
  })
}

export function useAnalytics() {
  return useQuery({ queryKey: ["analytics"], queryFn: api.getAnalyticsSummary })
}

export function useAppSettings() {
  return useQuery({ queryKey: ["settings"], queryFn: api.getAppSettings })
}

export function useDefaultGenerationSettings() {
  return useQuery({ queryKey: ["defaults"], queryFn: api.getDefaultGenerationSettings })
}

export function useInvalidate() {
  const qc = useQueryClient()
  return (...keys: string[]) => {
    for (const key of keys) void qc.invalidateQueries({ queryKey: [key] })
  }
}
