"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { api, UserProfile } from "@/lib/api";
import { ArrowUpRight, LogOut, Menu, User as UserIcon, X } from "lucide-react";

export function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<UserProfile | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    let active = true;
    const token = api.getToken();
    if (!token) {
      Promise.resolve().then(() => {
        if (active) setUser(null);
      });
      return () => {
        active = false;
      };
    }
    api.users
      .me()
      .then((u) => {
        if (active) setUser(u);
      })
      .catch(() => {
        if (active) setUser(null);
      });
    return () => {
      active = false;
    };
  }, [pathname]);

  const handleLogout = () => {
    api.auth.logout();
    setUser(null);
    router.push("/");
  };

  const navLinks = [
    { href: "/studio", label: "Fitting Studio" },
    { href: "/live", label: "Live Mirror" },
    { href: "/products", label: "Collection" },
    { href: "/how-it-works", label: "Method" },
    { href: "/dashboard", label: "Archive" },
  ];

  return (
    <header className="sticky top-0 z-50 w-full border-b border-border bg-background/90 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-5 sm:px-8">
        <Link href="/" className="group flex items-baseline gap-2.5">
          <span className="font-serif text-2xl font-semibold tracking-tight text-foreground">
            VestiAI
          </span>
          <span className="hidden font-mono text-[10px] uppercase tracking-[0.22em] text-muted-foreground sm:inline">
            Atelier
          </span>
        </Link>

        <nav className="hidden items-center gap-8 md:flex">
          {navLinks.map((link) => {
            const active = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`text-xs uppercase tracking-[0.16em] transition-colors ${
                  active
                    ? "font-semibold text-foreground underline underline-offset-8 decoration-accent"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>

        <div className="hidden items-center gap-4 md:flex">
          {user && user.role !== "guest" ? (
            <div className="flex items-center gap-4">
              <Link
                href="/dashboard"
                className="flex items-center gap-1.5 text-xs tracking-wide text-muted-foreground hover:text-foreground"
              >
                <UserIcon className="h-3.5 w-3.5" strokeWidth={1.5} />
                <span>{user.name}</span>
              </Link>
              <button
                onClick={handleLogout}
                title="Sign out"
                className="text-muted-foreground transition-colors hover:text-foreground"
              >
                <LogOut className="h-3.5 w-3.5" strokeWidth={1.5} />
              </button>
            </div>
          ) : (
            <Link
              href="/login"
              className="text-xs uppercase tracking-[0.14em] text-muted-foreground transition-colors hover:text-foreground"
            >
              Sign In
            </Link>
          )}

          <Link
            href="/studio"
            className="inline-flex items-center gap-1.5 border border-primary bg-primary px-4 py-2 text-xs font-medium uppercase tracking-[0.14em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent hover:text-accent-foreground"
          >
            <span>Enter Studio</span>
            <ArrowUpRight className="h-3.5 w-3.5" strokeWidth={1.5} />
          </Link>
        </div>

        <button
          onClick={() => setMobileOpen(!mobileOpen)}
          className="md:hidden p-1.5 text-foreground"
          aria-label="Toggle navigation"
        >
          {mobileOpen ? <X className="h-5 w-5" strokeWidth={1.5} /> : <Menu className="h-5 w-5" strokeWidth={1.5} />}
        </button>
      </div>

      {mobileOpen && (
        <div className="border-t border-border bg-background px-5 py-6 md:hidden">
          <div className="flex flex-col gap-4">
            {navLinks.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                onClick={() => setMobileOpen(false)}
                className="text-xs uppercase tracking-[0.16em] text-foreground py-1"
              >
                {link.label}
              </Link>
            ))}
            <div className="border-t border-border pt-4 flex items-center justify-between">
              <Link
                href="/login"
                onClick={() => setMobileOpen(false)}
                className="text-xs uppercase tracking-[0.14em] text-muted-foreground"
              >
                Sign In
              </Link>
              <Link
                href="/studio"
                onClick={() => setMobileOpen(false)}
                className="border border-primary bg-primary px-4 py-2 text-xs uppercase tracking-[0.14em] text-primary-foreground"
              >
                Enter Studio
              </Link>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
