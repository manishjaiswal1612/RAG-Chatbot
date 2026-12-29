const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ??
  (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "");

export type ThreadSummary = {
  thread_id: string;
  title: string | null;
  created_at: string;
  last_message: string | null;
};

export type StoredMessage = {
  role: "user" | "assistant";
  content: string;
};

export type ChatResponse = {
  answer: string;
  citation_url?: string | null;
  footer?: string;
  declined?: boolean;
  intent?: string;
  disclaimer?: string;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
    cache: "no-store",
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body);
    } catch {
      detail = (await response.text().catch(() => "")) || detail;
    }
    throw new Error(detail);
  }

  return response.json() as Promise<T>;
}

export function listThreads() {
  return request<{ threads: ThreadSummary[] }>("/api/threads");
}

export function createThread() {
  return request<{ thread_id: string }>("/api/threads", { method: "POST" });
}

export function getMessages(threadId: string) {
  return request<{ thread_id: string; messages: StoredMessage[] }>(
    `/api/threads/${encodeURIComponent(threadId)}/messages`,
  );
}

export function sendChat(threadId: string, message: string) {
  return request<ChatResponse>("/api/chat", {
    method: "POST",
    body: JSON.stringify({ thread_id: threadId, message }),
  });
}
