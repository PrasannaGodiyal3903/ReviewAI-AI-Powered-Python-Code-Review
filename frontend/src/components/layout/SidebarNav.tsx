import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  Code2,
  FolderArchive,
  SearchCheck,
  History,
  ChevronsUpDown,
} from "lucide-react";
import logoUrl from "@/assets/logo.png";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { label: "Dashboard", to: "/dashboard", icon: LayoutDashboard },
  { label: "Quick Review", to: "/quick-review", icon: Code2 },
  { label: "Full Project Review", to: "/project-review", icon: FolderArchive },
  { label: "Analysis Results", to: "/reviews", icon: SearchCheck },
  { label: "Review History", to: "/history", icon: History },
] as const;

export function SidebarNav() {
  return (
    <aside className="w-60 shrink-0 bg-surface-container-low border-r border-outline-variant min-h-screen flex flex-col justify-between p-4">
      <div className="flex flex-col gap-6">
        {/* Brand */}
        <div className="flex items-center justify-between px-2 pt-1">
          <NavLink to="/" className="flex items-center gap-2.5 min-w-0">
            <img
              src={logoUrl}
              alt="ReviewAI logo"
              className="w-7 h-7 rounded object-contain border border-outline-variant shrink-0"
            />
            <span className="font-headline text-title-md text-on-surface truncate">
              ReviewAI
            </span>
          </NavLink>
          <span className="font-code text-code-sm text-on-surface-variant px-1.5 py-0.5 rounded bg-surface-container border border-outline-variant shrink-0">
            v0.1
          </span>
        </div>

        {/* Single-user local workspace indicator (auth-ready placeholder) */}
        <div className="px-2.5 py-2 rounded bg-surface-container border border-outline-variant flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <span className="w-2 h-2 rounded-full bg-success-text shrink-0" aria-hidden="true" />
            <span className="font-label text-label-md text-on-surface truncate">
              local-workspace
            </span>
          </div>
          <ChevronsUpDown className="w-4 h-4 text-on-surface-variant shrink-0" aria-hidden="true" />
        </div>

        {/* Primary Navigation matching Stitch sidebar */}
        <nav aria-label="Main navigation" className="flex flex-col gap-1">
          {NAV_ITEMS.map(({ label, to, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-2.5 px-3 py-2 rounded transition-colors duration-state-change ease-state-change border",
                  isActive
                    ? "bg-surface-container-high text-on-surface border-outline-variant"
                    : "border-transparent text-on-surface-variant hover:text-on-surface hover:bg-surface-container"
                )
              }
            >
              {({ isActive }) => (
                <>
                  <Icon
                    className={cn("w-[18px] h-[18px] shrink-0", isActive && "text-primary-accent")}
                    aria-hidden="true"
                  />
                  <span className="font-label text-label-lg truncate">{label}</span>
                </>
              )}
            </NavLink>
          ))}
        </nav>
      </div>

      {/* Sidebar Footer */}
      <div className="pt-4 border-t border-outline-variant flex items-center gap-3 px-2">
        <span className="inline-flex items-center justify-center w-8 h-8 rounded-full bg-primary-container text-on-primary-container font-label text-label-md shrink-0">
          DV
        </span>
        <div className="flex flex-col min-w-0">
          <span className="font-label text-label-md text-on-surface truncate">
            Local Developer
          </span>
          <span className="font-label text-label-sm text-on-surface-variant truncate">
            Single-user MVP
          </span>
        </div>
      </div>
    </aside>
  );
}
