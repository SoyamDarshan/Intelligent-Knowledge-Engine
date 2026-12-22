import React, { useEffect, useRef, useState } from "react";
import { Source, Turn, ask, fetchDefaultModel } from "@/lib/chat";
import { Answer } from "./Answer";
import { InputArea } from "./InputArea";
import { Library } from "./Library";
import { OpenPage, SourcePage } from "./SourcePage";

interface Selection extends OpenPage {
  turn: number;
  n: number;
}

function selectionOf(turn: number, source: Source): Selection {
  const page = source.figure_page ?? source.page;
  return { turn, n: source.n, book: source.book, page };
}

function useChat() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [selection, setSelection] = useState<Selection | null>(null);
  const writing = turns.some((turn) => turn.state === "writing");

  const send = (question: string) => {
    const index = turns.length;
    let opened = false;
    return ask(question, turns, (turn) => {
      setTurns((all) => [...all.slice(0, index), turn]);
      if (!opened && turn.sources.length > 0) {
        opened = true;
        setSelection(selectionOf(index, turn.sources[0]));
      }
    });
  };

  return { turns, selection, setSelection, writing, send };
}

interface AnswersProps {
  turns: Turn[];
  selection: Selection | null;
  onSelect: (selection: Selection) => void;
}

function Answers({ turns, selection, onSelect }: AnswersProps) {
  const newest = useRef<HTMLDivElement>(null);

  useEffect(() => {
    newest.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [turns.length]);

  return (
    <div className="min-h-0 flex-1 space-y-8 overflow-y-auto">
      {turns.length === 0 && (
        <p className="text-mute">Ask your books a question.</p>
      )}
      {turns.map((turn, index) => (
        <div key={index} ref={index === turns.length - 1 ? newest : null}>
          <Answer
            turn={turn}
            selected={selection?.turn === index ? selection.n : null}
            onSelect={(source) => onSelect(selectionOf(index, source))}
          />
        </div>
      ))}
    </div>
  );
}

export function ChatWindow() {
  const { turns, selection, setSelection, writing, send } = useChat();
  const [model, setModel] = useState<string | null>(null);
  useEffect(() => {
    fetchDefaultModel().then(setModel);
  }, []);

  const panel = "min-h-0 rounded-xl border border-line bg-panel p-4";
  return (
    <div className="flex h-full w-full flex-col">
      <header className="flex items-center gap-4 border-b border-line bg-panel px-5 py-2.5">
        <b className="text-lg">I.K.E.</b>
        <span className="text-sm text-mute">
          {model === "" ? "backend offline" : model}
        </span>
      </header>
      <main className="grid min-h-0 flex-1 gap-3.5 overflow-y-auto p-3.5 lg:grid-cols-[220px_1fr_1fr] lg:overflow-hidden">
        <section className={`${panel} hidden lg:block`}>
          <Library />
        </section>
        <section className={`${panel} flex flex-col gap-3`}>
          <Answers
            turns={turns}
            selection={selection}
            onSelect={setSelection}
          />
          <InputArea onSend={send} disabled={writing} />
        </section>
        <section className={`${panel} overflow-y-auto`}>
          <SourcePage
            open={selection}
            onTurn={(page) => setSelection(selection && { ...selection, page })}
          />
        </section>
      </main>
    </div>
  );
}
