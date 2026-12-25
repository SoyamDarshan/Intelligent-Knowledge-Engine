// Everything the page asks the backend for.

export const API = "http://localhost:8000/api";

export interface Source {
  n: number;
  book: string;
  year: number | null;
  page: number;
  page_end: number;
  figure_page: number | null;
}

export interface Turn {
  question: string;
  answer: string;
  sources: Source[];
  searchedFor: string | null;
  state: "writing" | "done" | "failed";
}

export type MarkValue = "right" | "partly" | "wrong";

// The book passages the backend gave the model, numbered as the answer cites them.
function readSources(response: Response): Source[] {
  try {
    return JSON.parse(response.headers.get("X-Sources") || "[]");
  } catch {
    return [];
  }
}

// The question the backend searched the books for, when it sent one.
function readSearchedFor(response: Response): string | null {
  try {
    const text = JSON.parse(response.headers.get("X-Searched-For") || "null");
    return typeof text === "string" ? text : null;
  } catch {
    return null;
  }
}

function historyOf(turns: Turn[]) {
  return turns
    .filter((turn) => turn.state === "done")
    .flatMap((turn) => [
      { role: "user", content: turn.question },
      { role: "assistant", content: turn.answer },
    ]);
}

async function readText(response: Response, onText: (text: string) => void) {
  if (!response.body) throw new Error("No response body");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let text = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    text += decoder.decode(value, { stream: true });
    onText(text);
  }
}

// Asks one question and reports the turn each time more of the answer arrives.
export async function ask(
  question: string,
  earlier: Turn[],
  report: (turn: Turn) => void,
): Promise<void> {
  let turn: Turn = {
    question,
    answer: "",
    sources: [],
    searchedFor: null,
    state: "writing",
  };
  const update = (change: Partial<Turn>) => {
    turn = { ...turn, ...change };
    report(turn);
  };
  update({});
  try {
    const response = await fetch(`${API}/chat/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: question, history: historyOf(earlier) }),
    });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      const reason = body.detail || `the server answered ${response.status}`;
      update({ state: "failed", answer: `**No answer**: ${reason}` });
      return;
    }
    update({
      sources: readSources(response),
      searchedFor: readSearchedFor(response),
    });
    await readText(response, (answer) => update({ answer }));
    update({ state: "done" });
  } catch (error) {
    console.error(error);
    update({ state: "failed", answer: "**Cannot reach the backend.**" });
  }
}

async function getJson(path: string) {
  try {
    const response = await fetch(`${API}${path}`);
    return response.ok ? await response.json() : null;
  } catch {
    return null;
  }
}

export async function fetchBooks(): Promise<string[] | null> {
  return (await getJson("/library/books"))?.books ?? null;
}

// The model that answers when none is chosen (DEFAULT_MODEL on the backend).
export async function fetchDefaultModel(): Promise<string> {
  return (await getJson("/providers/"))?.default_model ?? "";
}

export function pageImageUrl(book: string, page: number): string {
  return `${API}/library/page?${new URLSearchParams({ book, page: String(page) })}`;
}

export async function saveMark(turn: Turn, mark: MarkValue): Promise<boolean> {
  const { question, answer, sources } = turn;
  try {
    const response = await fetch(`${API}/library/marks`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, answer, sources, mark }),
    });
    return response.ok;
  } catch {
    return false;
  }
}
