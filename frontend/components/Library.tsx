import React, { useEffect, useState } from "react";
import { fetchBooks } from "@/lib/chat";
import { UploadZone } from "./UploadZone";

export function Library() {
  const [books, setBooks] = useState<string[] | null>(null);
  const [wanted, setWanted] = useState("");

  useEffect(() => {
    fetchBooks().then(setBooks);
  }, []);

  const shown = (books ?? []).filter((name) =>
    name.toLowerCase().includes(wanted.toLowerCase()),
  );

  return (
    <div className="flex h-full flex-col gap-3">
      <h2 className="text-xs font-semibold text-mute">
        Library{books && ` · ${books.length} books`}
      </h2>
      <input
        value={wanted}
        onChange={(event) => setWanted(event.target.value)}
        placeholder="Find a book"
        aria-label="Find a book"
        className="rounded-lg border border-line bg-paper px-3 py-1.5 text-sm"
      />
      <ul className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden text-sm">
        {shown.map((name, index) => (
          <li
            key={`${name}-${index}`}
            className="break-words border-b border-line py-1.5"
          >
            {name}
          </li>
        ))}
      </ul>
      <UploadZone />
    </div>
  );
}
