"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { api } from "@/lib/api";

export default function RegisterPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await api.auth.register({ name, email, password });
      await api.auth.login({ email, password });
      router.push("/studio");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not create account");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="flex flex-1 items-center justify-center px-5 py-16">
        <div className="w-full max-w-md border border-border bg-card p-8 sm:p-10">
          <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-muted-foreground">
            Atelier Membership
          </p>
          <h1 className="mt-2 font-serif text-3xl font-normal tracking-tight">
            Create your account
          </h1>
          <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
            Save your portraits privately and revisit every generated fitting.
          </p>

          {error && (
            <div className="mt-6 flex items-start gap-2.5 border border-destructive/50 bg-destructive/5 p-3.5 text-xs text-destructive">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.5} />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-5">
            <div>
              <label
                htmlFor="name"
                className="block font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground"
              >
                Full Name
              </label>
              <input
                id="name"
                type="text"
                required
                minLength={2}
                autoComplete="name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Elena Vance"
                className="mt-1.5 w-full border border-border bg-background px-4 py-3 text-xs focus:border-foreground focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="email"
                className="block font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground"
              >
                Email Address
              </label>
              <input
                id="email"
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@domain.com"
                className="mt-1.5 w-full border border-border bg-background px-4 py-3 text-xs focus:border-foreground focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="password"
                className="block font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground"
              >
                Password (min. 8 characters)
              </label>
              <input
                id="password"
                type="password"
                required
                minLength={8}
                autoComplete="new-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="mt-1.5 w-full border border-border bg-background px-4 py-3 text-xs focus:border-foreground focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full border border-primary bg-primary py-3.5 text-xs font-medium uppercase tracking-[0.16em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent disabled:opacity-50"
            >
              {loading ? "Creating Account..." : "Create Account"}
            </button>
          </form>

          <p className="mt-6 border-t border-border pt-6 text-center text-xs text-muted-foreground">
            Already registered?{" "}
            <Link href="/login" className="text-foreground underline underline-offset-4 hover:text-accent">
              Sign in
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
