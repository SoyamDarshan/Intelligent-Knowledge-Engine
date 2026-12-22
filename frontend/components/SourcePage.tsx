import React, { useState } from "react";
import Image from "next/image";
import { pageImageUrl } from "@/lib/chat";

export interface OpenPage {
  book: string;
  page: number;
}

interface SourcePageProps {
  open: OpenPage | null;
  onTurn: (page: number) => void;
}

function PageImage({ book, page }: OpenPage) {
  const [missing, setMissing] = useState(false);
  if (missing) {
    return (
      <p className="p-6 text-sm text-mute">
        There is no page picture here. The book may not be a PDF, or the page is
        past its end.
      </p>
    );
  }
  return (
    <Image
      unoptimized
      src={pageImageUrl(book, page)}
      alt={`${book}, PDF page ${page}`}
      width={900}
      height={1200}
      onError={() => setMissing(true)}
      className="mx-auto h-auto w-full max-w-2xl bg-white shadow-md"
    />
  );
}

export function SourcePage({ open, onTurn }: SourcePageProps) {
  if (!open) {
    return (
      <p className="text-sm text-mute">
        Ask a question, and the page it was answered from shows here.
      </p>
    );
  }
  const button = "rounded-lg border border-line px-3 py-1 disabled:opacity-40";
  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center gap-2 text-sm">
        <span className="mr-auto text-mute">
          {open.book}, PDF p. {open.page}
        </span>
        <button
          type="button"
          className={button}
          disabled={open.page <= 1}
          onClick={() => onTurn(open.page - 1)}
        >
          Previous
        </button>
        <button
          type="button"
          className={button}
          onClick={() => onTurn(open.page + 1)}
        >
          Next
        </button>
      </div>
      <PageImage key={`${open.book}#${open.page}`} {...open} />
    </div>
  );
}
