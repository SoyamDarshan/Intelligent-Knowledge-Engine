# Follow-up questions

When the user asks something about the topic of an explanation that was written or opened in this conversation, answer it and keep the answer in that explanation. Requests about layout, length or files are not follow-up questions. When the question fits more than one of these explanations, use the one worked on last. A question about a learning path is answered in the chat only.

1. Answer from the explanation when it holds the answer.
2. Otherwise search the books in at least two wordings, as in section 1 of `SKILL.md`.
3. Give the answer in the chat, in plain words, with the book and page.
4. Add it to the explanation, in the section `## Your questions`, placed directly before `## How this was checked`. Create the section when it is missing. Newest question last:

```markdown
### Why does key 91 go to server A?

*Asked 2026-01-31.* No server stands between 91 and 99, so the walk goes round to 0 and meets A at 25.[^12]
```

- The heading is the user's question, shortened if it is long.
- One to five sentences, using the running example of the explanation. Add a small diagram only when the order or the structure is the answer.
- Footnotes continue the numbering of the file, and their definitions go last with the others.
- When the question shows that a passage is wrong or unclear, correct that passage too and say so.
- Two questions in one message get two entries.
- When the books answer only a part, give that part and say what is missing.
- When the books do not answer it, write `Not in the books. Tried:` and the wordings, and offer an answer from general knowledge. If the user accepts, add that answer marked `(general knowledge, not checked)`.
- The same question asked again: point to the answer already there, and improve it if it did not help.

After adding or improving an answer, check the quotes (section 6 of `SKILL.md`) and add a history row with `question` under `What was done` and the question in the last cell.
