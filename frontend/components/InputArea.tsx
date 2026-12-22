import React, { useState, KeyboardEvent } from "react";

interface InputAreaProps {
  onSend: (message: string) => void;
  disabled?: boolean;
}

export function InputArea({ onSend, disabled }: InputAreaProps) {
  const [input, setInput] = useState("");

  const handleSend = () => {
    if (input.trim() && !disabled) {
      onSend(input);
      setInput("");
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="flex items-stretch gap-2">
      <textarea
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="Ask your books"
        aria-label="Question"
        rows={2}
        disabled={disabled}
        className="flex-1 resize-none rounded-lg border border-line bg-paper px-3 py-2"
      />
      <button
        type="button"
        onClick={handleSend}
        disabled={!input.trim() || disabled}
        className="rounded-lg bg-accent px-5 text-white disabled:opacity-50"
      >
        Ask
      </button>
    </div>
  );
}
