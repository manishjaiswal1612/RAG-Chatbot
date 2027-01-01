import { ExamplePrompts } from "@/components/ExamplePrompts";
import { MessageBubble } from "@/components/MessageBubble";
import { SchemeDirectory } from "@/components/SchemeDirectory";
import { TypingIndicator } from "@/components/TypingIndicator";
import type { UiMessage } from "@/types";

type MessageListProps = {
  messages: UiMessage[];
  isSending: boolean;
  onExampleSelect: (question: string) => void;
};

export function MessageList({ messages, isSending, onExampleSelect }: MessageListProps) {
  if (messages.length === 0 && !isSending) {
    return (
      <div>
        <SchemeDirectory onSelect={onExampleSelect} />
        <ExamplePrompts onSelect={onExampleSelect} />
      </div>
    );
  }

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-4 px-4 py-6">
      {messages.map((message) => (
        <MessageBubble key={message.id} message={message} />
      ))}
      {isSending && <TypingIndicator />}
    </div>
  );
}
