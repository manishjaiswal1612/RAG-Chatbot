"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Composer } from "@/components/Composer";
import { Header } from "@/components/Header";
import { MessageList } from "@/components/MessageList";
import { Sidebar } from "@/components/Sidebar";
import {
  createThread,
  getMessages,
  listThreads,
  sendChat,
  type ThreadSummary,
} from "@/lib/api";
import type { UiMessage } from "@/types";

const THREAD_STORAGE_KEY = "mf_thread_id";
let localId = 0;

function nextId(prefix: string) {
  localId += 1;
  return `${prefix}-${Date.now()}-${localId}`;
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : String(error);
}

export function ChatApp() {
  const [threads, setThreads] = useState<ThreadSummary[]>([]);
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [messages, setMessages] = useState<UiMessage[]>([]);
  const [input, setInput] = useState("");
  const [isLoadingThreads, setIsLoadingThreads] = useState(true);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const refreshThreads = useCallback(async () => {
    try {
      const data = await listThreads();
      setThreads(data.threads);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setIsLoadingThreads(false);
    }
  }, []);

  const loadThread = useCallback(async (threadId: string) => {
    setActiveThreadId(threadId);
    sessionStorage.setItem(THREAD_STORAGE_KEY, threadId);
    setMessages([]);
    setError(null);
    try {
      const data = await getMessages(threadId);
      setMessages(
        data.messages.map((message, index) => ({
          id: `stored-${threadId}-${index}`,
          role: message.role,
          content: message.content,
        })),
      );
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function init() {
      await refreshThreads();
      if (cancelled) return;
      const storedThreadId = sessionStorage.getItem(THREAD_STORAGE_KEY);
      if (storedThreadId) {
        await loadThread(storedThreadId);
      }
    }

    void init();
    return () => {
      cancelled = true;
    };
  }, [loadThread, refreshThreads]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, isSending]);

  const sendMessage = useCallback(
    async (presetText?: string) => {
      const text = (presetText ?? input).trim();
      if (!text || isSending) return;

      setError(null);
      setInput("");
      setMessages((current) => [
        ...current,
        { id: nextId("user"), role: "user", content: text },
      ]);
      setIsSending(true);

      try {
        let threadId = activeThreadId;
        if (!threadId) {
          const created = await createThread();
          threadId = created.thread_id;
          setActiveThreadId(threadId);
          sessionStorage.setItem(THREAD_STORAGE_KEY, threadId);
        }

        const response = await sendChat(threadId, text);
        setMessages((current) => [
          ...current,
          {
            id: nextId("assistant"),
            role: "assistant",
            content: response.answer,
            citation_url: response.citation_url,
            footer: response.footer,
            declined: response.declined,
            intent: response.intent,
            disclaimer: response.disclaimer,
          },
        ]);
        void refreshThreads();
      } catch (err) {
        const detail = errorMessage(err);
        setError(detail);
        setMessages((current) => [
          ...current,
          {
            id: nextId("error"),
            role: "assistant",
            content: `Something went wrong: ${detail}`,
            isError: true,
          },
        ]);
      } finally {
        setIsSending(false);
      }
    },
    [activeThreadId, input, isSending, refreshThreads],
  );

  const startNewChat = useCallback(async () => {
    setError(null);
    try {
      const created = await createThread();
      await loadThread(created.thread_id);
      void refreshThreads();
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [loadThread, refreshThreads]);

  const selectThread = useCallback(
    (threadId: string) => {
      if (threadId !== activeThreadId) {
        void loadThread(threadId);
      }
    },
    [activeThreadId, loadThread],
  );

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-[#060913] text-slate-100">
      <Header />

      {error && (
        <div className="flex items-center justify-between border-b border-red-400/20 bg-red-500/10 px-4 py-2 text-sm text-red-200">
          <span>{error}</span>
          <button
            type="button"
            onClick={() => setError(null)}
            className="ml-4 rounded-lg px-2 py-1 text-xs text-red-200/80 transition hover:bg-red-400/10 hover:text-red-100"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="flex min-h-0 flex-1">
        <Sidebar
          threads={threads}
          activeThreadId={activeThreadId}
          isLoading={isLoadingThreads}
          onNewChat={startNewChat}
          onSelectThread={selectThread}
        />

        <main className="flex min-w-0 flex-1 flex-col">
          <div className="min-h-0 flex-1 overflow-y-auto">
            <MessageList
              messages={messages}
              isSending={isSending}
              onExampleSelect={(question) => void sendMessage(question)}
            />
            <div ref={messagesEndRef} />
          </div>
          <Composer
            value={input}
            onChange={setInput}
            onSubmit={() => void sendMessage()}
            isSending={isSending}
          />
        </main>
      </div>
    </div>
  );
}
