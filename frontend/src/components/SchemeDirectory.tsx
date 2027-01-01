"use client";

import { useEffect, useState } from "react";
import { ArrowRight, Database, FileText, Landmark } from "lucide-react";
import { SCHEMES } from "@/data/schemes";
import { getCoverage, type Coverage } from "@/lib/api";

export function SchemeDirectory({ onSelect }: { onSelect: (prompt: string) => void }) {
  const [coverage, setCoverage] = useState<Coverage | null>(null);

  useEffect(() => {
    getCoverage()
      .then(setCoverage)
      .catch(() => setCoverage(null));
  }, []);

  return (
    <section className="border-b border-white/10 bg-[#09101f]">
      <div className="mx-auto max-w-6xl px-4 py-8 md:px-6 md:py-10">
        <div className="mb-6 flex flex-col justify-between gap-4 md:flex-row md:items-end">
          <div>
            <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-indigo-400/20 bg-indigo-500/10 px-3 py-1 text-xs font-medium text-indigo-200">
              <FileText className="h-3.5 w-3.5" />
              Coverage snapshot
            </div>
            <h2 className="text-xl font-semibold tracking-tight text-white md:text-2xl">
              Five HDFC schemes. One factual research workspace.
            </h2>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-400">
              Explore scheme documents, key facts and source-grounded answers. Coverage is scoped to the five curated HDFC schemes shown below.
            </p>
          </div>
          <div className="grid grid-cols-3 gap-2 md:min-w-80">
            <div className="rounded-xl border border-white/10 bg-white/[0.03] px-3 py-2">
              <div className="text-lg font-semibold text-white">{coverage?.schemes ?? 5}</div>
              <div className="text-[11px] text-slate-500">Schemes</div>
            </div>
            <div className="rounded-xl border border-white/10 bg-white/[0.03] px-3 py-2">
              <div className="text-lg font-semibold text-white">{coverage?.sources ?? 5}</div>
              <div className="text-[11px] text-slate-500">Official pages</div>
            </div>
            <div className="rounded-xl border border-white/10 bg-white/[0.03] px-3 py-2">
              <div className="text-lg font-semibold text-white">{coverage ? coverage.indexed_chunks.toLocaleString("en-IN") : "—"}</div>
              <div className="text-[11px] text-slate-500">Indexed chunks</div>
            </div>
          </div>
        </div>

        <div className="mb-5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
          <span className="inline-flex items-center gap-1.5">
            <Database className="h-3.5 w-3.5" />
            {coverage?.last_updated
              ? `Corpus refreshed ${new Date(coverage.last_updated).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}`
              : "Corpus refresh status unavailable"}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Landmark className="h-3.5 w-3.5" />
            Official HDFC Mutual Fund scheme pages
          </span>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          {SCHEMES.map((scheme) => {
            const Icon = scheme.icon;
            return (
              <button
                key={scheme.id}
                type="button"
                onClick={() => onSelect(scheme.prompt)}
                className="group flex min-h-52 flex-col rounded-2xl border border-white/10 bg-[#0b1222] p-4 text-left transition hover:-translate-y-0.5 hover:border-indigo-400/30 hover:bg-[#0d1527] focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400"
              >
                <div className={`mb-4 flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br ${scheme.accent} ring-1`}>
                  <Icon className="h-5 w-5" />
                </div>
                <div className="mb-1 text-[11px] font-medium uppercase tracking-[0.12em] text-slate-500">
                  {scheme.category}
                </div>
                <h3 className="text-sm font-semibold leading-5 text-white">{scheme.name}</h3>
                <p className="mt-2 flex-1 text-xs leading-5 text-slate-400">{scheme.description}</p>
                <span className="mt-4 inline-flex items-center gap-1.5 text-xs font-medium text-indigo-300 transition group-hover:text-indigo-200">
                  Ask about this scheme
                  <ArrowRight className="h-3.5 w-3.5 transition group-hover:translate-x-0.5" />
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </section>
  );
}
