# Learning path

`learning path <big topic>`: list what to understand first, in order. It explains none of the topics itself. No topic given: ask for one.

1. Search the big topic in at least two wordings. Note every idea its passages rely on.
2. Search each of those ideas once, to find where the books teach it.
3. Choose four to eight topics. Leave out what a software engineer already knows, and say in one line what was left out. When more than eight are needed, split the big topic and ask which part to do. When fewer than four are needed, say that no path is needed, name them, offer to explain the big topic, and write no file.
4. Order them so that each one needs only those before it. Of two that need each other, the one easier to explain alone comes first. The big topic comes last.

When the books do not cover the big topic, follow section 1 of `SKILL.md` and stop.

Write:

| Heading | Holds |
| --- | --- |
| `## Where this leads` | What the reader can explain or decide at the end, in two or three lines |
| `## The order` | One `flowchart TD`, an arrow from each topic to the ones that need it |
| `## The topics` | A numbered list, in order |
| `## How this was checked` | Books and pages, wordings searched, what was left out |

Each topic in the list has:

- its name, linked to its own explanation when that file exists, otherwise followed by `not explained yet`;
- one sentence saying what it is;
- one sentence saying why it comes before the next, except for the last;
- the book and PDF pages that teach it, or `not found in the books`.

An order the books do not state is the writer's judgement: say so once in `How this was checked`.

Save as `~/.ike/explanations/<topic-slug>-path/<topic-slug>-path.md`. In the history, `What was done` is `path`. Asked again, update the links and keep the order unless the user asks for a new one. End by offering to explain the first topic that is not explained yet, or a quiz when all are.
