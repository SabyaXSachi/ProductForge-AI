import { useEffect, useState } from "react"
import { useAppSettings, useInvalidate, useProviders } from "@/hooks/useApi"
import { getDiagnostics, getLogs, updateAppSettings } from "@/services/api"
import type { Diagnostics } from "@/types/api"
import { Field } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Button } from "@/components/ui/button"
import { Badge, Spinner } from "@/components/ui/primitives"
import { formatBytes } from "@/lib/utils"

export default function Settings() {
  const { data: settings } = useAppSettings()
  const { data: providers } = useProviders()
  const invalidate = useInvalidate()

  const [defaultProvider, setDefaultProvider] = useState("")
  const [defaultModel, setDefaultModel] = useState("")
  const [diagnostics, setDiagnostics] = useState<Diagnostics | null>(null)
  const [logs, setLogs] = useState<string[]>([])
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (settings) {
      setDefaultProvider(settings.default_provider ?? "")
      setDefaultModel(settings.default_model ?? "")
    }
  }, [settings])

  useEffect(() => {
    void getDiagnostics().then(setDiagnostics).catch(() => setDiagnostics(null))
    void getLogs(120).then((r) => setLogs(r.lines)).catch(() => setLogs([]))
  }, [])

  const provider = providers?.find((p) => p.id === defaultProvider)

  const save = async () => {
    setSaving(true)
    try {
      await updateAppSettings({
        default_provider: defaultProvider || null,
        default_model: defaultModel || null,
      })
      invalidate("settings", "providers")
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl px-6 py-8">
      <div className="space-y-8">
        {/* Generation defaults */}
        <section>
          <h3 className="mb-1 text-sm font-semibold">Defaults</h3>
          <p className="mb-4 text-xs text-fg-muted">
            Preselected provider and model whenever the Design Studio opens.
          </p>
          <div className="grid gap-3.5 rounded-lg border border-border bg-surface p-4 md:grid-cols-2">
            <Field label="Default AI provider">
              <Select
                value={defaultProvider || "none"}
                onValueChange={(v) => {
                  setDefaultProvider(v === "none" ? "" : v)
                  setDefaultModel("")
                }}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="none">None</SelectItem>
                  {(providers ?? []).map((p) => (
                    <SelectItem key={p.id} value={p.id}>
                      {p.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </Field>
            <Field label="Default model">
              <Select
                value={defaultModel || "auto"}
                onValueChange={(v) => setDefaultModel(v === "auto" ? "" : v)}
                disabled={!provider}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="auto">Model default</SelectItem>
                  {(provider?.models ?? []).map((m) => (
                    <SelectItem key={m.id} value={m.id}>
                      {m.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </Field>
            <div className="md:col-span-2">
              <Button onClick={save} disabled={saving} size="sm">
                {saving ? <Spinner className="border-accent-fg/40 border-t-accent-fg" /> : null}
                Save defaults
              </Button>
            </div>
          </div>
        </section>

        {/* Appearance */}
        <section>
          <h3 className="mb-1 text-sm font-semibold">Appearance</h3>
          <p className="mb-4 text-xs text-fg-muted">
            Light and dark themes use the same layout and accent. Toggle themes with the moon/sun
            button in the top bar.
          </p>
          <div className="rounded-lg border border-border bg-surface p-4 text-xs text-fg-muted">
            Theme preference is stored per browser ({localStorage.getItem("pf-theme") ?? "system default"}).
          </div>
        </section>

        {/* Storage */}
        <section>
          <h3 className="mb-1 text-sm font-semibold">Storage</h3>
          <p className="mb-4 text-xs text-fg-muted">
            Image files are stored on disk; metadata lives in SQLite.
          </p>
          <div className="grid gap-x-6 gap-y-2 rounded-lg border border-border bg-surface p-4 text-xs md:grid-cols-2">
            <Row label="Data directory" value={settings?.storage.data_dir ?? "—"} mono />
            <Row label="Upload size limit" value={`${settings?.storage.max_upload_mb ?? 20} MB`} />
            <Row label="Database size" value={formatBytes(diagnostics?.database_size_bytes ?? 0)} />
            <Row label="Providers configured" value={String(diagnostics?.providers_configured ?? 0)} />
          </div>
        </section>

        {/* Diagnostics */}
        <section>
          <h3 className="mb-1 text-sm font-semibold">Diagnostics</h3>
          <p className="mb-4 text-xs text-fg-muted">
            Versions, record counts and recent failures — everything shown here comes from the
            running application.
          </p>
          <div className="rounded-lg border border-border bg-surface p-4 text-xs">
            <div className="grid gap-x-6 gap-y-2 md:grid-cols-2">
              <Row label="App version" value={`v${diagnostics?.version ?? "—"}`} />
              <Row label="Python" value={diagnostics?.python_version ?? "—"} />
              <Row label="Projects" value={String(diagnostics?.counts.projects ?? 0)} />
              <Row label="Generations" value={String(diagnostics?.counts.generations ?? 0)} />
              <Row label="Images" value={String(diagnostics?.counts.images ?? 0)} />
              <Row label="Materials" value={String(diagnostics?.counts.materials ?? 0)} />
            </div>
            {diagnostics?.recent_errors.length ? (
              <div className="mt-4">
                <div className="section-label mb-1.5">Recent failures</div>
                <div className="space-y-1.5">
                  {diagnostics.recent_errors.map((e, i) => (
                    <div key={i} className="rounded border border-danger/20 bg-danger/5 px-2.5 py-1.5">
                      <span className="text-danger">{e.message}</span>
                    </div>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        </section>

        {/* Logs */}
        <section>
          <h3 className="mb-1 text-sm font-semibold">Application log</h3>
          <p className="mb-4 text-xs text-fg-muted">Last {logs.length} lines from data/logs/app.log.</p>
          <pre className="max-h-72 overflow-y-auto rounded-lg border border-border bg-surface p-4 font-mono text-[10.5px] leading-relaxed text-fg-muted">
            {logs.length > 0 ? logs.join("\n") : "No log output yet."}
          </pre>
        </section>

        {/* Mock provider note */}
        {settings?.mock_provider_enabled ? (
          <div className="rounded-lg border border-warn/30 bg-warn/5 px-4 py-3 text-xs leading-relaxed text-warn">
            <Badge tone="warn" className="mr-2">Offline test provider enabled</Badge>
            The mock provider is available for development testing. It generates clearly-labelled
            placeholder images — never real AI renders. Disable it with{" "}
            <span className="font-mono">PF_ENABLE_MOCK_PROVIDER=0</span>.
          </div>
        ) : null}
      </div>
    </div>
  )
}

function Row({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <span className="text-fg-subtle">{label}</span>
      <span className={`min-w-0 truncate text-right text-fg ${mono ? "font-mono text-[11px]" : ""}`}>{value}</span>
    </div>
  )
}
