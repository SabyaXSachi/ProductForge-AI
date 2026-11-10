import { NavLink, Outlet, useLocation } from "react-router-dom"
import {
  BarChart3,
  Boxes,
  Compass,
  Grid2x2Check,
  History,
  Layers,
  Moon,
  Palette,
  Plug,
  Settings as SettingsIcon,
  Sun,
  Wand2,
} from "lucide-react"
import { TooltipProvider, Tooltip } from "@/components/ui/primitives"
import { cn } from "@/lib/utils"
import { useTheme } from "@/hooks/useTheme"
import { useHealth } from "@/hooks/useApi"

interface NavItem {
  to: string
  label: string
  icon: React.ReactNode
}

const NAV: { section: string; items: NavItem[] }[] = [
  {
    section: "Workspace",
    items: [
      { to: "/", label: "Overview", icon: <Grid2x2Check /> },
      { to: "/studio", label: "Design Studio", icon: <Compass /> },
      { to: "/projects", label: "Projects", icon: <Boxes /> },
      { to: "/history", label: "Generation History", icon: <History /> },
    ],
  },
  {
    section: "Design Tools",
    items: [
      { to: "/sketch-lab", label: "Sketch Lab", icon: <Wand2 /> },
      { to: "/materials", label: "Materials", icon: <Layers /> },
      { to: "/variations", label: "Variations", icon: <Palette /> },
    ],
  },
  {
    section: "System",
    items: [
      { to: "/providers", label: "AI Providers", icon: <Plug /> },
      { to: "/analytics", label: "Analytics", icon: <BarChart3 /> },
      { to: "/settings", label: "Settings", icon: <SettingsIcon /> },
    ],
  },
]

const PAGE_TITLES: Record<string, string> = {
  "/": "Overview",
  "/studio": "Design Studio",
  "/projects": "Projects",
  "/history": "Generation History",
  "/sketch-lab": "Sketch Lab",
  "/materials": "Materials",
  "/variations": "Variations",
  "/providers": "AI Providers",
  "/analytics": "Analytics",
  "/settings": "Settings",
}

function SidebarLink({ item }: { item: NavItem }) {
  return (
    <NavLink
      to={item.to}
      end={item.to === "/"}
      className={({ isActive }) =>
        cn(
          "flex items-center gap-2.5 rounded px-3 py-[7px] text-sm text-fg-muted transition-colors",
          "hover:bg-surface-2 hover:text-fg",
          isActive && "bg-surface-2 font-medium text-fg",
        )
      }
    >
      <span className="[&_svg]:size-4 [&_svg]:shrink-0 [&_svg]:stroke-[1.6]">{item.icon}</span>
      {item.label}
    </NavLink>
  )
}

function ThemeToggle() {
  const { theme, toggle } = useTheme()
  return (
    <Tooltip label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}>
      <button
        onClick={toggle}
        aria-label="Toggle theme"
        className="rounded p-1.5 text-fg-muted hover:bg-surface-2 hover:text-fg"
      >
        {theme === "dark" ? <Sun className="size-4" /> : <Moon className="size-4" />}
      </button>
    </Tooltip>
  )
}

export function AppShell() {
  const location = useLocation()
  const { data: health } = useHealth()
  const title =
    PAGE_TITLES[location.pathname] ??
    (location.pathname.startsWith("/projects/") ? "Project" : "ProductForge AI")

  return (
    <TooltipProvider>
      <div className="flex h-screen overflow-hidden">
        {/* Sidebar */}
        <aside className="flex w-[220px] shrink-0 flex-col border-r border-border bg-surface">
          <div className="flex h-12 items-center gap-2.5 border-b border-border px-4">
            <div className="flex size-6 items-center justify-center rounded-sm bg-accent text-accent-fg">
              <Compass className="size-3.5" strokeWidth={2} />
            </div>
            <div className="leading-tight">
              <div className="text-sm font-semibold tracking-tight">ProductForge</div>
              <div className="text-[10px] uppercase tracking-[0.14em] text-fg-subtle">AI Studio</div>
            </div>
          </div>

          <nav className="flex-1 overflow-y-auto px-2 py-3">
            {NAV.map((group) => (
              <div key={group.section} className="mb-4">
                <div className="section-label px-3 pb-1.5">{group.section}</div>
                <div className="space-y-px">
                  {group.items.map((item) => (
                    <SidebarLink key={item.to} item={item} />
                  ))}
                </div>
              </div>
            ))}
          </nav>

          <div className="border-t border-border px-3 py-2.5">
            <div className="flex items-center justify-between text-xs text-fg-subtle">
              <span className="flex items-center gap-1.5">
                <span
                  className={cn(
                    "size-1.5 rounded-full",
                    health?.status === "ok" ? "bg-ok" : health ? "bg-danger" : "bg-warn",
                  )}
                />
                {health ? `v${health.version}` : "Connecting…"}
              </span>
              <span className="tnum">{health ? `${health.providers_configured} API` : ""}</span>
            </div>
          </div>
        </aside>

        {/* Main column */}
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-12 shrink-0 items-center justify-between border-b border-border bg-surface px-5">
            <h1 className="text-sm font-semibold">{title}</h1>
            <ThemeToggle />
          </header>
          <main className="min-h-0 flex-1 overflow-y-auto">
            <Outlet />
          </main>
        </div>
      </div>
    </TooltipProvider>
  )
}
