import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { BrowserRouter, Route, Routes } from "react-router-dom"
import { ThemeProvider } from "@/hooks/useTheme"
import { AppShell } from "@/layouts/AppShell"
import Overview from "@/pages/Overview"
import DesignStudio from "@/pages/DesignStudio"
import Projects from "@/pages/Projects"
import ProjectDetail from "@/pages/ProjectDetail"
import History from "@/pages/History"
import SketchLab from "@/pages/SketchLab"
import Materials from "@/pages/Materials"
import Variations from "@/pages/Variations"
import Providers from "@/pages/Providers"
import Analytics from "@/pages/Analytics"
import Settings from "@/pages/Settings"

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 15_000,
      refetchOnWindowFocus: false,
    },
  },
})

export default function App() {
  return (
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <Routes>
            <Route element={<AppShell />}>
              <Route index element={<Overview />} />
              <Route path="/studio" element={<DesignStudio />} />
              <Route path="/projects" element={<Projects />} />
              <Route path="/projects/:id" element={<ProjectDetail />} />
              <Route path="/history" element={<History />} />
              <Route path="/sketch-lab" element={<SketchLab />} />
              <Route path="/materials" element={<Materials />} />
              <Route path="/variations" element={<Variations />} />
              <Route path="/providers" element={<Providers />} />
              <Route path="/analytics" element={<Analytics />} />
              <Route path="/settings" element={<Settings />} />
              <Route path="*" element={<Overview />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </QueryClientProvider>
    </ThemeProvider>
  )
}
