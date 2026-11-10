import { useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { Boxes, Plus, Search } from "lucide-react"
import { useProjects, useInvalidate } from "@/hooks/useApi"
import { createProject, deleteProject } from "@/services/api"
import { ApiError } from "@/types/api"
import { Button } from "@/components/ui/button"
import { Field, Input, Textarea } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Dialog, DialogContent, EmptyState, Spinner } from "@/components/ui/primitives"
import { PRODUCT_CATEGORIES, categoryLabel } from "@/lib/meta"
import { formatDateTime } from "@/lib/utils"

export default function Projects() {
  const [search, setSearch] = useState("")
  const [category, setCategory] = useState("all")
  const { data: projects, isLoading } = useProjects(search, category === "all" ? "" : category)
  const invalidate = useInvalidate()
  const navigate = useNavigate()

  const [dialogOpen, setDialogOpen] = useState(false)
  const [form, setForm] = useState({ name: "", description: "", category: "consumer_product" })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null)

  const create = async () => {
    setSaving(true)
    setError(null)
    try {
      const project = await createProject(form)
      invalidate("projects", "analytics")
      setDialogOpen(false)
      setForm({ name: "", description: "", category: "consumer_product" })
      navigate(`/projects/${project.id}`)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create project.")
    } finally {
      setSaving(false)
    }
  }

  const remove = async (id: string) => {
    try {
      await deleteProject(id)
      invalidate("projects", "analytics")
    } finally {
      setConfirmDelete(null)
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-6 py-8">
      <div className="mb-5 flex flex-wrap items-center gap-2.5">
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-fg-subtle" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search projects…"
            className="w-56 pl-8"
          />
        </div>
        <Select value={category} onValueChange={setCategory}>
          <SelectTrigger className="w-44">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All categories</SelectItem>
            {PRODUCT_CATEGORIES.map(([value, label]) => (
              <SelectItem key={value} value={value}>
                {label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Button className="ml-auto" onClick={() => setDialogOpen(true)}>
          <Plus /> New project
        </Button>
      </div>

      {isLoading ? (
        <div className="flex justify-center py-20">
          <Spinner className="size-5" />
        </div>
      ) : (projects?.length ?? 0) === 0 ? (
        <div className="rounded-lg border border-border bg-surface">
          <EmptyState
            icon={<Boxes />}
            title={search || category !== "all" ? "No matching projects" : "No projects yet"}
            description={
              search || category !== "all"
                ? "Try a different search or category filter."
                : "Create a project to organise sketches and renders around one product idea."
            }
            action={
              !search && category === "all" ? (
                <Button onClick={() => setDialogOpen(true)}>
                  <Plus /> New project
                </Button>
              ) : undefined
            }
          />
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {projects!.map((project) => (
            <div
              key={project.id}
              className="group relative rounded-lg border border-border bg-surface transition-colors hover:border-border-strong"
            >
              <Link to={`/projects/${project.id}`} className="block px-4 pb-4 pt-3.5">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="truncate text-sm font-semibold">{project.name}</h3>
                  <span className="shrink-0 rounded-sm border border-border bg-surface-2 px-1.5 py-px text-[10px] text-fg-muted">
                    {categoryLabel(project.category)}
                  </span>
                </div>
                <p className="mt-1 line-clamp-2 min-h-[32px] text-xs leading-relaxed text-fg-muted">
                  {project.description || "No description."}
                </p>
                <div className="mt-2.5 flex items-center justify-between text-[11px] text-fg-subtle">
                  <span className="tnum">
                    {project.sketch_count} sketch{project.sketch_count === 1 ? "" : "es"} ·{" "}
                    {project.render_count} render{project.render_count === 1 ? "" : "s"}
                  </span>
                  <span>{formatDateTime(project.updated_at)}</span>
                </div>
              </Link>
            </div>
          ))}
        </div>
      )}

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent title="New project">
          <div className="space-y-3.5">
            <Field label="Name">
              <Input
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="e.g. Cordless kettle redesign"
                autoFocus
              />
            </Field>
            <Field label="Category">
              <Select
                value={form.category}
                onValueChange={(v) => setForm({ ...form, category: v })}
              >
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
                placeholder="What is this product about?"
              />
            </Field>
            {error ? <p className="text-xs text-danger">{error}</p> : null}
            <div className="flex justify-end gap-2 pt-1">
              <Button variant="secondary" onClick={() => setDialogOpen(false)}>
                Cancel
              </Button>
              <Button onClick={create} disabled={!form.name.trim() || saving}>
                {saving ? <Spinner className="border-accent-fg/40 border-t-accent-fg" /> : <Plus />}
                Create project
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>

      <Dialog open={!!confirmDelete} onOpenChange={(open) => !open && setConfirmDelete(null)}>
        <DialogContent title="Delete project?">
          <p className="text-sm leading-relaxed text-fg-muted">
            The project will be removed. Its sketches and renders stay in Generation History but
            will no longer belong to a project.
          </p>
          <div className="mt-4 flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setConfirmDelete(null)}>
              Cancel
            </Button>
            <Button variant="danger" onClick={() => confirmDelete && remove(confirmDelete)}>
              Delete project
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
