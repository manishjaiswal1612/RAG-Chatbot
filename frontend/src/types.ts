export type UiMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citation_url?: string | null;
  footer?: string;
  declined?: boolean;
  intent?: string;
  disclaimer?: string;
  isError?: boolean;
  excludeFromHistory?: boolean;
};
