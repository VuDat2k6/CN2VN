"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity, Database, Film, RadioTower, Search, Settings2, ShieldCheck, Workflow } from "lucide-react";
import { cn } from "@/lib/utils";

const navItems = [
  { href: "/dashboard/jobs", label: "Jobs", icon: Workflow },
  { href: "/dashboard/sources", label: "Sources", icon: Database },
  { href: "/dashboard/sources/search", label: "Review", icon: Search },
  { href: "/dashboard/series", label: "Series", icon: Film },
  { href: "/dashboard/setup", label: "Setup", icon: Settings2 },
];

function servicePort(value: string | undefined, fallback: string) {
  try {
    return new URL(value ?? fallback).port;
  } catch {
    return fallback.split(":").pop() ?? "";
  }
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const apiPort = servicePort(process.env.NEXT_PUBLIC_API_BASE_URL, "http://localhost:3000/api/v1");
  const pythonPort = servicePort(process.env.NEXT_PUBLIC_PYTHON_API_BASE_URL, "http://localhost:8000");

  return (
    <div className="min-h-screen overflow-x-hidden bg-background text-foreground">
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-64 border-r bg-sidebar lg:block">
        <div className="flex h-full flex-col">
          <div className="flex h-16 items-center gap-3 border-b px-5">
            <div className="flex size-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <RadioTower className="size-4" />
            </div>
            <div>
              <div className="text-sm font-semibold leading-none">CN2VN</div>
              <div className="mt-1 text-xs text-muted-foreground">Video operations</div>
            </div>
          </div>

          <nav className="space-y-1 p-3">
            {navItems.map((item) => {
              const active = pathname === item.href || (item.href !== "/dashboard/jobs" && pathname.startsWith(item.href));
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={cn(
                    "flex h-10 items-center gap-3 rounded-lg px-3 text-sm font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-foreground",
                    active && "bg-primary text-primary-foreground hover:bg-primary hover:text-primary-foreground"
                  )}
                >
                  <Icon className="size-4" />
                  {item.label}
                </Link>
              );
            })}
          </nav>

          <div className="mt-auto border-t p-4">
            <div className="rounded-lg border bg-background p-3">
              <div className="flex items-center gap-2 text-xs font-medium">
                <ShieldCheck className="size-3.5 text-emerald-600" />
                Review gates active
              </div>
              <div className="mt-2 grid grid-cols-2 gap-2 text-xs text-muted-foreground">
                <span>Risk</span>
                <span className="text-right text-foreground">required</span>
                <span>Publish</span>
                <span className="text-right text-foreground">manual</span>
              </div>
            </div>
          </div>
        </div>
      </aside>

      <div className="min-w-0 lg:pl-64">
        <header className="sticky top-0 z-10 border-b bg-background/95 backdrop-blur">
          <div className="flex h-14 items-center justify-between px-4 lg:px-6">
            <div className="flex items-center gap-3 lg:hidden">
              <div className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
                <RadioTower className="size-4" />
              </div>
              <span className="text-sm font-semibold">CN2VN</span>
            </div>
            <div className="hidden items-center gap-2 text-sm text-muted-foreground lg:flex">
              <Activity className="size-4 text-emerald-600" />
              Local stack online
            </div>
            <div className="hidden items-center gap-2 text-xs text-muted-foreground sm:flex">
              <span className="rounded-md border px-2 py-1">API :{apiPort}</span>
              <span className="rounded-md border px-2 py-1">Python :{pythonPort}</span>
            </div>
          </div>
          <nav className="grid grid-cols-[repeat(5,minmax(0,1fr))] gap-1 border-t px-2 py-2 lg:hidden">
            {navItems.map((item) => {
              const active = pathname === item.href || (item.href !== "/dashboard/jobs" && pathname.startsWith(item.href));
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-label={item.label}
                  title={item.label}
                  className={cn(
                    "flex h-9 min-w-0 items-center justify-center gap-1.5 rounded-lg px-1.5 text-[11px] font-medium text-muted-foreground sm:text-xs",
                    active && "bg-primary text-primary-foreground"
                  )}
                >
                  <Icon className="size-3.5 shrink-0" />
                  <span className="hidden min-w-0 truncate sm:inline">{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </header>

        <main className="mx-auto w-full max-w-[1500px] min-w-0 px-4 py-5 lg:px-6">{children}</main>
      </div>
    </div>
  );
}
