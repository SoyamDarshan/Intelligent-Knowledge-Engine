import React, { useState } from "react";
import ReactMarkdown, { Components } from "react-markdown";
import { MarkValue, Source, Turn, saveMark } from "@/lib/chat";
import { cn } from "@/lib/utils";

const MARKS: { value: MarkValue; label: string }[] = [
  { value: "right", label: "Right" },
  { value: "partly", label: "Partly" },
  { value: "wrong", label: "Wrong" },
];

interface AnswerProps {
  turn: Turn;
  selected: number | null;
  onSelect: (source: Source) => void;
}

// Page numbers are PDF pages, counted from 1, which can differ from the printed ones.
function pages(source: Source): string {
  const range =
    source.page === source.page_end
      ? `PDF p. ${source.page}`
      : `PDF pp. ${source.page}-${source.page_end}`;
  return source.figure_page
    ? `${range}, figure on p. ${source.figure_page}`
    : range;
}

// Turns "[2]" and "[2, 4]" into links, one per number, so each can be clicked.
function linkCitations(answer: string): string {
  return answer.replace(/\[(\d+(?:\s*,\s*\d+)*)\]/g, (_, numbers: string) =>
    numbers
      .split(",")
      .map((n) => `[\\[${n.trim()}\\]](#cite-${n.trim()})`)
      .join(""),
  );
}

function Marks({ turn }: { turn: Turn }) {
  const [chosen, setChosen] = useState<MarkValue | null>(null);
  const [failed, setFailed] = useState(false);

  const choose = async (value: MarkValue) => {
    const saved = await saveMark(turn, value);
    setFailed(!saved);
    if (saved) setChosen(value);
  };

  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <span className="text-mute">Is this answer right?</span>
      {MARKS.map(({ value, label }) => (
        <button
          key={value}
          type="button"
          aria-pressed={chosen === value}
          onClick={() => choose(value)}
          className="rounded-lg border border-line px-3 py-1 aria-pressed:border-accent aria-pressed:bg-accent aria-pressed:text-white"
        >
          {label}
        </button>
      ))}
      {failed && <span className="text-danger">Not saved. Try again.</span>}
    </div>
  );
}

function citationLinks(
  sources: Source[],
  onSelect: (source: Source) => void,
): Components {
  return {
    a: ({ href, children }) => {
      if (!href?.startsWith("#cite-")) {
        return (
          <a href={href} target="_blank" rel="noreferrer" className="underline">
            {children}
          </a>
        );
      }
      const n = Number(href.slice("#cite-".length));
      const source = sources.find((found) => found.n === n);
      return (
        <button
          type="button"
          disabled={!source}
          onClick={() => source && onSelect(source)}
          className="align-super font-sans text-xs font-semibold text-accent"
        >
          {children}
        </button>
      );
    },
  };
}

interface SourceListProps {
  sources: Source[];
  selected: number | null;
  onSelect: (source: Source) => void;
}

function SourceList({ sources, selected, onSelect }: SourceListProps) {
  if (sources.length === 0) return null;
  return (
    <ol className="space-y-1 border-t border-line pt-2 text-xs">
      {sources.map((source) => (
        <li key={source.n}>
          <button
            type="button"
            aria-pressed={selected === source.n}
            onClick={() => onSelect(source)}
            className={cn(
              "w-full rounded-md border border-transparent px-2 py-1 text-left text-mute",
              "aria-pressed:border-accent aria-pressed:text-ink",
            )}
          >
            <b className="text-accent">[{source.n}]</b> {source.book}
            {source.year && !source.book.includes(String(source.year))
              ? ` (${source.year})`
              : ""}
            , {pages(source)}
          </button>
        </li>
      ))}
    </ol>
  );
}

export function Answer({ turn, selected, onSelect }: AnswerProps) {
  const components = citationLinks(turn.sources, onSelect);

  return (
    <article className="flex flex-col gap-3">
      <h2 className="font-serif text-xl font-semibold leading-snug">
        {turn.question}
      </h2>
      {turn.searchedFor !== null && (
        <p className="text-sm text-mute">Searched for: {turn.searchedFor}</p>
      )}
      <div className="answer-text font-serif text-[17px] leading-7">
        <ReactMarkdown components={components}>
          {linkCitations(turn.answer)}
        </ReactMarkdown>
      </div>
      {turn.state === "writing" && (
        <p className="animate-pulse text-sm text-mute">Writing the answer…</p>
      )}
      <SourceList
        sources={turn.sources}
        selected={selected}
        onSelect={onSelect}
      />
      {turn.state === "done" && <Marks turn={turn} />}
    </article>
  );
}
