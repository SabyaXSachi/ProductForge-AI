import { useCallback, useEffect, useRef, useState } from "react"
import { Link } from "react-router-dom"
import {
  ArrowLeftRight,
  Download,
  Images,
  Lightbulb,
  Package,
  Play,
  Plug,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  Upload,
  Wand2,
  X,
} from "lucide-react"
import * as api from "@/services/api"
import type { Generation, GenerationSettings, ImageOut, ProviderInfo } from "@/types/api"
import { ApiError } from "@/types/api"
import { Button } from "@/components/ui/button"
import { Field, Input, Textarea } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { EmptyState, Slider, Spinner, Tooltip } from "@/components/ui/primitives"
import { useInvalidate, useProjects, useProviders } from "@/hooks/useApi"
import { PRODUCT_CATEGORIES } from "@/lib/meta"
import { cn, formatBytes, formatDuration } from "@/lib/utils"

const ASPECTS: Record<string, [number, number]> = {
  "1:1": [1024, 1024],
  "4:3": [1200, 900],
  "3:4": [900, 1200],
  "16:9": [1360, 765],
  "9:16": [765, 1360],
  "3:2": [1200, 800],
  "2:3": [800, 1200],
}

const DEFAULTS: GenerationSettings = {
  product_category: "consumer_product",
  product_name: "",
  material: "",
  colour: "",
  finish: "",
  lighting: "neutral studio lighting",
  background: "clean light grey studio background",
  camera_angle: "three-quarter view",
  style: "photorealistic product render",
  prompt: "",
  negative_prompt: "",
  auto_enhance_prompt: true,
  aspect_ratio: "1:1",
  width: 1024,
  height: 1024,
  num_outputs: 1,
  quality: "standard",
  seed: null,
  strength: null,
  extra: {},
}

const LIGHTING = [
  "neutral studio lighting",
  "soft diffused lighting",
  "dramatic side lighting",
  "bright showroom lighting",
  "warm ambient lighting",
  "three-point studio lighting",
]
const BACKGROUNDS = [
  "clean light grey studio background",
  "pure white background",
  "dark charcoal background",
  "warm wooden surface with soft background",
  "concrete surface with neutral backdrop",
  "gradient studio backdrop",
]
const CAMERA = [
  "three-quarter view",
  "front view",
  "side profile view",
  "top-down view",
  "45-degree high angle",
  "close-up detail view",
]
/* ------------------------------------------------------------------ */
/* Left: sketch workspace                                             */
/* ------------------------------------------------------------------ */

function SketchPanel({
  sketch,
  onUpload,
  onRemove,
  busy,
}: {
  sketch: ImageOut | null
  onUpload: (file: File) => void
  onRemove: () => void
  busy: boolean
}) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  return (
    <div className="flex h-full flex-col">
      <div className="section-label mb-2 flex items-center justify-between px-0.5">
        <span>1 · Sketch</span>
        {sketch ? (
          <button
            onClick={onRemove}
            className="flex items-center gap-1 text-[11px] font-normal normal-case tracking-normal text-fg-subtle hover:text-danger"
          >
            <Trash2 className="size-3" /> Remove
          </button>
        ) : null}
      </div>

      {sketch ? (
        <div className="flex min-h-0 flex-1 flex-col">
          <div className="image-checker flex min-h-0 flex-1 items-center justify-center overflow-hidden rounded-md border border-border">
            <img src={sketch.url} alt="Sketch" className="max-h-full max-w-full object-contain" />
          </div>
          <div className="mt-2 flex items-center justify-between text-[11px] text-fg-muted">
            <span className="tnum">
              {sketch.width} × {sketch.height} px · {formatBytes(sketch.size_bytes)}
            </span>
            <span className="flex items-center gap-2">
              <Tooltip label="Clean up and enhance the sketch">
                <Link to="/sketch-lab" className="flex items-center gap-1 text-accent hover:underline">
                  <Wand2 className="size-3" /> Sketch Lab
                </Link>
              </Tooltip>
            </span>
          </div>
          <Button variant="secondary" size="sm" className="mt-2" onClick={() => inputRef.current?.click()}>
            <Upload /> Replace sketch
          </Button>
        </div>
      ) : (
        <div
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragging(false)
            const file = e.dataTransfer.files?.[0]
            if (file) onUpload(file)
          }}
          className={cn(
            "flex flex-1 cursor-pointer flex-col items-center justify-center rounded-md border border-dashed px-4 text-center transition-colors",
            dragging ? "border-accent bg-accent-soft/40" : "border-border-strong bg-surface hover:bg-surface-2",
          )}
        >
          {busy ? (
            <Spinner />
          ) : (
            <>
              <Upload className="mb-2 size-6 stroke-[1.4] text-fg-subtle" />
              <p className="text-sm font-medium">Upload a product sketch</p>
              <p className="mt-1 text-xs leading-relaxed text-fg-muted">
                Drag & drop or click to browse.
                <br />
                JPG, PNG or WebP — up to 20 MB.
              </p>
            </>
          )}
        </div>
      )}
      <input
        ref={inputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0]
          if (file) onUpload(file)
          e.target.value = ""
        }}
      />
    </div>
  )
}

