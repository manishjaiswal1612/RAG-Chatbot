"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Composer } from "@/components/Composer";
import { Header } from "@/components/Header";
import { MessageList } from "@/components/MessageList";
import { Sidebar, type SessionThread } from "@/components/Sidebar";
import { sendChat, type ChatHistoryMessage } from "@/lib/api";
import type { UiMessage } from "@/types";

const MAX_HISTORY_MESSAGES = 6;
const EMPTY_MESSAGES: UiMessage[] = [];
let localId = 0;

type SessionState = {
  activeId: string;
  conversations: Record<string, UiMessage[]>;
};

function nextId(prefix: string) {
  localId += 1;
  return `${prefix}-${Date.now()}-${localId}`;
}

function createSession(): SessionState {
  return { activeId: nextId("thread"), conversations: {} };
}

function appendMessage(
  session: SessionState,
  conversationId: string,
  message: UiMessage,
): SessionState {
  const existing = session.conversations[conversationId] ?? [];
  return {
    ...session,
    conversations: {
      ...session.conversations,
      [conversationId]: [...existing, message],
    },
  };
}

function excludeMessage(
  session: SessionState,
  conversationId: string,
  messageId: string,
): SessionState {
  const messages = session.conversations[conversationId] ?? [];
  return {
    ...session,
    conversations: {
      ...session.conversations,
      [conversationId]: messages.map((message) =>
        message.id === messageId ? { ...message, excludeFromHistory: true } : message,
      ),
    },
  };
}

function threadTitle(messages: UiMessage[]) {
  const firstUser = messages.find((message) => message.role === "user");
  return firstUser ? firstUser.content.slice(0, 60) : "New chat";
}

function lastMessage(messages: UiMessage[]) {
  return messages.at(-1)?.content ?? null;
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : String(error);
}

export function ChatApp() {
  const [session, setSession] = useState<SessionState>(createSession);
  const [input, setInput] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const messages = session.conversations[session.activeId] ?? EMPTY_MESSAGES;

  const threads: SessionThread[] = Object.entries(session.conversations)
    .map(([id, conversationMessages]) => ({
      id,
      title: threadTitle(conversationMessages),
      lastMessage: lastMessage(conversationMessages),
    }))
    .sort((a, b) => b.id.localeCompare(a.id));

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, isSending]);

  const sendMessage = useCallback(
    async (presetText?: string) => {
      const text = (presetText ?? input).trim();
      if (!text || isSending) return;

      const conversationId = session.activeId;
      const history: ChatHistoryMessage[] = messages
        .filter(
          (message) =>
            !message.isError && !message.declined && !message.excludeFromHistory,
        )
        .slice(-MAX_HISTORY_MESSAGES)
        .map(({ role, content }) => ({ role, content }));

      const userMessageId = nextId("user");
      setError(null);
      setInput("");
      setSession((current) =>
        appendMessage(current, conversationId, {
          id: userMessageId,
          role: "user",
          content: text,
        }),
      );
      setIsSending(true);

      try {
        const response = await sendChat(text, history);
        setSession((current) =>
          appendMessage(current, conversationId, {
            id: nextId("assistant"),
            role: "assistant",
            content: response.answer,
            citation_url: response.citation_url,
            footer: response.footer,
            declined: response.declined,
            intent: response.intent,
            disclaimer: response.disclaimer,
          }),
        );
        if (response.declined) {
          setSession((current) =>
            excludeMessage(current, conversationId, userMessageId),
          );
        }
      } catch (err) {
        const detail = errorMessage(err);
        setError(detail);
        setSession((current) =>
          appendMessage(current, conversationId, {
            id: nextId("error"),
            role: "assistant",
            content: `Something went wrong: ${detail}`,
            isError: true,
          }),
        );
        setSession((current) =>
          excludeMessage(current, conversationId, userMessageId),
        );
      } finally {
        setIsSending(false);
      }
    },
    [input, isSending, messages, session.activeId],
  );

  const startNewChat = useCallback(() => {
    setSession((current) => ({ ...current, activeId: nextId("thread") }));
    setInput("");
    setError(null);
  }, []);

  const selectThread = useCallback((threadId: string) => {
    setSession((current) =>
      current.activeId === threadId ? current : { ...current, activeId: threadId },
    );
  }, []);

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
          activeThreadId={session.activeId}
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
