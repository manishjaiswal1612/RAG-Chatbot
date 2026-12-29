"use client";

import { useEffect, useRef } from "react";
import { Send } from "lucide-react";

type ComposerProps = {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  isSending: boolean;
};

export function Composer({ value, onChange, onSubmit, isSending }: ComposerProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 168)}px`;
  }, [value]);

  return (
    <div className="border-t border-white/10 bg-[#0b1120]/95 p-3 backdrop-blur md:p-4">
      <div className="mx-auto flex max-w-4xl items-end gap-3 rounded-2xl border border-white/10 bg-[#0f172a] p-2 shadow-xl shadow-black/20 focus-within:border-indigo-400/40">
        <textarea
          ref={textareaRef}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              onSubmit();
            }
          }}
          rows={1}
          placeholder="Ask a factual question about HDFC schemes…"
          className="max-h-40 flex-1 resize-none bg-transparent px-3 py-2.5 text-sm text-white placeholder:text-slate-500 focus:outline-none"
        />
        <button
          type="button"
          onClick={onSubmit}
          disabled={isSending || !value.trim()}
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-500 text-white transition hover:bg-indigo-400 disabled:cursor-not-allowed disabled:opacity-40"
          aria-label="Send message"
        >
          <Send className="h-4 w-4" />
        </button>
      </div>
      <p className="mx-auto mt-2 max-w-4xl text-center text-[11px] text-slate-500">
        Press Enter to send, Shift+Enter for a new line. No investment advice is provided.
      </p>
    </div>
  );
}
