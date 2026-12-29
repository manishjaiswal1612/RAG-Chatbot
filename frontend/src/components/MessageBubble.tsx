import { ExternalLink } from "lucide-react";
import type { UiMessage } from "@/types";

type MessageBubbleProps = {
  message: UiMessage;
};

export function MessageBubble({ message }: MessageBubbleProps) {
  const isUser = message.role === "user";

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[min(42rem,calc(100%-1rem))] rounded-2xl border px-4 py-3 text-sm leading-6 shadow-sm ${
          isUser
            ? "border-indigo-400/20 bg-gradient-to-br from-indigo-500 to-indigo-600 text-white"
            : message.isError
              ? "border-red-400/20 bg-red-500/10 text-red-100"
              : "border-white/10 bg-[#111a2e] text-slate-200"
        }`}
      >
        <p className="whitespace-pre-wrap">{message.content}</p>

        {!isUser && message.citation_url && (
          <a
            href={message.citation_url}
            target="_blank"
            rel="noopener noreferrer"
            title={message.citation_url}
            className="mt-3 inline-flex max-w-full items-center gap-1.5 rounded-lg bg-white/[0.04] px-2.5 py-1.5 text-xs text-sky-300 transition hover:bg-white/[0.08] hover:text-sky-200"
          >
            <ExternalLink className="h-3.5 w-3.5 shrink-0" />
            <span className="truncate">{message.citation_url}</span>
          </a>
        )}

        {!isUser && (message.footer || message.disclaimer || message.intent) && (
          <div className="mt-3 space-y-1.5 border-t border-white/10 pt-3 text-[11px] text-slate-500">
            {message.footer && <p>{message.footer}</p>}
            {message.disclaimer && <p>{message.disclaimer}</p>}
            {message.declined && message.intent && (
              <p className="text-amber-300/80">Handled by guardrail: {message.intent}</p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
