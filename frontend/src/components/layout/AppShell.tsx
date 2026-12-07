import { type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Code2, Upload } from "lucide-react";
import { SidebarNav } from "./SidebarNav";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface AppShellProps {
  title: string;
  subtitle?: string;
  headerLeft?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}

/**
 * Persistent desktop-first shell matching the exported Stitch workspace screens:
 * 240px left navigation rail + 56px top bar + fluid max-w-[1440px] content area.
 */
export function AppShell({ title, subtitle, headerLeft, actions, children }: AppShellProps) {
  return (
    <div className="min-h-screen bg-surface text-on-surface flex">
      <SidebarNav />

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="h-14 border-b border-outline-variant px-7 flex items-center justify-between bg-surface shrink-0">
          {headerLeft ? (
            headerLeft
          ) : (
            <div className="flex items-center gap-3 min-w-0">
              <h1 className="font-headline text-headline-md text-on-surface truncate">
                {title}
              </h1>
              {subtitle && (
                <span className="font-label text-label-md text-on-surface-variant truncate">
                  {subtitle}
                </span>
              )}
            </div>
          )}

          <div className="flex items-center gap-3 shrink-0">
            {actions ?? (
              <>
                <Link
                  to="/quick-review"
                  className={cn(buttonVariants({ variant: "secondary", size: "sm" }))}
                >
                  <Code2 className="w-4 h-4" aria-hidden="true" />
                  <span>Quick review</span>
                </Link>
                <Link
                  to="/project-review"
                  className={cn(buttonVariants({ variant: "primary", size: "sm" }))}
                >
                  <Upload className="w-4 h-4" aria-hidden="true" />
                  <span>Upload ZIP project</span>
                </Link>
              </>
            )}
          </div>
        </header>

        <main className="flex-1 p-7 max-w-[1440px] w-full mx-auto flex flex-col gap-6">
          {children}
        </main>
      </div>
    </div>
  );
}
