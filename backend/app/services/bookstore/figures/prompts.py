"""The questions put to the vision model, one text per version.

A stored description records the version that made it, so pages made with an older text can be
found and redone. Add a new version; never edit an old one.
"""

NO_FIGURE = "NONE"

_V1 = (
    "This is a page from a technical book. Describe each diagram or figure on it for a search "
    "index: what it shows, its labelled parts and how they connect, and its caption. State only "
    "what is visible; do not add outside knowledge. At most 150 words. If there is no figure, "
    f"answer {NO_FIGURE}."
)

_V2 = f"""This is one page of a book. Describe every picture on it for a search index.
A picture is a photograph, drawing, painting, diagram, chart, screenshot or storyboard. A \
painting, an illustration, a chapter-opening picture and a page that is mostly one artwork all \
count as pictures, even when the rest of the page is text. A screenshot or diagram is one \
picture, however much text is inside it. Body text, code listings, tables, page numbers and \
decorative rules are not pictures.

Write one numbered item per picture, in reading order, each picture once, in exactly this form:
1. KIND: photograph, drawing, painting, diagram, chart, screenshot or storyboard
   SEEN: what the eye sees in the picture alone: subjects, pose, which way they face, counts, \
colours, layout. At most 50 words.
   PRINTED: words printed on the picture itself, copied exactly, or "none"
   CAPTION: the short caption set beside or under the picture (usually starting "Figure" or \
"Fig."), copied exactly, or "none". A paragraph of body text is not a caption.
   NEARBY: at most 20 words on what the body text next to it says about it, or "none"

Rules:
- SEEN comes from the picture only, never from the caption or the body text.
- Do not name a person, character or place, even if the text near the picture does. Say what \
you see: "a cartoon cricket", "a man at a desk". A name may appear only in PRINTED or CAPTION, \
where it is copied.
- Count carefully; give a number only if you counted it. If you cannot tell a direction, a \
count or a word, say that in SEEN instead of guessing.
- Do not repeat an item. At most 5 items; if there are more pictures, describe the group as one.
- Write only the items. No introduction, no notes, no second attempt after the last item.
- If the page has no picture, answer with the single word {NO_FIGURE} and nothing else."""

_V3 = f"""This is one page of a book. Below the questions is what the book's own text says about \
this page. Describe every picture on the page for a search index, using the image for what is \
seen and the text for what the book says about it. Decide from the image alone whether the \
page has a picture; the text never decides that.
A picture is a photograph, drawing, painting, diagram, chart, screenshot or storyboard. A \
painting, an illustration, a chapter-opening picture and a page that is mostly one artwork all \
count as pictures, even when the rest of the page is text. A screenshot or diagram is one \
picture, however much text is inside it. Body text, code listings, tables, page numbers and \
decorative rules are not pictures. A page that is one picture divided into parts is one picture.

Write one numbered item per picture, in reading order, each picture once, in exactly this form:
1. KIND: photograph, drawing, painting, diagram, chart, screenshot or storyboard
   SEEN: what the eye sees in the picture alone: subjects, pose, which way they face, counts, \
colours, layout. At most 50 words. Only what you can see.
   BOOK SAYS: what the book text below states about this very picture, in at most 40 words: \
what it shows, or how its parts, or it and the other pictures on the page, relate. The text \
counts if it names the picture (a figure number, a caption, "above", "below"), describes what \
is drawn, or is notes written beside the parts of the picture (then say what the notes say \
the parts do or how they differ). Text that only discusses the same topic and does not mention \
the picture is not about it. Then write "none".
   PRINTED: words printed on the picture itself, copied exactly, or "none"
   CAPTION: the short caption set beside or under the picture (usually starting "Figure" or \
"Fig."), copied exactly, or "none". A paragraph of body text, a chapter title and a section \
heading are not captions.

Rules:
- SEEN comes from the picture alone. A thing that only the text mentions never goes in SEEN, \
even when the text is clear; put it in BOOK SAYS, or leave it out if it is not about this picture.
- BOOK SAYS repeats the book, in short words. Add nothing from your own knowledge. Do not say \
the picture contains something just because the text mentions it.
- Where you cannot make out a detail, write "unclear" for it in SEEN, and say only what is \
plain: "a hand near the face", not "a hand holding a pipe"; "feet on the floor", not "boots"; \
"something small in one hand", not a named object. The same goes for a direction and a count. \
Never guess an object, a prop, a piece of clothing or a number. Only the text may name what the \
picture cannot show, and then only in BOOK SAYS.
- Do not name a person, character or place in SEEN. Say what you see: "a cartoon cricket", "a \
man at a desk". A name may appear in PRINTED, CAPTION or BOOK SAYS, where it is copied from \
the page.
- Count carefully; give a number only if you counted it.
- Do not repeat an item. At most 5 items; if there are more pictures, describe the group as one.
- Write only the items. No introduction, no notes, no second attempt after the last item.
- If the page has no picture, answer with the single word {NO_FIGURE} and nothing else."""

_V4 = f"""This is one page of a book. Do not describe what any picture shows. Give only a short label, \
so that a search index can find this page.
A picture is a photograph, drawing, painting, diagram, chart, screenshot, storyboard or table. A \
painting, an illustration, a chapter-opening picture and a page that is mostly one artwork all \
count, even when the rest of the page is text. Body text, code listings, page numbers and \
decorative rules are not pictures.

Answer with exactly these three lines and nothing else:
PICTURES: the number of separate pictures on the page, as a digit
KIND: the kinds present, chosen only from: diagram, drawing, drawing sequence, painting, \
photograph, chart, screenshot, storyboard, table
NUMBER: the figure number printed with a picture, copied exactly (for example "Figure 4.8"; several \
separated by " / "), or "none"
PRINTED: the words printed on the pictures themselves (labels, titles inside a picture), copied \
exactly and separated by " / ", or "none". Do not copy body text or captions here.

If the page has no picture, answer with the single word {NO_FIGURE} and nothing else."""

PROMPTS = {"v1": _V1, "v2": _V2, "v3": _V3, "v4": _V4}
# Versions that are given the book's text, and the version used for a page that has none.
NEEDS_TEXT = {"v3": "v2"}
# What a figure record keeps: pointing text and a label; version 4 describes nothing.
RECORDS = frozenset({"v4"})
CURRENT = "v4"
