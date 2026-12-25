import assert from "node:assert";
import test from "node:test";
import { ask } from "../lib/chat.ts";

const SOURCES = JSON.stringify([
  { n: 1, book: "A Book", year: 2017, page: 3, page_end: 3, figure_page: null },
]);

// Asks one question of a backend that gives this reply, and returns every turn reported.
async function turnsFor(reply) {
  globalThis.fetch = async () => reply;
  const turns = [];
  await ask("and what about it?", [], (turn) => turns.push(turn));
  return turns;
}

function answerWith(headers) {
  return new Response("An answer [1].", {
    headers: { "X-Sources": SOURCES, ...headers },
  });
}

test("R21: the searched question is on every turn from the sources on", async () => {
  const header = JSON.stringify("What is write skew?");
  const turns = await turnsFor(answerWith({ "X-Searched-For": header }));
  const first = turns.findIndex((turn) => turn.sources.length > 0);

  assert.ok(first >= 0);
  for (const turn of turns.slice(first)) {
    assert.strictEqual(turn.searchedFor, "What is write skew?");
  }
  assert.strictEqual(turns.at(-1).state, "done");
});

test("R22: without the header the searched question is null on every turn", async () => {
  const turns = await turnsFor(answerWith({}));

  for (const turn of turns) assert.strictEqual(turn.searchedFor, null);
  assert.strictEqual(turns.at(-1).state, "done");
});

test("R23: a header that is not a JSON text gives null and the answer arrives", async () => {
  for (const header of ["What is write skew?", "5"]) {
    const turns = await turnsFor(answerWith({ "X-Searched-For": header }));

    assert.strictEqual(turns.at(-1).searchedFor, null);
    assert.strictEqual(turns.at(-1).answer, "An answer [1].");
    assert.strictEqual(turns.at(-1).state, "done");
  }
});

test("R24: an error reply leaves a failed turn with no searched question", async () => {
  const reply = new Response(JSON.stringify({ detail: "No model" }), {
    status: 503,
  });
  const turns = await turnsFor(reply);

  assert.strictEqual(turns.at(-1).state, "failed");
  assert.strictEqual(turns.at(-1).searchedFor, null);
});
