import { useEffect, useMemo, useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { Columns3, Play, Plus, X } from "lucide-react"
import { useGenerations, useInvalidate } from "@/hooks/useApi"
import { createVariations, listGenerations } from "@/services/api"
import type { Generation } from "@/types/api"
import { ApiError } from "@/types/api"
import { Button } from "@/components/ui/button"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { EmptyState, Spinner } from "@/components/ui/primitives"
import { formatDateTime } from "@/lib/utils"

const DIMENSIONS = [
  { key: "material", label: "Material", options: ["Stainless Steel", "Aluminium", "Walnut Wood", "Oak Wood", "Matte Ceramic", "Tempered Glass", "Carbon Fibre", "Full-Grain Leather", "ABS Plastic", "Copper", "Brass"] },
  { key: "colour", label: "Colour", options: ["matte black", "brushed silver", "warm white", "deep navy", "forest green", "terracotta", "space grey", "cream"] },
  { key: "finish", label: "Finish", options: ["matte", "satin", "glossy", "brushed", "polished", "anodised"] },
  { key: "lighting", label: "Lighting", options: ["neutral studio lighting", "soft diffused lighting", "dramatic side lighting", "warm ambient lighting"] },
  { key: "background", label: "Background", options: ["clean light grey studio background", "pure white background", "dark charcoal background", "warm wooden surface with soft background"] },
  { key: "style", label: "Style", options: ["photorealistic product render", "industrial design visualization", "premium advertising render", "lifestyle product photography"] },
] as const

type VariationRow = Record<string, string>

export default function Variations() {
  const { data, isLoading } = useGenerations({ status: "succeeded", limit: 30 })
  const invalidate = useInvalidate()
  const navigate = useNavigate()

  const [baseId, setBaseId] = useState("")
  const [rows, setRows] = useState<VariationRow[]>([{ material: "Stainless Steel" }])
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [created, setCreated] = useState<Generation[] | null>(null)

  const succeeded = useMemo(() => (data?.items ?? []).filter((g) => g.outputs.length > 0), [data])
  const base = succeeded.find((g) => g.id === baseId) ?? succeeded[0] ?? null

  const setRow = (index: number, key: string, value: string) =>
    setRows((prev) => prev.map((row, i) => (i === index ? { ...row, [key]: value } : row)))

  const run = async () => {
    if (!base) return
    setRunning(true)
    setError(null)
    try {
      const gens = await createVariations({
        base_generation_id: base.id,
        variations: rows.filter((r) => Object.keys(r).length > 0),
      })
      setCreated(gens)
      invalidate("generations", "analytics")
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create variations.")
    } finally {
      setRunning(false)
    }
  }

  // Poll the created batch until every generation reaches a terminal state.
  const batchId = created?.[0]?.batch_id
  const hasActive = created?.some((g) => g.status === "pending" || g.status === "processing") ?? false
  useEffect(() => {
    if (!batchId || !hasActive) return
    let cancelled = false
    let timer: number | undefined
    const tick = async () => {
      try {
        const result = await listGenerations({ batch_id: batchId, limit: 20 })
        if (cancelled) return
        // preserve creation order
        const ordered = created!
          .map((c) => result.items.find((item) => item.id === c.id) ?? c)
          .filter((item) => item.batch_id === batchId)
        setCreated(ordered)
        if (ordered.some((g) => g.status === "pending" || g.status === "processing")) {
          timer = window.setTimeout(tick, 1500)
        } else {
          invalidate("generations", "analytics")
        }
      } catch {
        if (!cancelled) timer = window.setTimeout(tick, 3000)
      }
    }
    void tick()
    return () => {
      cancelled = true
      if (timer) window.clearTimeout(timer)
    }
  }, [batchId, hasActive])

  if (isLoading) {
    return (
      <div className="flex h-full items-center justify-center">
        <Spinner className="size-5" />
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      {succeeded.length === 0 ? (
        <div className="mx-auto mt-10 max-w-md rounded-lg border border-border bg-surface">
          <EmptyState
            icon={<Columns3 />}
            title="No completed generations yet"
            description="Variations re-render an existing successful generation with different materials, colours, finishes, lighting or styles. Generate a render in the Design Studio first."
            action={
              <Button onClick={() => navigate("/studio")}>
                <Play /> Open Design Studio
              </Button>
            }
          />
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[340px_minmax(0,1fr)]">
          {/* Builder */}
          <div className="space-y-5">
            <div className="rounded-lg border border-border bg-surface p-4">
              <h3 className="mb-3 text-sm font-semibold">Base render</h3>
              {base ? (
                <div className="flex items-center gap-3">
                  <div className="image-checker size-16 shrink-0 overflow-hidden rounded-md border border-border">
                    <img src={base.outputs[base.outputs.length - 1].url} alt="" className="size-full object-cover" />
                  </div>
                  <div className="min-w-0">
                    <Select value={base.id} onValueChange={setBaseId}>
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {succeeded.slice(0, 20).map((g) => (
                          <SelectItem key={g.id} value={g.id}>
                            {g.name}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    <p className="mt-1.5 text-[11px] text-fg-subtle">
                      {base.provider} · {formatDateTime(base.created_at)}
                    </p>
                  </div>
                </div>
              ) : null}
            </div>

            <div className="rounded-lg border border-border bg-surface p-4">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-sm font-semibold">Variations ({rows.length})</h3>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setRows((prev) => [...prev, { material: prev[0]?.material ?? "" }])}
                  disabled={rows.length >= 12}
                >
                  <Plus /> Add
                </Button>
              </div>
              <div className="space-y-2.5">
                {rows.map((row, index) => (
                  <div key={index} className="rounded-md border border-border bg-surface-2/50 px-3 py-2.5">
                    <div className="mb-2 flex items-center justify-between">
                      <span className="text-[11px] font-semibold text-fg-muted">Variation {index + 1}</span>
                      {rows.length > 1 ? (
                        <button
                          onClick={() => setRows((prev) => prev.filter((_, i) => i !== index))}
                          className="text-fg-subtle hover:text-danger"
                          aria-label="Remove variation"
                        >
                          <X className="size-3.5" />
                        </button>
                      ) : null}
                    </div>
                    <div className="space-y-2">
                      {DIMENSIONS.slice(0, 3).map((dim) => (
                        <Select
                          key={dim.key}
                          value={row[dim.key] ?? ""}
                          onValueChange={(v) => setRow(index, dim.key, v)}
                        >
                          <SelectTrigger>
                            <SelectValue placeholder={`${dim.label}…`} />
                          </SelectTrigger>
                          <SelectContent>
                            {dim.options.map((opt) => (
                              <SelectItem key={opt} value={opt}>
                                {opt}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
              {error ? (
                <p className="mt-3 rounded border border-danger/30 bg-danger/5 px-2.5 py-2 text-xs text-danger">
                  {error}
                </p>
              ) : null}
              <Button className="mt-4 w-full" onClick={run} disabled={running}>
                {running ? <Spinner className="border-accent-fg/40 border-t-accent-fg" /> : <Play />}
                Generate {rows.length} variation{rows.length === 1 ? "" : "s"}
              </Button>
              <p className="mt-2 text-[11px] leading-relaxed text-fg-subtle">
                Each variation is a separate real API request using the same sketch as the base
                render.
              </p>
            </div>
          </div>

          {/* Results / comparison */}
          <div>
            <h3 className="section-label mb-2.5">Comparison</h3>
            {created && created.length > 0 ? (
              <div className="grid grid-cols-2 gap-3 xl:grid-cols-3">
                {created.map((gen, i) => {
                  const img = gen.outputs[gen.outputs.length - 1]
                  const overrides = Object.entries(gen.settings)
                    .filter(([k]) => ["material", "colour", "finish", "lighting", "background", "style"].includes(k))
                    .slice(0, 3)
                  return (
                    <div key={gen.id} className="overflow-hidden rounded-lg border border-border bg-surface">
                      <div className="image-checker aspect-square">
                        {img && gen.status === "succeeded" ? (
                          <img src={img.url} alt="" className="size-full object-cover" />
                        ) : gen.status === "failed" ? (
                          <div className="flex size-full items-center justify-center px-3 text-center text-[11px] text-danger">
                            {gen.error}
                          </div>
                        ) : (
                          <div className="flex size-full items-center justify-center">
                            <Spinner className="size-5" />
                          </div>
                        )}
                      </div>
                      <div className="px-3 py-2.5">
                        <div className="text-xs font-medium">Option {i + 1}</div>
                        <div className="mt-0.5 space-y-0.5 text-[11px] text-fg-muted">
                          {overrides.map(([k, v]) => (
                            <div key={k} className="truncate">
                              <span className="text-fg-subtle">{k}:</span> {String(v)}
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            ) : (
              <div className="rounded-lg border border-border bg-surface">
                <EmptyState
                  icon={<Columns3 />}
                  title="No comparison yet"
                  description="Configure variations on the left and generate. The side-by-side comparison appears here."
                />
                <p className="px-6 pb-5 text-center text-xs text-fg-subtle">
                  Looking for a past variation batch? Open{" "}
                  <Link to="/history" className="text-accent hover:underline">
                    Generation History
                  </Link>
                  .
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
