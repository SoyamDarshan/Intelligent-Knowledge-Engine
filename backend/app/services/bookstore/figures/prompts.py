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

PROMPTS = {"v1": _V1, "v2": _V2}
CURRENT = "v2"
