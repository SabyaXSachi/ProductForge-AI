import { useState } from "react"
import { CheckCircle2, ExternalLink, KeyRound, RefreshCw, ShieldCheck, XCircle } from "lucide-react"
import { useInvalidate, useProviders } from "@/hooks/useApi"
import { setDefaultProvider, testProvider, updateProviderConfig } from "@/services/api"
import type { ProviderInfo } from "@/types/api"
import { ApiError } from "@/types/api"
import { Button } from "@/components/ui/button"
import { Field, Input } from "@/components/ui/input"
import { Badge, Spinner, Tooltip } from "@/components/ui/primitives"
import { cn, formatDateTime } from "@/lib/utils"

const CAPABILITY_LABELS: Record<string, string> = {
  sketch_conditioning: "Sketch conditioning",
  image_to_image: "Image-to-image",
  negative_prompt: "Negative prompt",
  seed: "Seed control",
  strength: "Sketch influence",
  num_outputs: "Multiple outputs",
  aspect_ratio: "Aspect ratio",
  sync: "Synchronous API",
  max_outputs: "Max outputs",
  max_resolution: "Max resolution",
}

function CapabilityChips({ provider }: { provider: ProviderInfo }) {
  const caps = provider.capabilities
  const entries = Object.entries(caps).filter(([key]) => key in CAPABILITY_LABELS)
  return (
    <div className="flex flex-wrap gap-1.5">
      {entries.map(([key, value]) => {
        if (key === "sketch_conditioning" || key === "max_resolution") return null
        const positive = value === true || (key === "max_outputs" && Number(value) > 1)
        return (
          <Tooltip key={key} label={typeof value === "boolean" ? (value ? "Supported" : "Not supported") : String(value)}>
            <span
              className={cn(
                "rounded-sm border px-1.5 py-px text-[10px]",
                positive ? "border-ok/25 bg-ok/10 text-ok" : "border-border bg-surface-2 text-fg-subtle",
              )}
            >
              {CAPABILITY_LABELS[key]}
              {key === "max_outputs" && positive ? `: ${value}` : ""}
            </span>
          </Tooltip>
        )
      })}
    </div>
  )
}

