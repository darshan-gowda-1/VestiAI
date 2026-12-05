"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { api, UserProfile } from "@/lib/api";
import { useAtelierTheme } from "@/components/ThemeProvider";
import { useStore } from "@/components/StoreProvider";
import {
  ArrowUpRight,
  Heart,
  LogOut,
  Menu,
  Moon,
  ShoppingBag,
  Sun,
  User as UserIcon,
  X,
} from "lucide-react";

export function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const { theme, toggleTheme } = useAtelierTheme();
  const { cart, setCartOpen, wishlistIds } = useStore();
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
    { href: "/products?gender=men", label: "Men" },
    { href: "/products?gender=women", label: "Women" },
    { href: "/products", label: "Collection" },
    { href: "/studio", label: "Studio" },
    { href: "/live", label: "Live Mirror" },
    { href: "/analytics", label: "ML Lab" },
    { href: "/orders", label: "Orders" },
  ];

  return (
    <header className="sticky top-0 z-40 w-full border-b border-border bg-background/85 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-5 sm:px-8">
        <Link href="/" className="group flex items-baseline gap-2.5">
          <span className="font-serif text-2xl font-semibold tracking-tight text-foreground">
            Vesti<span className="text-accent">AI</span>
          </span>
          <span className="hidden font-mono text-[10px] uppercase tracking-[0.22em] text-secondary sm:inline">
            Obsidian Atelier
          </span>
        </Link>

        <nav className="hidden items-center gap-6 lg:flex">
          {navLinks.map((link) => {
            const active = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`text-[11px] uppercase tracking-[0.16em] transition-colors ${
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

        <div className="hidden items-center gap-3 md:flex">
          {/* Theme Switcher */}
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle Obsidian Atelier / Dark mode"
            title={theme === "light" ? "Switch to Obsidian Dark mode" : "Switch to Warm Ivory Atelier"}
            className="flex h-8 w-8 items-center justify-center rounded-lg border border-border bg-card text-muted-foreground transition-colors hover:border-accent hover:text-foreground"
          >
            {theme === "dark" ? <Sun className="h-3.5 w-3.5" strokeWidth={1.5} /> : <Moon className="h-3.5 w-3.5" strokeWidth={1.5} />}
          </button>

          {/* Wishlist Link */}
          <Link
            href="/wishlist"
            aria-label="Saved Wishlist"
            className="relative flex h-8 w-8 items-center justify-center rounded-lg border border-border bg-card text-muted-foreground transition-colors hover:border-accent hover:text-foreground"
          >
            <Heart className="h-3.5 w-3.5" strokeWidth={1.5} />
            {wishlistIds.size > 0 && (
              <span className="absolute -right-1.5 -top-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-accent px-1 font-mono text-[9px] font-bold text-accent-foreground">
                {wishlistIds.size}
              </span>
            )}
          </Link>

          {/* Shopping Bag Drawer Trigger */}
          <button
            type="button"
            onClick={() => setCartOpen(true)}
            aria-label="Open Shopping Bag"
            className="relative flex h-8 items-center gap-1.5 rounded-lg border border-border bg-card px-3 font-mono text-[10px] uppercase tracking-[0.14em] text-foreground transition-colors hover:border-accent"
          >
            <ShoppingBag className="h-3.5 w-3.5 text-accent" strokeWidth={1.5} />
            <span>Bag</span>
            <span className="rounded bg-primary px-1.5 py-0.5 text-[9px] font-bold text-primary-foreground">
              {cart.item_count}
            </span>
          </button>

          {user && user.role !== "guest" ? (
            <div className="flex items-center gap-3 pl-1">
              <Link
                href="/dashboard"
                className="flex items-center gap-1.5 text-xs tracking-wide text-muted-foreground hover:text-foreground"
              >
                <UserIcon className="h-3.5 w-3.5" strokeWidth={1.5} />
                <span className="max-w-[90px] truncate">{user.name}</span>
              </Link>
              <button
                type="button"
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
              className="px-2 text-[11px] uppercase tracking-[0.14em] text-muted-foreground transition-colors hover:text-foreground"
            >
              Sign In
            </Link>
          )}

          <Link
            href="/studio"
            className="inline-flex items-center gap-1.5 rounded-lg border border-primary bg-primary px-4 py-2 text-[11px] font-medium uppercase tracking-[0.14em] text-primary-foreground transition-all duration-300 hover:bg-accent hover:border-accent hover:text-accent-foreground"
          >
            <span>Studio</span>
            <ArrowUpRight className="h-3.5 w-3.5" strokeWidth={1.5} />
          </Link>
        </div>

        {/* Mobile Actions */}
        <div className="flex items-center gap-2 md:hidden">
          <button
            type="button"
            onClick={toggleTheme}
            className="flex h-8 w-8 items-center justify-center border border-border text-muted-foreground"
            aria-label="Toggle theme"
          >
            {theme === "dark" ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
          </button>
          <button
            type="button"
            onClick={() => setCartOpen(true)}
            className="relative flex h-8 items-center gap-1 border border-border px-2.5 font-mono text-[10px]"
            aria-label="Open bag"
          >
            <ShoppingBag className="h-3.5 w-3.5 text-accent" />
            <span>{cart.item_count}</span>
          </button>
          <button
            type="button"
            onClick={() => setMobileOpen(!mobileOpen)}
            className="p-1.5 text-foreground"
            aria-label="Toggle navigation"
          >
            {mobileOpen ? <X className="h-5 w-5" strokeWidth={1.5} /> : <Menu className="h-5 w-5" strokeWidth={1.5} />}
          </button>
        </div>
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
            <Link
              href="/wishlist"
              onClick={() => setMobileOpen(false)}
              className="text-xs uppercase tracking-[0.16em] text-foreground py-1"
            >
              Wishlist ({wishlistIds.size})
            </Link>
            <Link
              href="/dashboard"
              onClick={() => setMobileOpen(false)}
              className="text-xs uppercase tracking-[0.16em] text-foreground py-1"
            >
              Look Archive
            </Link>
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
                className="border border-accent bg-accent px-4 py-2 text-xs uppercase tracking-[0.14em] text-accent-foreground"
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
