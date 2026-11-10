import { useAnalytics } from "@/hooks/useApi"
import { Badge, Spinner } from "@/components/ui/primitives"
import { categoryLabel } from "@/lib/meta"
import { formatCost, formatDateTime } from "@/lib/utils"

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-lg border border-border bg-surface">
      <div className="border-b border-border px-4 py-3">
        <h3 className="text-sm font-semibold">{title}</h3>
      </div>
      <div className="p-4">{children}</div>
    </section>
  )
}

function RankedList({ items, empty }: { items: Record<string, number>; empty: string }) {
  const entries = Object.entries(items).slice(0, 8)
  if (entries.length === 0) return <p className="text-xs text-fg-subtle">{empty}</p>
  const max = Math.max(...entries.map(([, count]) => count), 1)
  return (
    <div className="space-y-2">
      {entries.map(([label, count]) => (
        <div key={label}>
          <div className="mb-1 flex items-center justify-between text-xs">
            <span className="capitalize">{categoryLabel(label)}</span>
            <span className="tnum text-fg-muted">{count}</span>
          </div>
          <div className="h-1 overflow-hidden rounded-full bg-surface-3">
            <div className="h-full rounded-full bg-accent/70" style={{ width: `${(count / max) * 100}%` }} />
          </div>
        </div>
      ))}
    </div>
  )
}

export default function Analytics() {
  const { data, isLoading } = useAnalytics()

  if (isLoading || !data) {
    return (
      <div className="flex h-full items-center justify-center">
        <Spinner className="size-5" />
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      <div className="mb-6 grid grid-cols-2 gap-6 border-b border-border pb-6 md:grid-cols-4">
        {[
          ["Generations", data.totals.generations],
          ["Completed", data.by_status.succeeded ?? 0],
          ["Failed", data.by_status.failed ?? 0],
          ["Avg time", data.totals.avg_duration_ms ? `${(data.totals.avg_duration_ms / 1000).toFixed(1)}s` : "—"],
        ].map(([label, value]) => (
          <div key={label as string}>
            <div className="text-[11px] font-medium uppercase tracking-[0.08em] text-fg-subtle">{label}</div>
            <div className="tnum mt-0.5 text-2xl font-semibold leading-8">{value}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title="Generations — last 14 days">
          <div className="flex h-28 items-end gap-1.5">
            {data.timeline.map((day) => {
              const max = Math.max(...data.timeline.map((d) => d.total), 1)
              const succeededH = (day.succeeded / max) * 100
              const failedH = (day.failed / max) * 100
              return (
                <div key={day.date} className="group relative flex h-full flex-1 flex-col justify-end gap-px">
                  <div
                    className="w-full rounded-sm bg-danger/60"
                    style={{ height: `${failedH}%` }}
                    title={`${day.date}: ${day.failed} failed`}
                  />
                  <div
                    className="w-full rounded-sm bg-accent/70 transition-colors group-hover:bg-accent"
                    style={{ height: `${succeededH}%` }}
                    title={`${day.date}: ${day.succeeded} succeeded`}
                  />
                </div>
              )
            })}
          </div>
          <div className="mt-2 flex items-center gap-4 text-[10px] text-fg-subtle">
            <span className="flex items-center gap-1">
              <span className="size-2 rounded-sm bg-accent/70" /> Completed
            </span>
            <span className="flex items-center gap-1">
              <span className="size-2 rounded-sm bg-danger/60" /> Failed
            </span>
          </div>
        </Panel>

        <Panel title="Provider usage">
          <RankedList items={data.by_provider} empty="No generations recorded yet." />
        </Panel>

        <Panel title="Product categories">
          <RankedList items={data.by_category} empty="No generations recorded yet." />
        </Panel>

        <Panel title="Materials used">
          <RankedList items={data.by_material} empty="No material selections recorded yet." />
        </Panel>

        <Panel title="Estimated API spend">
          <div className="flex items-baseline justify-between">
            <span className="tnum text-2xl font-semibold">{formatCost(data.cost.total, data.cost.currency)}</span>
            {data.cost.is_estimate ? <Badge tone="neutral">estimate</Badge> : null}
          </div>
          <div className="mt-3 space-y-1.5 text-xs">
            {Object.entries(data.cost.by_provider).map(([provider, amount]) => (
              <div key={provider} className="flex justify-between">
                <span className="capitalize text-fg-muted">{provider}</span>
                <span className="tnum">{formatCost(amount, data.cost.currency)}</span>
              </div>
            ))}
            {data.cost.avg_per_generation != null ? (
              <div className="flex justify-between border-t border-border pt-1.5">
                <span className="text-fg-muted">Avg per successful generation</span>
                <span className="tnum">{formatCost(data.cost.avg_per_generation, data.cost.currency)}</span>
              </div>
            ) : null}
            {Object.keys(data.cost.by_provider).length === 0 ? (
              <p className="text-fg-subtle">No spend recorded yet.</p>
            ) : null}
          </div>
          <p className="mt-3 text-[10px] leading-relaxed text-fg-subtle">
            Estimates are based on each provider's documented per-image pricing. Provider-reported
            usage is shown where available; actual invoices may differ.
          </p>
        </Panel>

        <Panel title="Recent activity">
          <div className="space-y-2.5">
            {data.recent_activity.length === 0 ? (
              <p className="text-xs text-fg-subtle">No activity recorded yet.</p>
            ) : (
              data.recent_activity.map((activity, i) => (
                <div key={i} className="flex items-start justify-between gap-3 text-xs">
                  <span className="min-w-0 truncate text-fg-muted">{activity.message}</span>
                  <span className="shrink-0 text-fg-subtle">{formatDateTime(activity.created_at)}</span>
                </div>
              ))
            )}
          </div>
        </Panel>
      </div>
    </div>
  )
}
