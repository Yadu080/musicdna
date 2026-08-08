"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/galaxy", label: "Galaxy" },
  { href: "/import", label: "Import" },
  { href: "/analyze", label: "Lab" },
  { href: "/profile", label: "Profile" },
] as const;

export default function AppNavLinks() {
  const pathname = usePathname();
  return (
    <nav className="flex items-center gap-1" aria-label="Primary">
      {LINKS.map(({ href, label }) => {
        const active = pathname.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "rounded-control px-3 py-1.5 text-sm transition-colors duration-150",
              active
                ? "bg-surface text-ink"
                : "text-muted hover:bg-surface hover:text-ink",
            )}
          >
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