/* ------------------------------------------------------------------ */
/* Center: result workspace                                           */
/* ------------------------------------------------------------------ */

function ResultPanel({
  generation,
  sketch,
  progressNote,
}: {
  generation: Generation | null
  sketch: ImageOut | null
  progressNote: string
}) {
  const [compare, setCompare] = useState<"result" | "split">("result")
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null)
  const outputs = generation?.outputs ?? []
  const activeIndex = selectedIndex != null && selectedIndex < outputs.length ? selectedIndex : outputs.length - 1
  const active = outputs[activeIndex] ?? null

  // Reset selection whenever a different generation is shown
  useEffect(() => {
    setSelectedIndex(null)
  }, [generation?.id])

  const running = generation && (generation.status === "pending" || generation.status === "processing")

  const download = (url: string, name: string) => {
    const a = document.createElement("a")
    a.href = url
    a.download = name
    a.click()
  }

  return (
    <div className="flex h-full flex-col">
      <div className="section-label mb-2 flex items-center justify-between px-0.5">
        <span>2 · Result</span>
        {outputs.length > 0 ? (
          <div className="flex items-center gap-1 text-[11px] font-normal normal-case tracking-normal">
            <Tooltip label={compare === "result" ? "Show sketch beside result" : "Show result only"}>
              <button
                onClick={() => setCompare(compare === "result" ? "split" : "result")}
                className="flex items-center gap-1 text-fg-subtle hover:text-fg"
              >
                <ArrowLeftRight className="size-3" />
                {compare === "result" ? "Compare" : "Result only"}
              </button>
            </Tooltip>
          </div>
        ) : null}
      </div>

      <div className="image-checker relative flex min-h-0 flex-1 items-center justify-center overflow-hidden rounded-md border border-border bg-surface">
        {running ? (
          <div className="flex flex-col items-center gap-3 px-6 text-center">
            <Spinner className="size-6" />
            <div className="text-sm font-medium">Generating render…</div>
            <div className="text-xs text-fg-muted">{progressNote || "Contacting provider"}</div>
            <div className="text-[11px] text-fg-subtle">
              Real API request in progress — this can take up to a minute.
            </div>
          </div>
        ) : generation?.status === "failed" ? (
          <div className="max-w-sm px-6 text-center">
            <div className="mx-auto mb-3 flex size-10 items-center justify-center rounded-full bg-danger/10">
              <X className="size-5 text-danger" />
            </div>
            <div className="text-sm font-medium">Generation failed</div>
            <p className="mt-1.5 text-xs leading-relaxed text-fg-muted">{generation.error}</p>
            {generation.error_code === "missing_api_key" ? (
              <Link to="/providers" className="mt-3 inline-block text-xs text-accent hover:underline">
                Open AI Providers to add a key →
              </Link>
            ) : null}
          </div>
        ) : active ? (
          compare === "split" && sketch ? (
            <div className="grid h-full w-full grid-cols-2 gap-px bg-border">
              <div className="image-checker flex items-center justify-center bg-surface">
                <img src={sketch.url} alt="Sketch" className="max-h-full max-w-full object-contain p-2" />
                <span className="section-label absolute left-3 top-3 rounded-sm bg-surface/90 px-1.5 py-0.5">
                  Sketch
                </span>
              </div>
              <div className="image-checker flex items-center justify-center bg-surface">
                <img
                  src={active.url}
                  alt="Render"
                  className="max-h-full max-w-full object-contain p-2"
                />
                <span className="section-label absolute right-3 top-3 rounded-sm bg-surface/90 px-1.5 py-0.5">
                  Render
                </span>
              </div>
            </div>
          ) : (
            <img src={active.url} alt="Generated render" className="max-h-full max-w-full object-contain" />
          )
        ) : (
          <EmptyState
            icon={<Images />}
            title="No render yet"
            description="Upload a sketch on the left, adjust the design settings on the right, then generate. The result appears here."
            className="h-full"
          />
        )}

        {/* status ribbon */}
        {generation?.status === "succeeded" && generation.duration_ms ? (
          <div className="absolute bottom-2.5 right-2.5 flex items-center gap-2 rounded border border-border bg-surface/95 px-2 py-1 text-[11px] text-fg-muted">
            <span className="tnum">{formatDuration(generation.duration_ms)}</span>
            {generation.cost_estimate != null ? (
              <span className="tnum">≈ ${generation.cost_estimate.toFixed(3)}</span>
            ) : null}
            <span className="capitalize">{generation.provider}</span>
          </div>
        ) : null}
      </div>

      {/* Output strip + actions */}
      {outputs.length > 0 && generation?.status === "succeeded" ? (
        <div className="mt-2.5 flex items-center gap-2">
          {outputs.length > 1 ? (
            <div className="flex gap-1.5 overflow-x-auto py-0.5">
              {outputs.map((img, i) => (
                <button
                  key={img.id}
                  onClick={() => setSelectedIndex(i)}
                  className={cn(
                    "image-checker size-12 shrink-0 overflow-hidden rounded border",
                    active?.id === img.id ? "border-accent ring-1 ring-accent" : "border-border hover:border-border-strong",
                  )}
                >
                  <img src={img.url} alt={`Output ${i + 1}`} className="size-full object-cover" />
                </button>
              ))}
            </div>
          ) : (
            <div className="text-xs text-fg-muted">
              {active ? `${active.width} × ${active.height} px` : ""}
            </div>
          )}
          <div className="ml-auto flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => active && download(active.url, `productforge-render-${active.id}.png`)}
            >
              <Download /> Download
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  )
}

/* ------------------------------------------------------------------ */
/* Right: design settings                                             */
/* ------------------------------------------------------------------ */

function SettingsGroup({
  icon,
  title,
  children,
}: {
  icon: React.ReactNode
  title: string
  children: React.ReactNode
}) {
  return (
    <div className="border-b border-border px-4 py-3.5 last:border-b-0">
      <div className="mb-2.5 flex items-center gap-2">
        <span className="text-fg-subtle [&_svg]:size-3.5">{icon}</span>
        <span className="text-xs font-semibold uppercase tracking-[0.07em] text-fg-muted">{title}</span>
      </div>
      <div className="space-y-3">{children}</div>
    </div>
  )
}

function SettingsPanel({
  settings,
  setSettings,
  providers,
  providerId,
  setProviderId,
  modelId,
  setModelId,
  hasSketch,
  onGenerate,
  generating,
  error,
  projectId,
  setProjectId,
}: {
  settings: GenerationSettings
  setSettings: (s: GenerationSettings) => void
  providers: ProviderInfo[]
  providerId: string
  setProviderId: (id: string) => void
  modelId: string
  setModelId: (id: string) => void
  hasSketch: boolean
  onGenerate: () => void
  generating: boolean
  error: string | null
  projectId: string
  setProjectId: (id: string) => void
}) {
  const { data: projects } = useProjects()
  const provider = providers.find((p) => p.id === providerId)
  const model = provider?.models.find((m) => m.id === modelId)
  const caps = { ...provider?.capabilities, ...model?.capabilities }
  const seedSupported = caps.seed === true
  const strengthSupported = caps.strength === true
  const negativeSupported = caps.negative_prompt === true
  const maxOutputs = Number(caps.num_outputs_max ?? 1)
  const isMock = providerId === "mock"

  const set = <K extends keyof GenerationSettings>(key: K, value: GenerationSettings[K]) =>
    setSettings({ ...settings, [key]: value })

  return (
    <div className="flex h-full flex-col">
      <div className="section-label mb-2 px-0.5">3 · Design settings</div>

      <div className="min-h-0 flex-1 overflow-y-auto rounded-md border border-border bg-surface">
        <SettingsGroup icon={<Package />} title="Product">
          <Field label="Category">
            <Select value={settings.product_category} onValueChange={(v) => set("product_category", v)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {PRODUCT_CATEGORIES.map(([value, label]) => (
                  <SelectItem key={value} value={value}>
                    {label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          <Field label="Product name">
            <Input
              value={settings.product_name}
              onChange={(e) => set("product_name", e.target.value)}
              placeholder="e.g. Cordless kettle"
            />
          </Field>
          <Field label="Project">
            <Select value={projectId || "none"} onValueChange={(v) => setProjectId(v === "none" ? "" : v)}>
              <SelectTrigger>
                <SelectValue placeholder="No project" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="none">No project</SelectItem>
                {(projects ?? []).map((p) => (
                  <SelectItem key={p.id} value={p.id}>
                    {p.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
        </SettingsGroup>

        <SettingsGroup icon={<Sparkles />} title="Appearance">
          <Field label="Material">
            <Input
              value={settings.material}
              onChange={(e) => set("material", e.target.value)}
              placeholder="e.g. brushed aluminium"
              list="pf-materials"
            />
            <datalist id="pf-materials">
              <option value="Stainless Steel" />
              <option value="Aluminium" />
              <option value="Walnut Wood" />
              <option value="Matte Ceramic" />
              <option value="Tempered Glass" />
              <option value="Carbon Fibre" />
              <option value="Full-Grain Leather" />
              <option value="ABS Plastic" />
            </datalist>
          </Field>
          <div className="grid grid-cols-2 gap-2.5">
            <Field label="Colour">
              <Input
                value={settings.colour}
                onChange={(e) => set("colour", e.target.value)}
                placeholder="e.g. matte black"
              />
            </Field>
            <Field label="Finish">
              <Input
                value={settings.finish}
                onChange={(e) => set("finish", e.target.value)}
                placeholder="e.g. satin"
              />
            </Field>
          </div>
        </SettingsGroup>

        <SettingsGroup icon={<Lightbulb />} title="Presentation">
          <Field label="Lighting">
            <Select value={settings.lighting} onValueChange={(v) => set("lighting", v)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {LIGHTING.map((v) => (
                  <SelectItem key={v} value={v}>
                    {v}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          <Field label="Background">
            <Select value={settings.background} onValueChange={(v) => set("background", v)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {BACKGROUNDS.map((v) => (
                  <SelectItem key={v} value={v}>
                    {v}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          <Field label="Camera angle">
            <Select value={settings.camera_angle} onValueChange={(v) => set("camera_angle", v)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {CAMERA.map((v) => (
                  <SelectItem key={v} value={v}>
                    {v}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
        </SettingsGroup>

        <SettingsGroup icon={<Wand2 />} title="Prompt">
          <Field label="Additional prompt" hint="Added on top of the automatic description.">
            <Textarea
              value={settings.prompt}
              onChange={(e) => set("prompt", e.target.value)}
              placeholder="e.g. emphasise the knurled grip and the curved spout"
              className="min-h-[56px]"
            />
          </Field>
          {negativeSupported ? (
            <Field label="Avoid (negative prompt)">
              <Textarea
                value={settings.negative_prompt}
                onChange={(e) => set("negative_prompt", e.target.value)}
                placeholder="Things to avoid in the render"
                className="min-h-[44px]"
              />
            </Field>
          ) : null}
        </SettingsGroup>

        <SettingsGroup icon={<Plug />} title="AI provider">
          <Field label="Provider">
            <Select value={providerId} onValueChange={setProviderId}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {providers.map((p) => (
                  <SelectItem key={p.id} value={p.id}>
                    <span className="flex items-center gap-2">
                      {p.name}
                      {!p.configured ? <span className="text-[10px] text-warn">no key</span> : null}
                    </span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          <Field label="Model">
            <Select value={modelId} onValueChange={setModelId}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {(provider?.models ?? []).map((m) => (
                  <SelectItem key={m.id} value={m.id}>
                    {m.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          {model ? (
            <p className="text-[11px] leading-relaxed text-fg-subtle">
              {model.description} <span className="text-fg-subtle/80">{model.pricing_note}</span>
            </p>
          ) : null}
          {!provider?.configured && !isMock ? (
            <div className="rounded border border-warn/30 bg-warn/5 px-2.5 py-2 text-[11px] leading-relaxed text-warn">
              No API key configured for {provider?.name}.{" "}
              <Link to="/providers" className="underline">
                Add one on the AI Providers page
              </Link>
              .
            </div>
          ) : null}
          {isMock ? (
            <div className="rounded border border-border bg-surface-2 px-2.5 py-2 text-[11px] leading-relaxed text-fg-muted">
              Offline test provider — produces clearly-labelled placeholder images, not real AI renders.
            </div>
          ) : null}
        </SettingsGroup>

        <SettingsGroup icon={<SlidersHorizontal />} title="Output">
          <div className="grid grid-cols-2 gap-2.5">
            <Field label="Aspect ratio">
              <Select
                value={settings.aspect_ratio}
                onValueChange={(v) => {
                  const [w, h] = ASPECTS[v] ?? ASPECTS["1:1"]
                  setSettings({ ...settings, aspect_ratio: v, width: w, height: h })
                }}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {Object.keys(ASPECTS).map((a) => (
                    <SelectItem key={a} value={a}>
                      {a}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </Field>
            <Field label="Quality">
              <Select
                value={settings.quality}
                onValueChange={(v) => set("quality", v as GenerationSettings["quality"])}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="draft">Draft</SelectItem>
                  <SelectItem value="standard">Standard</SelectItem>
                  <SelectItem value="high">High</SelectItem>
                </SelectContent>
              </Select>
            </Field>
          </div>
          {maxOutputs > 1 ? (
            <Field label={`Variations — ${settings.num_outputs}`}>
              <Slider
                value={[settings.num_outputs]}
                min={1}
                max={maxOutputs}
                step={1}
                onValueChange={([v]) => set("num_outputs", v)}
              />
            </Field>
          ) : null}
          {seedSupported ? (
            <Field label="Seed (optional)" hint="Set for reproducible results; leave empty for random.">
              <Input
                type="number"
                value={settings.seed ?? ""}
                onChange={(e) => set("seed", e.target.value === "" ? null : Number(e.target.value))}
                placeholder="random"
                className="tnum"
              />
            </Field>
          ) : null}
          {strengthSupported ? (
            <Field
              label={`Sketch influence — ${settings.strength ?? 0.7}`}
              hint="Higher values follow the sketch more strictly."
            >
              <Slider
                value={[settings.strength ?? 0.7]}
                min={0.3}
                max={1}
                step={0.05}
                onValueChange={([v]) => set("strength", v)}
              />
            </Field>
          ) : null}
        </SettingsGroup>
      </div>

      <div className="mt-3">
        {error ? (
          <p className="mb-2 rounded border border-danger/30 bg-danger/5 px-2.5 py-2 text-xs leading-relaxed text-danger">
            {error}
          </p>
        ) : null}
        <Button size="lg" className="w-full" disabled={!hasSketch || generating} onClick={onGenerate}>
          {generating ? <Spinner className="border-accent-fg/40 border-t-accent-fg" /> : <Play />}
          {generating ? "Generating…" : "Generate render"}
        </Button>
        {!hasSketch ? (
          <p className="mt-1.5 text-center text-[11px] text-fg-subtle">Upload a sketch to enable generation.</p>
        ) : null}
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------ */
/* Page                                                               */
/* ------------------------------------------------------------------ */

export default function DesignStudio() {
  const invalidate = useInvalidate()
  const { data: providers = [] } = useProviders()

  const [sketch, setSketch] = useState<ImageOut | null>(null)
  const [uploading, setUploading] = useState(false)
  const [settings, setSettings] = useState<GenerationSettings>(DEFAULTS)
  const [providerId, setProviderId] = useState("")
  const [modelId, setModelId] = useState("")
  const [projectId, setProjectId] = useState("")
  const [activeGeneration, setActiveGeneration] = useState<Generation | null>(null)
  const [progressNote, setProgressNote] = useState("")
  const [generateError, setGenerateError] = useState<string | null>(null)

  // Pick sensible provider/model defaults once providers load
  useEffect(() => {
    if (!providers.length) return
    if (!providerId || !providers.some((p) => p.id === providerId)) {
      const preferred = providers.find((p) => p.configured && p.id !== "mock") ?? providers[0]
      setProviderId(preferred.id)
      setModelId(preferred.default_model ?? preferred.models.find((m) => m.is_default)?.id ?? preferred.models[0]?.id ?? "")
    }
  }, [providers, providerId])

  useEffect(() => {
    const provider = providers.find((p) => p.id === providerId)
    if (provider && !provider.models.some((m) => m.id === modelId)) {
      setModelId(provider.default_model ?? provider.models.find((m) => m.is_default)?.id ?? provider.models[0]?.id ?? "")
    }
  }, [providerId, providers, modelId])

  const upload = useCallback(
    async (file: File) => {
      setUploading(true)
      setGenerateError(null)
      try {
        const image = await api.uploadImage(file, "sketch", projectId || null)
        setSketch(image)
        invalidate("images")
      } catch (err) {
        setGenerateError(err instanceof ApiError ? err.message : "Upload failed.")
      } finally {
        setUploading(false)
      }
    },
    [projectId, invalidate],
  )

  const generate = useCallback(async () => {
    if (!sketch) return
    setGenerateError(null)
    try {
      const gen = await api.createGeneration({
        project_id: projectId || null,
        sketch_image_id: sketch.id,
        provider: providerId,
        model: modelId,
        settings,
      })
      setProgressNote("Queued")
      setActiveGeneration(gen)
      invalidate("generations", "analytics")
    } catch (err) {
      setGenerateError(err instanceof ApiError ? err.message : "Could not start generation.")
    }
  }, [sketch, projectId, providerId, modelId, settings, invalidate])

  // Poll active generation
  const activeId = activeGeneration?.id
  useEffect(() => {
    if (!activeId) return
    let cancelled = false
    let timer: number | undefined
    const tick = async () => {
      try {
        const [status, full] = await Promise.all([
          api.getGenerationStatus(activeId),
          api.getGeneration(activeId),
        ])
        if (cancelled) return
        setProgressNote(status.progress_note)
        setActiveGeneration(full)
        if (status.status === "pending" || status.status === "processing") {
          timer = window.setTimeout(tick, 1500)
        } else {
          invalidate("generations", "analytics", "projects")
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
  }, [activeId, invalidate])

  const generating =
    !!activeGeneration && (activeGeneration.status === "pending" || activeGeneration.status === "processing")

  return (
    <div className="grid h-full min-h-0 grid-cols-[300px_minmax(0,1fr)_320px] gap-4 p-4">
      <SketchPanel
        sketch={sketch}
        onUpload={upload}
        onRemove={() => setSketch(null)}
        busy={uploading}
      />
      <div className="min-w-0">
        <ResultPanel generation={activeGeneration} sketch={sketch} progressNote={progressNote} />
      </div>
      <SettingsPanel
        settings={settings}
        setSettings={setSettings}
        providers={providers}
        providerId={providerId}
        setProviderId={setProviderId}
        modelId={modelId}
        setModelId={setModelId}
        hasSketch={!!sketch}
        onGenerate={generate}
        generating={generating}
        error={generateError}
        projectId={projectId}
        setProjectId={setProjectId}
      />
    </div>
  )
}
