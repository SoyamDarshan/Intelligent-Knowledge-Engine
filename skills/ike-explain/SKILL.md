---
name: ike-explain
description: Use when the user runs /ike-explain, or asks for a topic to be explained, compared, laid out as a learning path or quizzed and mentions their books or IKE, as in "explain X from my books" or "use IKE to compare X and Y". Not for a request that mentions neither.
argument-hint: "<topic> [full lesson] | <A> vs <B> | learning path <topic> | quiz [topic] | history"
---

# Explain a topic from the user's books

Write one plain explanation of the topic, from the books in IKE, and save it as a Markdown file. The reader is a software engineer who is new to this topic.

## What is asked

| Request | Do |
| --- | --- |
| nothing, or `history` | Show the table in `~/.ike/explanations/history.md`, newest first, and ask which topic to open or explain. No file yet means no history: say so. |
| `quiz`, or `quiz <topic>` | Read `quiz.md` in this skill's folder and follow it |
| `<A> vs <B>`, or "compare A and B" | Read `compare.md` in this skill's folder and follow it |
| `learning path <topic>` | Read `path.md` in this skill's folder and follow it |
| any other topic | Follow sections 1 to 7 |

- A topic that is already in the history with a file: say when it was explained, and ask whether to open it, update it or make it a full lesson. Skip the question when the request already says which.
- When the user asks a question about an explanation written or opened in this conversation, read `questions.md` in this skill's folder and follow it.

## 1. Search the books

In Git Bash:

```bash
IKE="{{IKE_BACKEND}}"
"$IKE/.venv/Scripts/python.exe" "$IKE/ike.py" search "<topic>" --limit 5
```

`--book "<part of a name>"` searches one book. The output is a JSON list with `book`, `page`, `page_end` (PDF pages, not printed ones), `text` and `figure_page`. Read all of it: never cut it with `head`.

- Search the topic in at least two wordings, then once more for its costs or limits.
- Any exit code other than 0 means the books cannot be used. Show the error and stop.
- Results that only share a word with the topic do not count as covering it.
- When no wording gives a passage on the topic, list the wordings tried, say the books do not cover it, add the history row (section 7), and stop. Write no explanation. Do not explain it from memory unless the user then asks.

## 2. Look at figures

When a useful result has a `figure_page`, get the real page and open the PNG it names:

```bash
"$IKE/.venv/Scripts/python.exe" "$IKE/ike.py" page-image "<book>" <figure_page>
```

Say only what is visible in the picture. If it teaches the point, copy it beside the explanation and link it, with the book and PDF page in the caption. If it cannot be opened, say nothing about it.

## 3. Write

Before writing, state the one idea in one everyday sentence and list every term the reader will need.

Then read `history.md`. When a needed term has its own explanation, open that explanation and check that it teaches the term. If it does, give the term one sentence here and a link, such as `[hash function](<../hash-function/hash-function.md>)`. Use at most three such links, and explain every other term here.

Headings, in this order:

| Heading | Holds |
| --- | --- |
| `## The problem` | A concrete situation that goes wrong, and why |
| `## How it works` | The obvious fix, where it fails, then the idea step by step, with the reason for each step |
| `## When it applies` | When to use it, when not, and what it costs |
| `## In short` | Three to five lines to revise from |
| `## How this was checked` | Books and pages used, wordings searched, what is not checked |

When the user asks for a full lesson, put these before `In short`:

| Heading | Holds |
| --- | --- |
| `## Options` | Each way to do it: how it works, when to choose it, what it costs |
| `## Interview questions` | At least five, each with what it probes; no answers here |
| `## Model answers` | For each question: the answer, why, and a weak answer with why it fails |

How to explain:

- One running example with the fewest actors, usually two, and real values ("10 keys, 3 servers").
- Everyday words first. Give a term its name after the idea is understood, and explain it right there.
- One thought per sentence.
- Change one thing to show the fix or the contrast.
- At least one `**Your turn.**` question, placed just before the part that answers it.
- Say what the simple version hides.
- Work out every calculation again, and show where its numbers come from.

## 4. Draw every step with Mermaid

`How it works` is a walk of three to six numbered steps. Each step is: one sentence saying what happens, its own small diagram, then the reason for it.

| The point is | Use |
| --- | --- |
| Parts and connections, or items that move | `flowchart LR` |
| A decision | `flowchart TD` |
| Who does what, in which order | `sequenceDiagram`, each step repeating the earlier messages and adding one |
| One thing changing state | `stateDiagram-v2` |

- Keep the same boxes, names and order from step to step, so the reader sees only the change.
- Mark what changed: end a flowchart with `classDef changed fill:#ffd54a,stroke:#8a6d00,color:#000` and `class <ids> changed`.
- At most eight boxes. When the example does not fit, use a smaller example.
- The failing obvious fix gets a before and an after diagram.
- Put flowchart labels in double quotes: `A["Key 7"]`. Use no semicolons or HTML in labels.
- Check every box and arrow against the source or the running example.
- State once, above the first diagram: *Diagrams drawn for this explanation, not from a book.*
- Write each diagram as a `mermaid` code block in the explanation.

## 5. Cite

Every claim from a book has a footnote with a short quote, on one line. Footnotes go last in the file.

    Only a few keys move when a server is added.[^1]

    [^1]: *Example Book*, PDF page 42: "a small subset of the keys"

- Copy the quote from the returned `text`. Only joined line breaks and `...` for omissions may differ.
- When a passage runs over several pages, write `PDF pages 42-44`.
- Between the stars stands the `book` value, or a part of it that fits only one loaded book. Name the edition when two are loaded.
- Mark a claim the books do not support `(general knowledge, not checked)`.
- Mark invented names and numbers `invented for this example`.
- When books disagree, give both.

## 6. Check, save and show

1. Save to `~/.ike/explanations/<topic-slug>/<topic-slug>.md`. It quotes the user's books, so never save it in a repository. A slug is the name in lower case, with every run of other characters than letters and digits turned into one hyphen. When a file cannot be written, say so, give the text in the chat, and add no history row for it.
2. If that file exists, update it. Keep text the user added and the section `## Your questions`.
3. Check the quotes:

```bash
"$IKE/.venv/Scripts/python.exe" "$IKE/ike.py" check-quotes "<path of the file>"
```

Exit code 0 means every quote stands on its page. With exit code 1, correct each footnote listed in `problems` to the exact text of the book, or remove the claim, and run it again. With any other exit code, say that the quotes were not checked, and why.

4. Add the history row (section 7).
5. Show it: with a `SendUserFile` tool, send the Markdown file. Without one, give the full path.
6. In the reply, give the one idea in a sentence or two, and anything not checked. Do not repeat the explanation.

## 7. History

`~/.ike/explanations/history.md` lists every request, newest first. Read it, then add one row directly under the `| --- |` line. Never change or remove an older row. Create the file when it is missing:

```markdown
# Explanations

| Date | Topic | What was done | The one idea |
| --- | --- | --- | --- |
| 2026-01-31 | [Example topic](<example-topic/example-topic.md>) | short | One everyday sentence. |
| 2026-01-30 | Another topic | not in the books | Tried: "first wording", "second wording" |
```

`What was done` is `short`, `full lesson`, `updated`, `comparison`, `path`, `question` or `not in the books`. Opening an old explanation or taking a quiz adds no row.
