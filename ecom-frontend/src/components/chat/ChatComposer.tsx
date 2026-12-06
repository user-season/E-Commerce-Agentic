import type { FormEvent, RefObject } from "react";
import { Send } from "lucide-react";
import { MAX_MESSAGE_LENGTH } from "./chatHelpers";

interface ChatComposerProps {
  input: string;
  isSending: boolean;
  inputRef: RefObject<HTMLTextAreaElement | null>;
  onChange: (value: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
}

export function ChatComposer({
  input,
  isSending,
  inputRef,
  onChange,
  onSubmit,
}: ChatComposerProps) {
  return (
    <form className="chat-composer" onSubmit={onSubmit}>
      <label className="sr-only" htmlFor="chat-message-input">Tin nhắn</label>
      <textarea
        id="chat-message-input"
        ref={inputRef}
        value={input}
        maxLength={MAX_MESSAGE_LENGTH}
        placeholder="Nhập tin nhắn…"
        rows={1}
        disabled={isSending}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            event.currentTarget.form?.requestSubmit();
          }
        }}
      />
      <button
        type="submit"
        className="chat-send-button"
        aria-label="Gửi tin nhắn"
        disabled={isSending || !input.trim()}
      >
        <Send size={17} />
      </button>
    </form>
  );
}
