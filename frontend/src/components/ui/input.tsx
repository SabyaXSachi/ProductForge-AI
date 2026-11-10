import { forwardRef, type InputHTMLAttributes, type TextareaHTMLAttributes, type LabelHTMLAttributes } from "react"
import { cn } from "@/lib/utils"

const inputClasses =
  "h-8 w-full rounded border border-border bg-surface px-2.5 text-sm text-fg placeholder:text-fg-subtle " +
  "hover:border-border-strong focus:border-accent focus:outline-none disabled:cursor-not-allowed disabled:opacity-50"

const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input ref={ref} className={cn(inputClasses, className)} {...props} />
  ),
)
Input.displayName = "Input"

const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...props }, ref) => (
    <textarea
      ref={ref}
      className={cn(inputClasses, "h-auto min-h-[64px] resize-y py-2 leading-relaxed", className)}
      {...props}
    />
  ),
)
Textarea.displayName = "Textarea"

const Label = forwardRef<HTMLLabelElement, LabelHTMLAttributes<HTMLLabelElement>>(
  ({ className, ...props }, ref) => (
    <label
      ref={ref}
      className={cn("block text-xs font-medium text-fg-muted", className)}
      {...props}
    />
  ),
)
Label.displayName = "Label"

/** Compact labelled form field wrapper. */
function Field({
  label,
  hint,
  children,
  className,
}: {
  label: string
  hint?: string
  children: React.ReactNode
  className?: string
}) {
  return (
    <div className={cn("space-y-1", className)}>
      <Label>{label}</Label>
      {children}
      {hint ? <p className="text-[11px] leading-snug text-fg-subtle">{hint}</p> : null}
    </div>
  )
}

export { Input, Textarea, Label, Field, inputClasses }
