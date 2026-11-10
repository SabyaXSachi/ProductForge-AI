import { Badge } from "@/components/ui/primitives"

const STATUS_META: Record<string, { tone: "ok" | "danger" | "info" | "warn" | "neutral"; label: string }> = {
  succeeded: { tone: "ok", label: "Completed" },
  failed: { tone: "danger", label: "Failed" },
  processing: { tone: "info", label: "Processing" },
  pending: { tone: "warn", label: "Queued" },
  canceled: { tone: "neutral", label: "Cancelled" },
}

export function StatusBadge({ status }: { status: string }) {
  const meta = STATUS_META[status] ?? { tone: "neutral" as const, label: status }
  return <Badge tone={meta.tone}>{meta.label}</Badge>
}

const CATEGORY_LABELS: Record<string, string> = {
  furniture: "Furniture",
  electronics: "Electronics",
  home_appliance: "Home appliance",
  industrial_equipment: "Industrial equipment",
  consumer_product: "Consumer product",
  accessories: "Accessories",
  automotive_component: "Automotive component",
  other: "Other",
}

export const categoryLabel = (value: string) => CATEGORY_LABELS[value] ?? value

export const PRODUCT_CATEGORIES = Object.entries(CATEGORY_LABELS)