function ProviderCard({ provider, expanded, onToggle }: { provider: ProviderInfo; expanded: boolean; onToggle: () => void }) {
  const invalidate = useInvalidate()
  const [keyInput, setKeyInput] = useState("")
  const [testing, setTesting] = useState(false)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const saveKey = async () => {
    setSaving(true)
    setError(null)
    try {
      await updateProviderConfig(provider.id, { api_key: keyInput })
      setKeyInput("")
      setMessage("API key saved (encrypted locally).")
      invalidate("providers")
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save key.")
    } finally {
      setSaving(false)
    }
  }

  const clearKey = async () => {
    setSaving(true)
    setError(null)
    try {
      await updateProviderConfig(provider.id, { clear_api_key: true })
      setMessage("Stored key removed.")
      invalidate("providers")
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not clear key.")
    } finally {
      setSaving(false)
    }
  }

  const runTest = async () => {
    setTesting(true)
    setError(null)
    setMessage(null)
    try {
      const result = await testProvider(provider.id)
      setMessage(result.message || (result.ok ? "Connection OK." : "Test failed."))
      invalidate("providers")
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Test request failed.")
    } finally {
      setTesting(false)
    }
  }

  const makeDefault = async () => {
    await setDefaultProvider(provider.id)
    invalidate("providers")
  }

  const isMock = provider.id === "mock"

  return (
    <div className="rounded-lg border border-border bg-surface">
      <button onClick={onToggle} className="flex w-full items-center gap-3 px-4 py-3.5 text-left">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-semibold">{provider.name}</span>
            {provider.is_default ? <Badge tone="accent">Default</Badge> : null}
            {isMock ? <Badge tone="neutral">Offline test</Badge> : null}
            {provider.configured ? (
              <Badge tone="ok">
                <ShieldCheck className="size-3" /> Key configured
              </Badge>
            ) : (
              <Badge tone="warn">No key</Badge>
            )}
            {provider.last_test_ok === true ? <Badge tone="ok">Test passed</Badge> : null}
            {provider.last_test_ok === false ? <Badge tone="danger">Test failed</Badge> : null}
          </div>
          <p className="mt-0.5 truncate text-xs text-fg-muted">{provider.description}</p>
        </div>
        {provider.key_masked ? (
          <span className="hidden font-mono text-[11px] text-fg-subtle md:block">{provider.key_masked}</span>
        ) : null}
        <span className={cn("text-fg-subtle transition-transform", expanded && "rotate-180")}>⌄</span>
      </button>

      {expanded ? (
        <div className="space-y-4 border-t border-border px-4 py-4">
          <p className="text-xs leading-relaxed text-fg-muted">
            {provider.capabilities.sketch_conditioning
              ? `Sketch conditioning: ${provider.capabilities.sketch_conditioning}.`
              : ""}{" "}
            Output sizes: {provider.capabilities.max_resolution}.
          </p>
          <CapabilityChips provider={provider} />

          {/* Models */}
          <div>
            <div className="section-label mb-1.5">Models</div>
            <div className="space-y-1.5">
              {provider.models.map((model) => (
                <div key={model.id} className="rounded-md border border-border bg-surface-2/50 px-3 py-2">
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-xs font-medium">{model.label}</span>
                    <span className="font-mono text-[10px] text-fg-subtle">{model.id}</span>
                  </div>
                  <p className="mt-0.5 text-[11px] leading-relaxed text-fg-muted">{model.description}</p>
                  <p className="mt-0.5 text-[10px] text-fg-subtle">{model.pricing_note}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Key configuration */}
          <div className="grid gap-3 md:grid-cols-2">
            <Field
              label={provider.has_env_key ? `API key (from ${provider.capabilities.auth_env_var ?? "environment"})` : "API key"}
              hint={
                provider.has_env_key
                  ? "Set via environment variable — it takes precedence over a stored key."
                  : "Stored encrypted in the local database. Never sent to the browser in full."
              }
            >
              <div className="flex gap-2">
                <Input
                  type="password"
                  value={keyInput}
                  onChange={(e) => setKeyInput(e.target.value)}
                  placeholder={provider.key_masked || "Paste API key…"}
                  disabled={provider.has_env_key}
                />
                <Button onClick={saveKey} disabled={!keyInput.trim() || saving || provider.has_env_key}>
                  Save
                </Button>
              </div>
            </Field>
            <div className="flex flex-col justify-end gap-2">
              <div className="flex gap-2">
                <Button variant="secondary" onClick={runTest} disabled={testing}>
                  {testing ? <Spinner /> : <RefreshCw />} Test connection
                </Button>
                {!provider.is_default && !isMock ? (
                  <Button variant="ghost" onClick={makeDefault}>
                    Make default
                  </Button>
                ) : null}
                {provider.key_masked && !provider.has_env_key ? (
                  <Button variant="ghost" onClick={clearKey} disabled={saving}>
                    Remove key
                  </Button>
                ) : null}
              </div>
              {provider.last_test_at ? (
                <p className="text-[10px] text-fg-subtle">Last tested {formatDateTime(provider.last_test_at)}</p>
              ) : null}
            </div>
          </div>

          {message ? (
            <p className={cn(
              "flex items-start gap-1.5 rounded border px-2.5 py-2 text-xs leading-relaxed",
              provider.last_test_ok === false
                ? "border-danger/30 bg-danger/5 text-danger"
                : "border-ok/30 bg-ok/5 text-ok",
            )}>
              {provider.last_test_ok === false ? <XCircle className="mt-px size-3.5 shrink-0" /> : <CheckCircle2 className="mt-px size-3.5 shrink-0" />}
              {message}
            </p>
          ) : null}
          {error ? (
            <p className="rounded border border-danger/30 bg-danger/5 px-2.5 py-2 text-xs text-danger">{error}</p>
          ) : null}
          {provider.docs_url ? (
            <a
              href={provider.docs_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-xs text-accent hover:underline"
            >
              Provider documentation <ExternalLink className="size-3" />
            </a>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}

export default function Providers() {
  const { data: providers, isLoading } = useProviders()
  const [expanded, setExpanded] = useState<string | null>(null)

  if (isLoading) {
    return (
      <div className="flex h-full items-center justify-center">
        <Spinner className="size-5" />
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-4xl px-6 py-8">
      <div className="mb-6">
        <h2 className="text-lg font-semibold">AI providers</h2>
        <p className="mt-1 max-w-2xl text-sm leading-relaxed text-fg-muted">
          ProductForge sends your sketch and prompt to an external image-generation API. Configure
          at least one provider key, then pick the provider and model per generation in the Design
          Studio. Keys are stored encrypted and are never exposed to the browser.
        </p>
      </div>

      <div className="space-y-2.5">
        {(providers ?? []).map((provider) => (
          <ProviderCard
            key={provider.id}
            provider={provider}
            expanded={expanded === provider.id}
            onToggle={() => setExpanded(expanded === provider.id ? null : provider.id)}
          />
        ))}
      </div>

      <div className="mt-6 flex items-start gap-2 rounded-lg border border-border bg-surface-2/60 px-4 py-3 text-xs leading-relaxed text-fg-muted">
        <KeyRound className="mt-0.5 size-3.5 shrink-0 text-fg-subtle" />
        <span>
          Keys can also be provided via environment variables (REPLICATE_API_TOKEN, FAL_KEY,
          STABILITY_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY) — see{" "}
          <span className="font-mono text-[11px]">.env.example</span>. Environment keys take
          precedence over keys stored here.
        </span>
      </div>
    </div>
  )
}
