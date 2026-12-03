"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV_ITEMS = [
  { href: "/", label: "Chat", icon: "💬" },
  { href: "/journal", label: "Journal", icon: "📓" },
  { href: "/insights", label: "Insights", icon: "📊" },
  { href: "/settings", label: "Settings", icon: "⚙️" },
];

export default function NavBar(): React.JSX.Element {
  const pathname = usePathname();

  return (
    <nav
      className="bg-white border-b border-border"
      role="navigation"
      aria-label="Main navigation"
    >
      <div className="max-w-3xl mx-auto px-4 flex items-center justify-between h-12">
        <span className="font-semibold text-sm text-text tracking-tight">
          MindBridge <span className="text-xs text-muted font-normal">by IBM watsonx</span>
        </span>
        <div className="flex gap-1">
          {NAV_ITEMS.map(({ href, label, icon }) => {
            const active = pathname === href;
            return (
              <Link
                key={href}
                href={href}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                  active
                    ? "bg-accent/10 text-accent"
                    : "text-muted hover:text-text hover:bg-surface"
                }`}
                aria-current={active ? "page" : undefined}
              >
                <span aria-hidden="true">{icon}</span>
                {label}
              </Link>
            );
          })}
        </div>
      </div>
    </nav>
  );
}
