import { useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import { ArrowLeft, ImagePlus, Pencil } from "lucide-react"
import { useGenerations, useInvalidate, useProject } from "@/hooks/useApi"
import { updateProject } from "@/services/api"
import type { Generation } from "@/types/api"
import { Button } from "@/components/ui/button"
import { Field, Input, Textarea } from "@/components/ui/input"
import { Dialog, DialogContent, EmptyState, Spinner } from "@/components/ui/primitives"
import { StatusBadge, categoryLabel, PRODUCT_CATEGORIES } from "@/lib/meta"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { formatDateTime } from "@/lib/utils"

export default function ProjectDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { data: project, isLoading } = useProject(id)
  const { data: gens } = useGenerations({ project_id: id, limit: 100 })
  const invalidate = useInvalidate()

  const [editOpen, setEditOpen] = useState(false)
  const [form, setForm] = useState({ name: "", description: "", category: "other" })
  const [preview, setPreview] = useState<string | null>(null)

  if (isLoading || !project) {
    return (
      <div className="flex h-full items-center justify-center">
        <Spinner className="size-5" />
      </div>
    )
  }

  const save = async () => {
    await updateProject(project.id, form)
    invalidate("project", "projects")
    setEditOpen(false)
  }

  const allImages = [
    ...project.sketches.map((i) => ({ image: i, kind: "Sketch" as const })),
    ...project.renders.map((i) => ({ image: i, kind: "Render" as const })),
  ]

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      {/* Header */}
      <div className="mb-6 flex items-start justify-between gap-4">
        <div className="min-w-0">
          <Link to="/projects" className="mb-1 inline-flex items-center gap-1 text-xs text-fg-muted hover:text-fg">
            <ArrowLeft className="size-3" /> All projects
          </Link>
          <h2 className="text-2xl font-semibold tracking-tight">{project.name}</h2>
          <p className="mt-1 max-w-2xl text-sm leading-relaxed text-fg-muted">
            {project.description || "No description."}
          </p>
          <div className="mt-2 flex items-center gap-2 text-xs text-fg-subtle">
            <span className="rounded-sm border border-border bg-surface-2 px-1.5 py-px text-[10px] text-fg-muted">
              {categoryLabel(project.category)}
            </span>
            <span>Updated {formatDateTime(project.updated_at)}</span>
          </div>
        </div>
        <div className="flex shrink-0 gap-2">
          <Button
            variant="secondary"
            onClick={() => {
              setForm({ name: project.name, description: project.description, category: project.category })
              setEditOpen(true)
            }}
          >
            <Pencil /> Edit
          </Button>
          <Button onClick={() => navigate("/studio")}>
            <ImagePlus /> Open Studio
          </Button>
        </div>
      </div>

      {/* Gallery */}
      {allImages.length === 0 ? (
        <div className="rounded-lg border border-border bg-surface">
          <EmptyState
            title="Nothing here yet"
            description="Upload a sketch in the Design Studio and generate renders — everything for this project collects here."
            action={
              <Button onClick={() => navigate("/studio")}>
                <ImagePlus /> Open Design Studio
              </Button>
            }
          />
        </div>
      ) : (
        <>
          <h3 className="section-label mb-2.5">Sketches ({project.sketches.length})</h3>
          {project.sketches.length === 0 ? (
            <p className="mb-6 text-sm text-fg-muted">No sketches uploaded to this project yet.</p>
          ) : (
            <div className="mb-8 grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
              {project.sketches.map((img) => (
                <button
                  key={img.id}
                  onClick={() => setPreview(img.url)}
                  className="image-checker group aspect-square overflow-hidden rounded-md border border-border bg-surface hover:border-border-strong"
                >
                  <img
                    src={img.url}
                    alt={img.original_filename}
                    className="size-full object-cover transition-transform group-hover:scale-[1.02]"
                  />
                </button>
              ))}
            </div>
          )}

          <h3 className="section-label mb-2.5">Renders ({project.renders.length})</h3>
          {project.renders.length === 0 ? (
            <p className="text-sm text-fg-muted">No renders generated for this project yet.</p>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
              {project.renders.map((img) => (
                <button
                  key={img.id}
                  onClick={() => setPreview(img.url)}
                  className="image-checker group aspect-square overflow-hidden rounded-md border border-border bg-surface hover:border-border-strong"
                >
                  <img
                    src={img.url}
                    alt={img.original_filename}
                    className="size-full object-cover transition-transform group-hover:scale-[1.02]"
                  />
                </button>
              ))}
            </div>
          )}
        </>
      )}

      {/* Generation history for this project */}
      {gens && gens.items.length > 0 ? (
        <div className="mt-10">
          <h3 className="section-label mb-2.5">Generation runs</h3>
          <div className="overflow-hidden rounded-lg border border-border bg-surface">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-[11px] uppercase tracking-[0.08em] text-fg-subtle">
                  <th className="px-4 py-2.5 font-medium">Name</th>
                  <th className="px-4 py-2.5 font-medium">Status</th>
                  <th className="px-4 py-2.5 font-medium">Provider</th>
                  <th className="px-4 py-2.5 text-right font-medium">Date</th>
                </tr>
              </thead>
              <tbody>
                {gens.items.map((g: Generation) => (
                  <tr key={g.id} className="border-b border-border last:border-0 hover:bg-surface-2">
                    <td className="max-w-[260px] truncate px-4 py-2.5">{g.name}</td>
                    <td className="px-4 py-2.5">
                      <StatusBadge status={g.status} />
                    </td>
                    <td className="px-4 py-2.5 capitalize text-fg-muted">
                      {g.provider} · {g.model}
                    </td>
                    <td className="px-4 py-2.5 text-right text-fg-muted">{formatDateTime(g.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}

      {/* Image preview dialog */}
      <Dialog open={!!preview} onOpenChange={(open) => !open && setPreview(null)}>
        <DialogContent title="Preview" wide>
          {preview ? (
            <div className="image-checker flex max-h-[70vh] items-center justify-center overflow-hidden rounded-md border border-border">
              <img src={preview} alt="Preview" className="max-h-[70vh] max-w-full object-contain" />
            </div>
          ) : null}
        </DialogContent>
      </Dialog>

      {/* Edit dialog */}
      <Dialog open={editOpen} onOpenChange={setEditOpen}>
        <DialogContent title="Edit project">
          <div className="space-y-3.5">
            <Field label="Name">
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </Field>
            <Field label="Category">
              <Select value={form.category} onValueChange={(v) => setForm({ ...form, category: v })}>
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
            <Field label="Description">
              <Textarea
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
              />
            </Field>
            <div className="flex justify-end gap-2 pt-1">
              <Button variant="secondary" onClick={() => setEditOpen(false)}>
                Cancel
              </Button>
              <Button onClick={save} disabled={!form.name.trim()}>
                Save changes
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
