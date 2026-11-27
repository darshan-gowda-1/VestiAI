"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Download, Trash2 } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { CompareSlider } from "@/components/CompareSlider";
import { api, downloadImageFile, TryOnJobItem, UserProfile } from "@/lib/api";

export default function DashboardPage() {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [jobs, setJobs] = useState<TryOnJobItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeJob, setActiveJob] = useState<TryOnJobItem | null>(null);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(async () => {
      try {
        const token = api.getToken();
        if (!token) return;
        const [me, history] = await Promise.all([
          api.users.me(),
          api.tryons.list(50, 0),
        ]);
        if (active) {
          setUser(me);
          setJobs(history);
        }
      } catch {
        if (active) setUser(null);
      } finally {
        if (active) setLoading(false);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  const handleDelete = async (jobId: string) => {
    try {
      await api.tryons.delete(jobId);
      setJobs((prev) => prev.filter((j) => j.id !== jobId));
      if (activeJob?.id === jobId) setActiveJob(null);
    } catch {
      // ignore
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground">
      <Navbar />

      <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-12 sm:px-8">
        <div className="flex flex-col justify-between gap-4 border-b border-border pb-6 sm:flex-row sm:items-end">
          <div>
            <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-muted-foreground">
              Personal Archive
            </p>
            <h1 className="mt-2 font-serif text-4xl font-normal tracking-tight">
              {user ? `${user.name} — Lookbook` : "Fitting Archive"}
            </h1>
          </div>

          <Link
            href="/studio"
            className="inline-flex items-center gap-2 border border-primary bg-primary px-5 py-2.5 text-xs font-medium uppercase tracking-[0.14em] text-primary-foreground transition-colors hover:bg-accent hover:border-accent"
          >
            <span>New Fitting</span>
            <ArrowUpRight className="h-3.5 w-3.5" strokeWidth={1.5} />
          </Link>
        </div>

        {loading ? (
          <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((i) => (
              <div key={i} className="aspect-[3/4] border border-border bg-surface/40 animate-pulse" />
            ))}
          </div>
        ) : !user ? (
          <div className="mt-12 border border-border bg-surface/30 p-14 text-center">
            <p className="font-serif text-2xl italic text-muted-foreground">
              No active fitting session found
            </p>
            <p className="mt-2 text-xs text-muted-foreground">
              Sign in or start a fitting in the studio to build your archive.
            </p>
            <div className="mt-6 flex justify-center gap-4">
              <Link
                href="/login"
                className="border border-border px-6 py-3 text-xs uppercase tracking-[0.14em]"
              >
                Sign In
              </Link>
              <Link
                href="/studio"
                className="border border-primary bg-primary px-6 py-3 text-xs uppercase tracking-[0.14em] text-primary-foreground"
              >
                Open Studio
              </Link>
            </div>
          </div>
        ) : jobs.length === 0 ? (
          <div className="mt-12 border border-border bg-surface/30 p-14 text-center">
            <p className="font-serif text-2xl italic text-muted-foreground">
              Your archive is empty
            </p>
            <p className="mt-2 text-xs text-muted-foreground">
              Completed virtual try-on sessions will appear here for review and download.
            </p>
            <Link
              href="/studio"
              className="mt-6 inline-flex items-center gap-2 border border-primary bg-primary px-6 py-3 text-xs uppercase tracking-[0.16em] text-primary-foreground"
            >
              <span>Create First Fitting</span>
              <ArrowUpRight className="h-3.5 w-3.5" strokeWidth={1.5} />
            </Link>
          </div>
        ) : (
          <div className="mt-10 grid gap-8 lg:grid-cols-12">
            {/* Active Inspector */}
            {activeJob && activeJob.result?.result_url && activeJob.person_url && (
              <div className="lg:col-span-5 border border-border bg-card p-6 self-start sticky top-24">
                <div className="mb-4 flex items-center justify-between border-b border-border pb-3">
                  <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-accent">
                    Comparison Inspector
                  </span>
                  <button
                    type="button"
                    onClick={() => setActiveJob(null)}
                    className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground hover:text-foreground"
                  >
                    Close
                  </button>
                </div>
                <CompareSlider
                  beforeSrc={activeJob.person_url}
                  afterSrc={activeJob.result.result_url}
                />
                <div className="mt-4 flex items-center justify-between">
                  <span className="font-mono text-[11px] uppercase text-muted-foreground">
                    {activeJob.category} · {activeJob.resolution}
                  </span>
                  <button
                    type="button"
                    onClick={() =>
                      downloadImageFile(activeJob.result!.result_url!, `vestiai-${activeJob.id}.jpg`)
                    }
                    className="inline-flex items-center gap-1.5 border border-primary bg-primary px-4 py-2 font-mono text-[10px] uppercase tracking-[0.14em] text-primary-foreground hover:bg-accent hover:border-accent"
                  >
                    <Download className="h-3.5 w-3.5" strokeWidth={1.5} />
                    <span>Download</span>
                  </button>
                </div>
              </div>
            )}

            {/* Archive Grid */}
            <div className={`${activeJob ? "lg:col-span-7" : "lg:col-span-12"} grid gap-6 sm:grid-cols-2 lg:grid-cols-3`}>
              {jobs.map((job) => (
                <div key={job.id} className="border border-border bg-card flex flex-col">
                  <div
                    onClick={() => {
                      if (job.result?.result_url) setActiveJob(job);
                    }}
                    className="aspect-[3/4] overflow-hidden bg-surface cursor-pointer relative"
                  >
                    {job.result?.result_url ? (
                      <img
                        src={job.result.result_url}
                        alt={job.category}
                        className="h-full w-full object-cover"
                      />
                    ) : job.person_url ? (
                      <img
                        src={job.person_url}
                        alt={job.category}
                        className="h-full w-full object-cover opacity-60"
                      />
                    ) : null}
                    <span className="absolute top-3 left-3 border border-border bg-background/90 px-2 py-0.5 font-mono text-[10px] uppercase tracking-[0.14em]">
                      {job.status}
                    </span>
                  </div>

                  <div className="p-4 flex items-center justify-between border-t border-border">
                    <div>
                      <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted-foreground">
                        {job.category} · {job.resolution}
                      </p>
                      {job.error_message && (
                        <p className="mt-1 text-[11px] text-destructive line-clamp-1">
                          {job.error_message}
                        </p>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      {job.result?.result_url && (
                        <button
                          type="button"
                          onClick={() =>
                            downloadImageFile(job.result!.result_url!, `vestiai-${job.id}.jpg`)
                          }
                          className="p-1.5 text-muted-foreground hover:text-foreground"
                          aria-label="Download"
                        >
                          <Download className="h-4 w-4" strokeWidth={1.5} />
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleDelete(job.id)}
                        className="p-1.5 text-muted-foreground hover:text-destructive"
                        aria-label="Delete record"
                      >
                        <Trash2 className="h-4 w-4" strokeWidth={1.5} />
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </main>

      <Footer />
    </div>
  );
}
