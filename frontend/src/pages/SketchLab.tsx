import { useEffect, useMemo, useRef, useState } from "react"
import { Link } from "react-router-dom"
import { ImagePlus, RotateCcw, Upload, Wand2 } from "lucide-react"
import * as api from "@/services/api"
import type { ImageOut, PreprocessOp } from "@/types/api"
import { ApiError } from "@/types/api"
import { Button } from "@/components/ui/button"
import { Slider } from "@/components/ui/primitives"
import { EmptyState, Spinner, Tooltip } from "@/components/ui/primitives"
import { useInvalidate } from "@/hooks/useApi"
import { cn, formatBytes } from "@/lib/utils"

type AppliedOp = { op: string; params: Record<string, number> }

export default function SketchLab() {
  const invalidate = useInvalidate()
  const [sketch, setSketch] = useState<ImageOut | null>(null)
  const [ops, setOps] = useState<PreprocessOp[]>([])
  const [applied, setApplied] = useState<AppliedOp[]>([])
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [previewSize, setPreviewSize] = useState<{ width: number; height: number } | null>(null)
  const [busy, setBusy] = useState(false)
  const [, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [activeTool, setActiveTool] = useState<string | null>(null)
  const [, setToolParams] = useState<Record<string, number>>({})
  const [saveName, setSaveName] = useState("")
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    void api.listPreprocessOps().then(setOps).catch(() => setOps([]))
  }, [])

  useEffect(() => {
    // restore last selected sketch from library
    void api.listImages("sketch").then((images) => {
      if (images.length > 0) setSketch((current) => current ?? images[0])
    })
  }, [])

  const runPreview = useMemo(() => {
    let timer: number | undefined
    return (sourceId: string, opsToApply: AppliedOp[]) => {
      window.clearTimeout(timer)
      timer = window.setTimeout(async () => {
        setBusy(true)
        try {
          const result = await api.previewPreprocess(sourceId, opsToApply)
          setPreviewUrl(result.data_url)
          setPreviewSize({ width: result.width, height: result.height })
          setError(null)
        } catch (err) {
          setError(err instanceof ApiError ? err.message : "Preview failed.")
        } finally {
          setBusy(false)
        }
      }, 250)
    }
  }, [])

  useEffect(() => {
    if (!sketch) return
    if (applied.length === 0) {
      setPreviewUrl(null)
      setPreviewSize(null)
      return
    }
    runPreview(sketch.id, applied)
  }, [sketch, applied, runPreview])

  const addOp = (opName: string) => {
    const def = ops.find((o) => o.op === opName)
    if (!def) return
    const params: Record<string, number> = {}
    for (const [key, meta] of Object.entries(def.params)) {
      if (meta.default != null) params[key] = meta.default
    }
    setApplied((prev) => [...prev, { op: opName, params }])
  }

  const removeOp = (index: number) => setApplied((prev) => prev.filter((_, i) => i !== index))

  const updateParam = (index: number, key: string, value: number) =>
    setApplied((prev) =>
      prev.map((step, i) => (i === index ? { ...step, params: { ...step.params, [key]: value } } : step)),
    )

  const upload = async (file: File) => {
    setUploading(true)
    setError(null)
    try {
      const image = await api.uploadImage(file, "sketch")
      setSketch(image)
      setApplied([])
      invalidate("images")
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed.")
    } finally {
      setUploading(false)
    }
  }

  const applyAndSave = async () => {
    if (!sketch) return
    setBusy(true)
    try {
      const saved = await api.applyPreprocess(sketch.id, applied, saveName || undefined)
      setSketch(saved)
      setApplied([])
      setSaveName("")
      invalidate("images", "projects")
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save processed sketch.")
    } finally {
      setBusy(false)
    }
  }

  const activeDef = ops.find((o) => o.op === activeTool)

  return (
    <div className="flex h-full min-h-0">
      {/* Tool rail */}
      <aside className="flex w-56 shrink-0 flex-col overflow-y-auto border-r border-border bg-surface">
        <div className="section-label px-4 pb-1.5 pt-4">Tools</div>
        <div className="px-2 pb-4">
          {ops.map((op) => (
            <Tooltip key={op.op} label={op.description}>
              <button
                onClick={() => {
                  setActiveTool(op.op)
                  const params: Record<string, number> = {}
                  for (const [key, meta] of Object.entries(op.params)) {
                    if (meta.default != null) params[key] = meta.default
                  }
                  setToolParams(params)
                }}
                className={cn(
                  "block w-full rounded px-2.5 py-1.5 text-left text-sm text-fg-muted hover:bg-surface-2 hover:text-fg",
                  activeTool === op.op && "bg-surface-2 font-medium text-fg",
                )}
              >
                {op.label}
              </button>
            </Tooltip>
          ))}
        </div>
        {activeDef ? (
          <div className="border-t border-border px-4 py-3.5">
            <div className="mb-2 text-xs font-semibold">{activeDef.label}</div>
            <p className="mb-3 text-[11px] leading-relaxed text-fg-muted">{activeDef.description}</p>
            <Button size="sm" className="w-full" onClick={() => addOp(activeTool!)}>
              Add to pipeline
            </Button>
          </div>
        ) : null}
      </aside>

      {/* Canvas */}
      <div className="flex min-w-0 flex-1 flex-col p-5">
        {sketch ? (
          <>
            <div className="mb-3 flex items-center gap-2 text-xs text-fg-muted">
              <span className="tnum">
                {sketch.width} × {sketch.height} px · {formatBytes(sketch.size_bytes)}
              </span>
              {previewSize ? (
                <span className="tnum text-accent">
                  → {previewSize.width} × {previewSize.height} px
                </span>
              ) : null}
              <Button variant="secondary" size="sm" className="ml-auto" onClick={() => inputRef.current?.click()}>
                <Upload /> Load sketch
              </Button>
            </div>

            <div className="grid min-h-0 flex-1 grid-cols-2 gap-3">
              {/* Before */}
              <div className="flex min-h-0 flex-col">
                <div className="section-label mb-1.5">Original</div>
                <div className="image-checker flex min-h-0 flex-1 items-center justify-center overflow-hidden rounded-md border border-border bg-surface">
                  <img src={sketch.url} alt="Original sketch" className="max-h-full max-w-full object-contain" />
                </div>
              </div>
              {/* After */}
              <div className="flex min-h-0 flex-col">
                <div className="section-label mb-1.5 flex items-center gap-2">
                  Processed
                  {busy ? <Spinner className="size-3" /> : null}
                </div>
                <div className="image-checker flex min-h-0 flex-1 items-center justify-center overflow-hidden rounded-md border border-border bg-surface">
                  {previewUrl ? (
                    <img src={previewUrl} alt="Processed sketch" className="max-h-full max-w-full object-contain" />
                  ) : (
                    <p className="px-6 text-center text-xs text-fg-subtle">
                      Add operations from the left rail — the live preview appears here.
                    </p>
                  )}
                </div>
              </div>
            </div>

            {error ? (
              <p className="mt-3 rounded border border-danger/30 bg-danger/5 px-3 py-2 text-xs text-danger">{error}</p>
            ) : null}

            <div className="mt-3 flex items-center gap-2">
              <input
                value={saveName}
                onChange={(e) => setSaveName(e.target.value)}
                placeholder="Processed sketch name (optional)"
                className="h-8 w-64 rounded border border-border bg-surface px-2.5 text-sm placeholder:text-fg-subtle hover:border-border-strong focus:border-accent focus:outline-none"
              />
              <Button onClick={applyAndSave} disabled={applied.length === 0 || busy}>
                <Wand2 /> Save as new sketch
              </Button>
              <Button variant="secondary" onClick={() => setApplied([])} disabled={applied.length === 0}>
                <RotateCcw /> Reset
              </Button>
            </div>
          </>
        ) : (
          <div className="flex flex-1 items-center justify-center">
            <div className="rounded-lg border border-border bg-surface">
              <EmptyState
                icon={<ImagePlus />}
                title="No sketch loaded"
                description="Load a sketch to start preprocessing — crop, clean the background, extract edges, and export a generation-ready version."
                action={
                  <Button onClick={() => inputRef.current?.click()}>
                    <Upload /> Upload sketch
                  </Button>
                }
              />
            </div>
          </div>
        )}
        <input
          ref={inputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0]
            if (file) void upload(file)
            e.target.value = ""
          }}
        />
      </div>

      {/* Pipeline */}
      <aside className="flex w-64 shrink-0 flex-col overflow-y-auto border-l border-border bg-surface">
        <div className="section-label px-4 pb-1.5 pt-4">Pipeline ({applied.length})</div>
        <div className="flex-1 space-y-2 px-3 pb-4">
          {applied.length === 0 ? (
            <p className="px-1 pt-2 text-xs leading-relaxed text-fg-subtle">
              Operations run top to bottom. Tip: “Edge detection (Canny)” produces the clean line
              maps that canny-conditioned models expect —{" "}
              <Link to="/providers" className="text-accent hover:underline">
                see provider capabilities
              </Link>
              .
            </p>
          ) : (
            applied.map((step, index) => {
              const def = ops.find((o) => o.op === step.op)
              return (
                <div key={index} className="rounded-md border border-border bg-surface-2/60 px-3 py-2.5">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="text-xs font-semibold">
                      {index + 1}. {def?.label ?? step.op}
                    </span>
                    <button
                      onClick={() => removeOp(index)}
                      className="text-fg-subtle hover:text-danger"
                      aria-label="Remove step"
                    >
                      ✕
                    </button>
                  </div>
                  <div className="space-y-2.5">
                    {Object.entries(def?.params ?? {}).map(([key, meta]) => (
                      <div key={key}>
                        <div className="mb-1 flex items-center justify-between text-[11px] text-fg-muted">
                          <span className="capitalize">{key.replace(/_/g, " ")}</span>
                          <span className="tnum">{step.params[key] ?? meta.default ?? "—"}</span>
                        </div>
                        <Slider
                          value={[step.params[key] ?? meta.default ?? 0]}
                          min={meta.min ?? 0}
                          max={meta.max ?? 100}
                          step={meta.type === "integer" ? 1 : 0.1}
                          onValueChange={([v]) => updateParam(index, key, v)}
                        />
                      </div>
                    ))}
                  </div>
                </div>
              )
            })
          )}
        </div>
        {applied.length > 0 ? (
          <div className="border-t border-border px-4 py-3 text-[11px] text-fg-subtle">
            {applied.length} operation{applied.length === 1 ? "" : "s"} · live preview active
          </div>
        ) : null}
      </aside>
    </div>
  )
}
