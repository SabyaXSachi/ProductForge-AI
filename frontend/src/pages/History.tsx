import { useState } from "react"
import { Download, RotateCcw, Search, Trash2 } from "lucide-react"
import { useGenerations, useInvalidate } from "@/hooks/useApi"
import { deleteGeneration, regenerateGeneration } from "@/services/api"
import type { Generation } from "@/types/api"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Dialog, DialogContent, EmptyState, Spinner } from "@/components/ui/primitives"
import { StatusBadge, categoryLabel } from "@/lib/meta"
import { cn, formatCost, formatDateTime, formatDuration } from "@/lib/utils"

export default function History() {
  const [status, setStatus] = useState("all")
  const [provider, setProvider] = useState("all")
  const [search, setSearch] = useState("")
  const { data, isLoading, refetch, isFetching } = useGenerations({
    status: status === "all" ? "" : status,
    provider: provider === "all" ? "" : provider,
    search,
    limit: 60,
  })
  const invalidate = useInvalidate()
  const [detail, setDetail] = useState<Generation | null>(null)

  const remove = async (id: string) => {
    await deleteGeneration(id)
    setDetail(null)
    invalidate("generations", "analytics")
    void refetch()
  }

  const regenerate = async (id: string) => {
    await regenerateGeneration(id)
    setDetail(null)
    invalidate("generations")
    void refetch()
  }

  const items = data?.items ?? []

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      <div className="mb-5 flex flex-wrap items-center gap-2.5">
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-fg-subtle" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search generations…"
            className="w-56 pl-8"
          />
        </div>
        <Select value={status} onValueChange={setStatus}>
          <SelectTrigger className="w-40">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All statuses</SelectItem>
            <SelectItem value="succeeded">Completed</SelectItem>
            <SelectItem value="failed">Failed</SelectItem>
            <SelectItem value="processing">Processing</SelectItem>
          </SelectContent>
        </Select>
        <Select value={provider} onValueChange={setProvider}>
          <SelectTrigger className="w-40">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All providers</SelectItem>
            <SelectItem value="replicate">Replicate</SelectItem>
            <SelectItem value="fal">fal.ai</SelectItem>
            <SelectItem value="stability">Stability AI</SelectItem>
            <SelectItem value="openai">OpenAI</SelectItem>
            <SelectItem value="gemini">Google Gemini</SelectItem>
            <SelectItem value="mock">Offline test</SelectItem>
          </SelectContent>
        </Select>
        <div className="ml-auto text-xs text-fg-subtle tnum">
          {data ? `${data.total} record${data.total === 1 ? "" : "s"}` : ""}
          {isFetching ? " ·" : ""}
        </div>
      </div>

      {isLoading ? (
        <div className="flex justify-center py-20">
          <Spinner className="size-5" />
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-lg border border-border bg-surface">
          <EmptyState
            title="No generations found"
            description="Every generation request — successful or failed — is recorded here with its full settings."
          />
        </div>
      ) : (
        <div className="overflow-hidden rounded-lg border border-border bg-surface">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left text-[11px] uppercase tracking-[0.08em] text-fg-subtle">
                <th className="px-4 py-2.5 font-medium">Preview</th>
                <th className="px-4 py-2.5 font-medium">Name</th>
                <th className="px-4 py-2.5 font-medium">Provider / model</th>
                <th className="px-4 py-2.5 font-medium">Status</th>
                <th className="px-4 py-2.5 text-right font-medium">Cost</th>
                <th className="px-4 py-2.5 text-right font-medium">Duration</th>
                <th className="px-4 py-2.5 text-right font-medium">Date</th>
              </tr>
            </thead>
            <tbody>
              {items.map((gen) => {
                const thumb = gen.outputs[gen.outputs.length - 1]
                return (
                  <tr
                    key={gen.id}
                    onClick={() => setDetail(gen)}
                    className="cursor-pointer border-b border-border last:border-0 hover:bg-surface-2"
                  >
                    <td className="px-4 py-2">
                      <div className="image-checker size-10 overflow-hidden rounded border border-border">
                        {thumb ? (
                          <img src={thumb.url} alt="" className="size-full object-cover" />
                        ) : null}
                      </div>
                    </td>
                    <td className="max-w-[220px] truncate px-4 py-2.5 font-medium">{gen.name}</td>
                    <td className="px-4 py-2.5 text-fg-muted">
                      <span className="capitalize">{gen.provider}</span>
                      <span className="mx-1.5 text-border-strong">·</span>
                      <span className="font-mono text-xs">{gen.model}</span>
                    </td>
                    <td className="px-4 py-2.5">
                      <StatusBadge status={gen.status} />
                    </td>
                    <td className="tnum px-4 py-2.5 text-right text-fg-muted">
                      {formatCost(gen.cost_estimate)}
                    </td>
                    <td className="tnum px-4 py-2.5 text-right text-fg-muted">
                      {formatDuration(gen.duration_ms)}
                    </td>
                    <td className="px-4 py-2.5 text-right text-fg-muted">
                      {formatDateTime(gen.created_at)}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Detail dialog */}
      <Dialog open={!!detail} onOpenChange={(open) => !open && setDetail(null)}>
        <DialogContent title={detail?.name ?? "Generation"} wide>
          {detail ? (
            <div className="space-y-4">
              {detail.status === "failed" ? (
                <div className="rounded border border-danger/30 bg-danger/5 px-3 py-2.5 text-xs leading-relaxed text-danger">
                  {detail.error}
                  <span className="ml-2 font-mono text-[10px] text-danger/70">{detail.error_code}</span>
                </div>
              ) : null}

              {detail.outputs.length > 0 ? (
                <div
                  className={cn(
                    "grid gap-2",
                    detail.outputs.length > 1 ? "grid-cols-2" : "grid-cols-1",
                  )}
                >
                  {detail.outputs.map((img) => (
                    <div key={img.id} className="image-checker overflow-hidden rounded-md border border-border">
                      <img src={img.url} alt="" className="max-h-56 w-full object-contain" />
                    </div>
                  ))}
                </div>
              ) : null}

              <div className="grid grid-cols-2 gap-x-6 gap-y-2 text-xs">
                <Row label="Provider" value={`${detail.provider} / ${detail.model}`} />
                <Row label="Status" value={<StatusBadge status={detail.status} />} />
                <Row
                  label="Created"
                  value={formatDateTime(detail.created_at)}
                />
                <Row label="Duration" value={formatDuration(detail.duration_ms)} />
                <Row
                  label="Cost"
                  value={formatCost(detail.cost_estimate, detail.currency)}
                />
                <Row
                  label="Category"
                  value={categoryLabel(detail.settings?.product_category ?? "")}
                />
                <Row label="Material" value={detail.settings?.material || "—"} />
                <Row
                  label="Seed"
                  value={detail.settings?.seed != null ? String(detail.settings.seed) : "random"}
                />
              </div>

              <div>
                <div className="section-label mb-1">Prompt</div>
                <p className="max-h-32 overflow-y-auto rounded border border-border bg-surface-2 px-3 py-2 text-xs leading-relaxed text-fg-muted">
                  {detail.prompt || "—"}
                </p>
              </div>

              <div className="flex justify-end gap-2 pt-1">
                {detail.outputs[0] ? (
                  <Button
                    variant="secondary"
                    onClick={() => {
                      const a = document.createElement("a")
                      a.href = detail.outputs[detail.outputs.length - 1].url
                      a.download = `productforge-${detail.id}.png`
                      a.click()
                    }}
                  >
                    <Download /> Download
                  </Button>
                ) : null}
                <Button variant="secondary" onClick={() => regenerate(detail.id)}>
                  <RotateCcw /> Regenerate
                </Button>
                <Button variant="danger" onClick={() => remove(detail.id)}>
                  <Trash2 /> Delete
                </Button>
              </div>
            </div>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  )
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-border pb-1.5">
      <span className="text-fg-subtle">{label}</span>
      <span className="min-w-0 truncate text-right text-fg">{value}</span>
    </div>
  )
}
