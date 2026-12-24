# Quiz

Ask the user about an explanation they already have, and record the result in `~/.ike/explanations/quiz.md`.

## Pick the topic

`quiz <topic>` asks about that topic. `quiz` alone takes the topic that has been due longest.

- Only topics with an explanation file count. Learning paths are not quizzed.
- A topic never quizzed is due the day after its first row in `history.md`.
- Any other topic is due on the `Next` date of its latest row in `quiz.md`. `done` means it is no longer due.
- The latest row of a topic is the one nearest the top of the table. Two topics due on the same day: take the one explained first.
- An explanation with no row in `history.md` is due now.
- Nothing due: say which topic comes next and when, and offer to quiz it now. When every topic is `done`, say so and offer the one quizzed longest ago.
- `quiz <topic>` fits more than one explanation: ask which. It names a learning path: say that paths are not quizzed and offer its first explained topic.
- No explanation yet: say so and stop.

## Ask

Read the explanation first. Prepare four questions from it, and only from it:

1. The one idea, in the user's own words.
2. A prediction: the running example with one number or part changed.
3. When not to use it, or what it costs.
4. A step of `How it works`: why it is needed.

For a comparison, questions 2 and 4 come from the shared situation: what each of the two does when it changes, and which to choose then.

Every point in the `Missed` cell of the topic's latest quiz row is asked again first, in new words. Each takes the place of one of the four questions, so there are still four; with more than four missed points, ask the first four.

- Ask one question per message, and wait for the answer. Do not show the other questions or any answer.
- After each answer say `right`, `partly` or `wrong`, then the correct answer in one to three sentences with the section it stands in. "I don't know" counts as wrong.
- When the user stops early, record only the questions answered. No answer given: record nothing.

## Record

Add one row directly under the table's header line. Never change an older row. Create the file when it is missing:

```markdown
# Quizzes

| Date | Topic | Right | Missed | Next |
| --- | --- | --- | --- | --- |
| 2026-01-31 | Example topic | 3 of 4 | why a removed server moves one range | 2026-02-01 |
```

`Right` counts only answers judged `right`, out of the questions answered. `Missed` names each point judged `partly` or `wrong` in a few words, or `none`. Earlier missed points that were not asked again stay in `Missed`.

`Next` is given by the first line that fits:

| Result | Next |
| --- | --- |
| Any answer partly or wrong, or stopped early | tomorrow |
| All right, before the topic was due | the date it was already due; `done` stays `done` |
| All right, first quiz of the topic | in 3 days |
| All right, latest row was 1 day from its `Date` to its `Next` | in 3 days |
| All right, latest row was 3 days from its `Date` to its `Next` | in 7 days |
| All right, latest row was 7 days from its `Date` to its `Next` | `done` |

Any other gap in the latest row counts as 1 day.

End with the score, what to read again, and the next date.
