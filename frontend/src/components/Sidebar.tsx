import { MessageSquare, Plus } from "lucide-react";
import type { ThreadSummary } from "@/lib/api";

type SidebarProps = {
  threads: ThreadSummary[];
  activeThreadId: string | null;
  isLoading: boolean;
  onNewChat: () => void;
  onSelectThread: (threadId: string) => void;
};

export function Sidebar({
  threads,
  activeThreadId,
  isLoading,
  onNewChat,
  onSelectThread,
}: SidebarProps) {
  return (
    <aside className="hidden w-72 shrink-0 flex-col border-r border-white/10 bg-[#0d1526] md:flex">
      <div className="border-b border-white/10 p-4">
        <button
          type="button"
          onClick={onNewChat}
          className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-500 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-300/50"
        >
          <Plus className="h-4 w-4" />
          New chat
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-3">
        <p className="px-2 pb-2 text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-500">
          Conversations
        </p>
        <div className="space-y-1.5">
          {isLoading ? (
            Array.from({ length: 5 }).map((_, index) => (
              <div
                key={index}
                className="h-11 animate-pulse rounded-xl border border-white/5 bg-white/[0.03]"
              />
            ))
          ) : threads.length === 0 ? (
            <div className="rounded-xl border border-dashed border-white/10 p-4 text-center text-xs text-slate-500">
              No conversations yet
            </div>
          ) : (
            threads.map((thread) => {
              const active = thread.thread_id === activeThreadId;
              return (
                <button
                  key={thread.thread_id}
                  type="button"
                  onClick={() => onSelectThread(thread.thread_id)}
                  className={`group flex w-full items-start gap-2 rounded-xl border px-3 py-2.5 text-left transition ${
                    active
                      ? "border-indigo-400/30 bg-indigo-500/10 text-white"
                      : "border-transparent text-slate-300 hover:border-white/10 hover:bg-white/[0.04]"
                  }`}
                >
                  <MessageSquare className="mt-0.5 h-4 w-4 shrink-0 text-slate-500 group-hover:text-slate-300" />
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium">
                      {thread.title || thread.thread_id.slice(0, 8)}
                    </span>
                    {thread.last_message && (
                      <span className="mt-0.5 block truncate text-xs text-slate-500">
                        {thread.last_message}
                      </span>
                    )}
                  </span>
                </button>
              );
            })
          )}
        </div>
      </div>

      <div className="border-t border-white/10 p-4">
        <div className="rounded-xl border border-amber-400/15 bg-amber-400/[0.06] p-3 text-xs leading-5 text-amber-100/80">
          Answers are limited to factual scheme details such as expense ratio, exit load, SIP minimums, lock-in, riskometer, benchmark, and statement downloads.
        </div>
      </div>
    </aside>
  );
}
