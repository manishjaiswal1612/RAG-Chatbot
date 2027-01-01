const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ??
  (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "");

export type ChatHistoryMessage = {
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

export type Coverage = {
  schemes: number;
  sources: number;
  indexed_chunks: number;
  last_updated: string | null;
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

export function getCoverage() {
  return request<Coverage>("/api/coverage");
}

export function sendChat(message: string, history: ChatHistoryMessage[]) {
  return request<ChatResponse>("/api/chat", {
    method: "POST",
    body: JSON.stringify({ message, history }),
  });
}
