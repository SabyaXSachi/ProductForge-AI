import { useState } from "react"
import { Plus, Search } from "lucide-react"
import { useInvalidate, useMaterials } from "@/hooks/useApi"
import { createMaterial, deleteMaterial, updateMaterial } from "@/services/api"
import type { Material } from "@/types/api"
import { ApiError } from "@/types/api"
import { Button } from "@/components/ui/button"
import { Field, Input, Textarea } from "@/components/ui/input"
import { Dialog, DialogContent, EmptyState, Spinner } from "@/components/ui/primitives"
import { cn } from "@/lib/utils"

const MATERIAL_CATEGORIES = [
  "wood", "metal", "plastic", "glass", "ceramic", "fabric", "leather",
  "composite", "mineral", "polymer", "general",
]

const EMPTY_FORM = {
  name: "",
  category: "general",
  description: "",
  colour: "",
  finish: "",
  prompt_description: "",
}

export default function Materials() {
  const [search, setSearch] = useState("")
  const [category, setCategory] = useState("all")
  const { data: materials, isLoading } = useMaterials(search, category === "all" ? "" : category)
  const invalidate = useInvalidate()

  const [selected, setSelected] = useState<Material | null>(null)
  const [dialogOpen, setDialogOpen] = useState(false)
  const [editing, setEditing] = useState<Material | null>(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const openCreate = () => {
    setEditing(null)
    setForm(EMPTY_FORM)
    setError(null)
    setDialogOpen(true)
  }

  const openEdit = (material: Material) => {
    setEditing(material)
    setForm({
      name: material.name,
      category: material.category,
      description: material.description,
      colour: material.colour,
      finish: material.finish,
      prompt_description: material.prompt_description,
    })
    setError(null)
    setDialogOpen(true)
  }

  const save = async () => {
    setSaving(true)
    setError(null)
    try {
      if (editing) {
        await updateMaterial(editing.id, form)
      } else {
        await createMaterial(form)
      }
      invalidate("materials")
      setDialogOpen(false)
      setSelected(null)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save material.")
    } finally {
      setSaving(false)
    }
  }

  const remove = async (material: Material) => {
    await deleteMaterial(material.id)
    setSelected(null)
    invalidate("materials")
  }

  return (
    <div className="flex h-full min-h-0">
      <div className="min-w-0 flex-1 overflow-y-auto">
        <div className="mx-auto max-w-5xl px-6 py-8">
          <div className="mb-5 flex flex-wrap items-center gap-2.5">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-fg-subtle" />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search materials…"
                className="w-56 pl-8"
              />
            </div>
            <div className="flex flex-wrap gap-1.5">
              {["all", ...MATERIAL_CATEGORIES].map((cat) => (
                <button
                  key={cat}
                  onClick={() => setCategory(cat)}
                  className={cn(
                    "rounded-sm border px-2 py-1 text-xs capitalize transition-colors",
                    category === cat
                      ? "border-accent/40 bg-accent-soft text-accent"
                      : "border-border bg-surface text-fg-muted hover:border-border-strong hover:text-fg",
                  )}
                >
                  {cat}
                </button>
              ))}
            </div>
            <Button className="ml-auto" onClick={openCreate}>
              <Plus /> Custom material
            </Button>
          </div>

          {isLoading ? (
            <div className="flex justify-center py-20">
              <Spinner className="size-5" />
            </div>
          ) : (materials?.length ?? 0) === 0 ? (
            <div className="rounded-lg border border-border bg-surface">
              <EmptyState
                title="No materials found"
                description="Materials feed their descriptions into the generation prompt. Create a custom one for your product domain."
                action={
                  <Button onClick={openCreate}>
                    <Plus /> Custom material
                  </Button>
                }
              />
            </div>
          ) : (
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
              {materials!.map((material) => (
                <button
                  key={material.id}
                  onClick={() => setSelected(material)}
                  className={cn(
                    "rounded-lg border bg-surface px-3.5 py-3 text-left transition-colors hover:border-border-strong",
                    selected?.id === material.id ? "border-accent ring-1 ring-accent" : "border-border",
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-sm font-semibold">{material.name}</span>
                    {material.is_custom ? <span className="shrink-0 text-[10px] text-accent">custom</span> : null}
                  </div>
                  <div className="mt-1 flex flex-wrap gap-1.5 text-[11px] text-fg-muted">
                    <span className="rounded-sm border border-border bg-surface-2 px-1.5 py-px capitalize">
                      {material.category}
                    </span>
                    {material.colour ? <span>{material.colour}</span> : null}
                    {material.finish ? <span>· {material.finish}</span> : null}
                  </div>
                  <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-fg-muted">
                    {material.description}
                  </p>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Detail panel */}
      {selected ? (
        <aside className="w-80 shrink-0 overflow-y-auto border-l border-border bg-surface p-5">
          <div className="mb-4 flex items-start justify-between">
            <div>
              <h3 className="text-base font-semibold">{selected.name}</h3>
              <p className="mt-0.5 text-xs capitalize text-fg-subtle">{selected.category}</p>
            </div>
            <button
              onClick={() => setSelected(null)}
              className="rounded p-1 text-fg-subtle hover:bg-surface-2 hover:text-fg"
              aria-label="Close"
            >
              ✕
            </button>
          </div>

          <dl className="space-y-3 text-xs">
            {selected.description ? (
              <div>
                <dt className="section-label mb-1">Description</dt>
                <dd className="leading-relaxed text-fg-muted">{selected.description}</dd>
              </div>
            ) : null}
            {selected.colour ? (
              <div className="flex justify-between">
                <dt className="text-fg-subtle">Colour</dt>
                <dd>{selected.colour}</dd>
              </div>
            ) : null}
            {selected.finish ? (
              <div className="flex justify-between">
                <dt className="text-fg-subtle">Finish</dt>
                <dd>{selected.finish}</dd>
              </div>
            ) : null}
            <div>
              <dt className="section-label mb-1">Prompt description</dt>
              <dd className="rounded border border-border bg-surface-2 px-2.5 py-2 leading-relaxed text-fg-muted">
                {selected.prompt_description || "—"}
              </dd>
            </div>
          </dl>

          <div className="mt-5 flex gap-2">
            <Button variant="secondary" size="sm" onClick={() => openEdit(selected)}>
              Edit
            </Button>
            <Button variant="danger" size="sm" onClick={() => remove(selected)}>
              Delete
            </Button>
          </div>
          <p className="mt-4 text-[11px] leading-relaxed text-fg-subtle">
            Selecting a material in the Design Studio adds this prompt description to the
            generation prompt automatically.
          </p>
        </aside>
      ) : null}

      {/* Create / edit dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent title={editing ? "Edit material" : "Custom material"}>
          <div className="space-y-3.5">
            <Field label="Name">
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </Field>
            <div className="grid grid-cols-3 gap-2.5">
              <Field label="Category">
                <select
                  className="native-select"
                  value={form.category}
                  onChange={(e) => setForm({ ...form, category: e.target.value })}
                >
                  {MATERIAL_CATEGORIES.map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Colour">
                <Input value={form.colour} onChange={(e) => setForm({ ...form, colour: e.target.value })} />
              </Field>
              <Field label="Finish">
                <Input value={form.finish} onChange={(e) => setForm({ ...form, finish: e.target.value })} />
              </Field>
            </div>
            <Field label="Description">
              <Textarea
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Human-readable summary"
              />
            </Field>
            <Field
              label="Prompt description"
              hint="Technical wording added to the generation prompt — e.g. “brushed aluminium with fine directional grain”."
            >
              <Textarea
                value={form.prompt_description}
                onChange={(e) => setForm({ ...form, prompt_description: e.target.value })}
              />
            </Field>
            {error ? <p className="text-xs text-danger">{error}</p> : null}
            <div className="flex justify-end gap-2 pt-1">
              <Button variant="secondary" onClick={() => setDialogOpen(false)}>
                Cancel
              </Button>
              <Button onClick={save} disabled={!form.name.trim() || saving}>
                {saving ? <Spinner className="border-accent-fg/40 border-t-accent-fg" /> : null}
                {editing ? "Save changes" : "Create material"}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
