import { Link, useNavigate } from "react-router-dom"
import { ArrowRight, Compass, History, LayoutList } from "lucide-react"
import { useAnalytics, useGenerations, useProjects } from "@/hooks/useApi"
import { Badge, EmptyState, Spinner } from "@/components/ui/primitives"
import { Button } from "@/components/ui/button"
import { StatusBadge } from "@/lib/meta"
import { formatDuration } from "@/lib/utils"

function Stat({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <div className="text-[11px] font-medium uppercase tracking-[0.08em] text-fg-subtle">{label}</div>
      <div className="tnum mt-0.5 text-2xl font-semibold leading-8">{value}</div>
    </div>
  )
}

export default function Overview() {
  const { data: analytics, isLoading } = useAnalytics()
  const { data: projects } = useProjects()
  const { data: recentGens } = useGenerations({ limit: 6 })
  const navigate = useNavigate()

  if (isLoading || !analytics) {
    return (
      <div className="flex h-full items-center justify-center">
        <Spinner className="size-5" />
      </div>
    )
  }

  const recent = recentGens?.items ?? []
  const successRate = analytics.totals.success_rate

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      {/* Stats row */}
      <div className="grid grid-cols-2 gap-6 border-b border-border pb-6 md:grid-cols-4">
        <Stat label="Projects" value={analytics.totals.projects} />
        <Stat label="Generations" value={analytics.totals.generations} />
        <Stat label="Renders created" value={analytics.totals.renders} />
        <Stat
          label="Success rate"
          value={
            successRate != null ? (
              <span className="tnum">
                {(successRate * 100).toFixed(0)}
                <span className="text-base text-fg-muted">%</span>
              </span>
            ) : (
              "—"
            )
          }
        />
      </div>

      {/* Quick start */}
      <div className="mt-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold">Design Studio</h2>
          <p className="mt-0.5 text-sm text-fg-muted">
            Turn a product sketch into a photorealistic render — sketch, settings, provider, generate.
          </p>
        </div>
        <Button size="lg" onClick={() => navigate("/studio")}>
          Open Design Studio <ArrowRight />
        </Button>
      </div>

      <div className="mt-10 grid gap-8 lg:grid-cols-[1.5fr_1fr]">
        {/* Recent generations */}
        <section>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-base font-semibold">Recent generations</h2>
            <Link to="/history" className="flex items-center gap-1 text-sm text-accent hover:underline">
              All history <ArrowRight className="size-3.5" />
            </Link>
          </div>
          {analytics.totals.generations === 0 ? (
            <div className="rounded-lg border border-border bg-surface">
              <EmptyState
                icon={<History />}
                title="No generations yet"
                description="Open the Design Studio, upload a product sketch and create your first render."
                action={
                  <Button onClick={() => navigate("/studio")}>
                    <Compass /> Open Design Studio
                  </Button>
                }
              />
            </div>
          ) : (
            <div className="overflow-hidden rounded-lg border border-border bg-surface">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left text-[11px] uppercase tracking-[0.08em] text-fg-subtle">
                    <th className="px-4 py-2.5 font-medium">Name</th>
                    <th className="px-4 py-2.5 font-medium">Provider</th>
                    <th className="px-4 py-2.5 font-medium">Status</th>
                    <th className="px-4 py-2.5 text-right font-medium">Duration</th>
                  </tr>
                </thead>
                <tbody>
                  {recent.map((gen) => (
                    <tr key={gen.id} className="border-b border-border last:border-0 hover:bg-surface-2">
                      <td className="max-w-[240px] truncate px-4 py-2.5">
                        <Link to="/history" className="hover:text-accent">
                          {gen.name || gen.id}
                        </Link>
                      </td>
                      <td className="px-4 py-2.5 capitalize text-fg-muted">{gen.provider}</td>
                      <td className="px-4 py-2.5">
                        <StatusBadge status={gen.status} />
                      </td>
                      <td className="tnum px-4 py-2.5 text-right text-fg-muted">
                        {formatDuration(gen.duration_ms)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* 14-day activity strip (real data) */}
          <div className="mt-6">
            <h3 className="section-label mb-2">Generations — last 14 days</h3>
            <div className="flex h-16 items-end gap-1 rounded-lg border border-border bg-surface p-3">
              {analytics.timeline.map((day) => {
                const max = Math.max(...analytics.timeline.map((d) => d.total), 1)
                return (
                  <div
                    key={day.date}
                    className="group relative flex-1"
                    title={`${day.date}: ${day.total} generation(s)`}
                  >
                    <div
                      className="w-full rounded-sm bg-accent/70 transition-colors group-hover:bg-accent"
                      style={{ height: `${Math.max(2, (day.total / max) * 40)}px` }}
                    />
                  </div>
                )
              })}
            </div>
          </div>
        </section>

        {/* Right column */}
        <section className="space-y-8">
          <div>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-semibold">Projects</h2>
              <Link to="/projects" className="flex items-center gap-1 text-sm text-accent hover:underline">
                Manage <ArrowRight className="size-3.5" />
              </Link>
            </div>
            {(projects?.length ?? 0) === 0 ? (
              <div className="rounded-lg border border-border bg-surface p-4 text-sm text-fg-muted">
                No projects yet. Projects organise sketches and renders for one product idea.
              </div>
            ) : (
              <div className="divide-y divide-border overflow-hidden rounded-lg border border-border bg-surface">
                {projects!.slice(0, 5).map((p) => (
                  <Link
                    key={p.id}
                    to={`/projects/${p.id}`}
                    className="flex items-center justify-between px-4 py-2.5 hover:bg-surface-2"
                  >
                    <div className="min-w-0">
                      <div className="truncate text-sm font-medium">{p.name}</div>
                      <div className="text-xs text-fg-muted">
                        {p.sketch_count} sketch{p.sketch_count === 1 ? "" : "es"} · {p.render_count} render
                        {p.render_count === 1 ? "" : "s"}
                      </div>
                    </div>
                    <LayoutList className="size-4 shrink-0 text-fg-subtle" />
                  </Link>
                ))}
              </div>
            )}
          </div>

          <div>
            <h2 className="mb-3 text-base font-semibold">System status</h2>
            <div className="space-y-2 rounded-lg border border-border bg-surface p-4 text-sm">
              <div className="flex items-center justify-between">
                <span className="text-fg-muted">Average generation time</span>
                <span className="tnum">{formatDuration(analytics.totals.avg_duration_ms)}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-fg-muted">Estimated API spend</span>
                <span className="tnum">
                  {analytics.cost.total > 0 ? (
                    <Badge tone="neutral">
                      ≈ ${analytics.cost.total.toFixed(2)} {analytics.cost.currency}
                    </Badge>
                  ) : (
                    "$0.00"
                  )}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-fg-muted">Failed generations</span>
                <span className="tnum">{analytics.by_status.failed ?? 0}</span>
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  )
}
