import { ShieldCheck, Sparkles } from "lucide-react";

export function Header() {
  return (
    <header className="flex h-16 shrink-0 items-center justify-between border-b border-white/10 bg-[#0b1120]/90 px-4 backdrop-blur md:px-6">
      <div className="flex items-center gap-3">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-sky-500 text-white shadow-lg shadow-indigo-950/50">
          <Sparkles className="h-4 w-4" />
        </div>
        <div>
          <h1 className="text-sm font-semibold tracking-tight text-white md:text-base">
            HDFC MF FAQ Assistant
          </h1>
          <p className="text-xs text-slate-400">Facts-only answers from official scheme sources</p>
        </div>
      </div>
      <div className="hidden items-center gap-2 rounded-full border border-amber-400/20 bg-amber-400/10 px-3 py-1.5 text-xs font-medium text-amber-200 sm:flex">
        <ShieldCheck className="h-3.5 w-3.5" />
        Facts-only. No investment advice.
      </div>
    </header>
  );
}
