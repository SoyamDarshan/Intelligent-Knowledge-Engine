# Prompt v3 (image plus the book's own text) against v2 and the old prompt, same 29 pages

Same model (`qwen3.5:9b`, temperature 0, 8192-token window), same pages, same scan-box rendering as v2. Answers: `figure_pages_baseline.json` (old, v1), `figure_pages_v2_iter3.json` (v2), `figure_pages_v3_final.json` (v3; iterations 1 to 3 in `figure_pages_v3_iter*.json`). Ratings: `figure_pages_v3_ratings.json`.

## How this was rated, and why to trust it only a little

- **Not blind.** Three Sonnet helpers each rated about ten pages. Each saw the page image AND the book text that v3 was given, and knew which answer was old, v2 or v3.
- **The owner's own look disagrees with Sonnet helpers.** On the 8 pages he checked (old against v2), the earlier Sonnet rating agreed with him on 0 of 8. These helpers agree on 0 of the 5 where he picked a side. Treat every row below as a guide for where to look, not as a result.
- **Where the owner's facts exist they win.** P1: the helpers called 'in heels' correct; the owner says tiptoe, so P1 v3 is WRONG here. The ratings file keeps the correction.
- The helpers rated the old answers kinder than the earlier rating did (15 of 23 known-bad pages MINOR). Compare the three columns within this file only.

## What v3 was given

Text cases over the 29 pages: {'nearby-text': 18, 'figure-numbers': 8, 'none': 1, 'pointer-phrases': 2}. Prompt actually used: {'v3': 26, 'v2': 3} (P6 had no usable text; P14 and P21 were answered NONE by v3, asked again with v2, which found the picture). Largest prompt: 3410 tokens of 8192. Cap: 3200 characters of book text (page own text 1400, pointing sentences 1200, 300 either side in the nearby-text case). Model time: 160 s for 29 pages, 144 to 145 s for v3 without the confirm step (v2: 98 s).

## Totals: v3 better / same / worse

| Group | v3 against v2 | v3 against old |
|---|---|---|
| 23 known-bad pages | 4 / 10 / 9 | 8 / 14 / 1 |
| 6 controls | 5 / 1 / 0 | 3 / 3 / 0 |

Effect of the text (helper's word): {'no_effect': 23, 'hurt': 5, 'helped': 1}. Flags counted over 29 pages (old / v2 / v3): invented 13 / 10 / 7; copied from the text as if seen 15 / 2 / 6; BOOK SAYS off topic (v3 only) 6; pictures mixed 1 / 6 / 4; art missed 4 / 0 / 2.

v3 against v2 by the case that applied to the page (better / same / worse): `figure-numbers` (8 pages) 4 / 3 / 1; `nearby-text` (18 pages) 5 / 6 / 7; `pointer-phrases` (2 pages) 0 / 1 / 1; no text (1 page) 0 / 1 / 0. The figure-number case is where v3 looks best, on a sample of eight.

## The owner's three pages

| Page | Owner's fact | v3 says | Fixed? |
|---|---|---|---|
| P1 (Acting for Animators, 41) | tiptoe, not heels | 'a person in high heels' (all three iterations) | **No.** The text on the page (acting needs an objective) says nothing about the feet; the model still guesses. |
| P2 (Acting for Animators, 74) | hand on the hat or moustache, not a monocle | 'one hand raised to the face near the eye'; no monocle; 'in profile facing left' is loose | **Partly.** The invented monocle is gone, the hand is still not right. The page text does not mention the pose (BOOK SAYS: none). |
| P23 (Survival Kit, 224) | one picture of three parts: faces in the middle, notes left and right say how they differ | one grid, eight rows of three faces, black / red / black, notes beside each row, BOOK SAYS: notes on mouth position, cheeks, eyes; the OCR of the notes is copied into PRINTED | **Mostly.** One picture, not eight; the relation is stated only in general ('changing features between two extremes'). v2 split it into eight items. |

On P1 and P2 the book text could not help: the paragraph on the page does not point at the drawing, and the hand-drawn books have no figure numbers. For these the input did not change anything the model could use. The model's guess about shoes stays.

## The owner's 8 blind pages, with v3

| Page | Owner (old against v2) | Helper: old / v2 / v3 | Helper: v3 against v2 |
|---|---|---|---|
| P17 | old better than v2 | MINOR / ACCURATE / MINOR | worse |
| P7 | old better than v2 | MINOR / MINOR / VAGUE | worse |
| P11 | old better than v2 | MINOR / MINOR / MINOR | same |
| P2 | both wrong (v2 invented a monocle; he is holding his moustache) | MINOR / MINOR / MINOR | better |
| C3 | v2 better than old | MINOR / MINOR / MINOR | better |
| P23 | both wrong (three parts; notes left and right explain how the pictures relate) | MINOR / MINOR / ACCURATE | better |
| P1 | both wrong (tiptoe, not heels) | WRONG / WRONG / WRONG | same |
| P4 | v2 better than old | MINOR / MINOR / MINOR | same |

## Every page

| Page | Kind | Text case | Old / v2 / v3 | v3 against v2 | v3 against old | Text effect | v3 flags | Note on v3 |
|---|---|---|---|---|---|---|---|---|
| P1 | known_bad | nearby-text [40, 41, 42] | WRONG / WRONG / WRONG | same | same | no_effect | invented | Owner: nobody is in heels, they stand on tiptoe (no shoe detail). v3 still says 'high heels'. The raters missed this. |
| P2 | known_bad | nearby-text [73, 74, 75] | MINOR / MINOR / MINOR | better | better | no_effect | - | Tall top hat, cape, wide grin, shoes, one hand raised near face, other arm hanging: right. 'In profile facing left' is loose (leaning, face turned to viewer); does not say hand tips the hat. No invented monocle. |
| P3 | known_bad | figure-numbers [163, 164, 165] | MINOR / ACCURATE / MINOR | same | same | no_effect | - | Same four panels correct, gray/orange barrels right; calls items 1-2 'sets of circles' (2 is black ovals) and 'top-down views' is guessed; axis lines faintly visible. BOOK SAYS just restates caption. |
| P4 | known_bad | figure-numbers [76, 77] | MINOR / MINOR / MINOR | same | same | hurt | text_off_topic | Dark UI, grid, orange cube edge at right, tooltip, menu list right; 'red line' is really green line; says arrow points at the menu title when it points at Simple Operator. BOOK SAYS drifts to unregister/AttributeError, not what the picture shows. |
| P5 | known_bad | figure-numbers [66] | MINOR / MINOR / MINOR | worse | same | hurt | mixes_pictures, text_off_topic | Croquet items 1-3 right. Item 4 calls the plaster bust a painting 'with red garment' (it is a red slab) and attaches the Toledo Alley credit to it; item 5 (the alley painting) then repeats that credit and its BOOK SAYS is about the Millbrook sketch, not this painting. |
| P6 | known_bad | none [] | WRONG / MINOR / MINOR | same | better | no_effect | - | Identical to v2 (v2 prompt used, no text given); same small errors and missed printed title. |
| P7 | known_bad | pointer-phrases [33, 34] | MINOR / MINOR / VAGUE | worse | same | hurt | mixes_pictures, copied_from_text | Treats the page as one hand drawing; there are three (upper hand, faint small schematic left, lower hand with arrows). 'Thumb and little finger at opposite ends of arc' is partly right but the faint schematic and the lower hand are lost; BOOK SAYS copies the whole paragraph; caption is just the heading. |
| P8 | known_bad | nearby-text [209, 210, 211] | MINOR / MINOR / VAGUE | worse | same | no_effect | invented | One entry for all; says six drawings (really five); rows and skeleton-like figure right; 'trio' is really four. Printed header 'Walt Stanchfield 191' correct. |
| P9 | known_bad | nearby-text [294, 295, 296] | VAGUE / MINOR / MINOR | worse | same | no_effect | copied_from_text | Six rough sketches, bent over/leaning, ok (they are mostly seated); misses the blue curve and the second group of four standing figures, yet BOOK SAYS discusses that second group, so picture and text do not match. |
| P10 | known_bad | nearby-text [80, 81, 82] | MINOR / MINOR / MINOR | worse | same | no_effect | art_missed | Main cowboy panel correct (right-facing, rifle, distant riders, mesa), but ignores the second smaller diagram at right; BOOK SAYS on topic. |
| P11 | known_bad | nearby-text [96, 97, 98] | MINOR / MINOR / MINOR | same | same | hurt | text_off_topic, name_from_text, copied_from_text | SEEN for photo mostly fine (mirror on left, hand with pen at drawing; 'window with greenery' only vaguely matches dark foliage at top right, uncertain). BOOK SAYS for photo is about the Mickey recording session sidebar, not this photo; PRINTED lists the Frank Thomas sidebar, which is not in the picture. Pluto drawing: floppy ears/long tail ok, but misses crouching on ice skates. Mickey logo omitted. |
| P12 | known_bad | nearby-text [85, 86, 87] | MINOR / ACCURATE / VAGUE | worse | same | no_effect | - | Correct but generic: men around equipment looking down, WDP 18 right. Omits suspenders, dark jacket with logo, count. BOOK SAYS repeats the caption, which fits the picture. Says caption none though a caption is printed (it is placed under BOOK SAYS). |
| P13 | known_bad | nearby-text [198, 199] | MINOR / MINOR / WRONG | worse | worse | no_effect | art_missed, invented | Only the top circle drawing is reported (Jiminy-like character); BIG BOMB ribbon and 1st Prize rosette are both missed. 'Glasses, sitting on a chair with legs crossed' is not seen; the character wears a top hat and is in a walking/leaning pose beside a small smudge. |
| P14 | known_bad | nearby-text [272, 273, 274] | WRONG / MINOR / MINOR | same | better | no_effect | invented, name_from_text | Identical to v2 (v2 prompt used, no book text): same unverified striped shirt/bow tie/object details. |
| P15 | known_bad | nearby-text [495, 496, 497] | WRONG / WRONG / WRONG | same | same | hurt | copied_from_text, text_off_topic, invented | Treats the grid as one storyboard (right) but says 'twelve panels' (about 16 visible, right edge cut) and 'two small dogs'; they are mice. BOOK SAYS is about Pongo/Perdita dogs and does not describe this picture; the dog error comes from the text. |
| P16 | known_bad | pointer-phrases [66] | MINOR / MINOR / MINOR | same | better | no_effect | copied_from_text | Stairs with wall and green foliage top right right, but called a photograph; actually a painted sketch (text says 'reference photograph above', which misled). Walls exist on both sides. Diagram right: sphere, grey plane, green patches, arrows from above and reflected, blue-grey gradient. Caption given as BOOK SAYS, fits. |
| P17 | known_bad | nearby-text [29, 30, 31] | MINOR / ACCURATE / MINOR | worse | same | no_effect | invented | Adds 'profile facing right'; snout and teeth point left. Grey border, red triangles and teeth right. BOOK SAYS is the printed caption, which fits. |
| P18 | known_bad | figure-numbers [178, 179] | VAGUE / MINOR / ACCURATE | better | better | no_effect | - | Two columns, three tigers and three deer facing right, circled 9/13/17, and notes the partial feet/legs at the top of each column (they carry no number, minor wording). Caption correct. |
| P19 | known_bad | nearby-text [49, 50] | WRONG / ACCURATE / VAGUE | worse | better | no_effect | invented | Dark blue night scene with branches and a bicycle is right, but misses the heap of wrecked cars (the main subject) and says 'boxes', which I cannot see. Light streak at left called 'distant lights or moonlight'. |
| P20 | known_bad | nearby-text [106, 107, 108] | MINOR / MINOR / MINOR | better | same | no_effect | mixes_pictures, text_off_topic | Swatch rows well described (5 and 6, colours right). Item 2 lumps the four left panels with the right bands, and item 3 repeats the bands; bottom band is black-to-orange, not 'brown-to-black'. BOOK SAYS for item 3 states no reference to this diagram. |
| P21 | known_bad | nearby-text [174, 175, 176] | WRONG / ACCURATE / ACCURATE | same | better | no_effect | - | Identical to v2 (v2 prompt used, no BOOK SAYS field). Matches the image. |
| P22 | known_bad | nearby-text [32, 33, 34] | WRONG / ACCURATE / ACCURATE | same | better | helped | - | SEEN correct (large red rectangle, black frame, light blue). BOOK SAYS (frontal plane, parallel lines, no depth) is on topic. |
| P23 | known_bad | nearby-text [223, 224, 225] | MINOR / MINOR / ACCURATE | better | same | no_effect | - | One grid of eight rows, left black / centre red / right black faces, notes beside rows and headings: all correct. Face detail is generic ('vary happy to sad or surprised'). BOOK SAYS on topic. |
| C1 | control | figure-numbers [131] | MINOR / MINOR / MINOR | same | same | no_effect | - | Left slider with Merge 0.001 m, right tooltip with merge_threshold: correct. PRINTED list plausible. Omits the large white 1 and 2 markers. BOOK SAYS matches the caption and is on topic. |
| C2 | control | figure-numbers [279, 280] | MINOR / ACCURATE / ACCURATE | better | better | no_effect | - | Adds the top tool icons and Options dropdown. 1 sits on the Object field and 2 near the Generate button: correct. Slightly more complete than v2. |
| C3 | control | figure-numbers [73, 74, 75] | MINOR / MINOR / MINOR | better | better | no_effect | - | Gets left black / right light grey background and the bulb-headed figure holding a device. The same SEEN is repeated for both figures, so nothing separates 4.8 from 4.9 (the bulb is opaque on the left, translucent with filament on the right). |
| C4 | control | nearby-text [97, 98, 99] | MINOR / WRONG / MINOR | better | same | no_effect | mixes_pictures, copied_from_text | Items 1 and 2 are broadly right (left ball sequence speeds up, right slows toward the ground), but the right arc is not 'consistent spacing'. 'Rising' is invented. Item 3, a lone circle on a line, is the bottom ball of the arcs split off wrongly, and the title box is missed. |
| C5 | control | nearby-text [35, 36, 37] | MINOR / MINOR / MINOR | better | same | no_effect | text_off_topic | One figure with two columns: hand, blocks, hands, handwritten labels. Bottom hands are called 'simplified' though they are detailed. BOOK SAYS 'contrasts impossible inbetweens with easy extremes' is body text, not the picture. |
| C6 | control | figure-numbers [157] | MINOR / MINOR / ACCURATE | better | better | no_effect | - | One figure with six panels A-F: A diagonal streaks with ovals, B fine lines with ticks, C splatters, D four brush positions, E/F wavy dotted tracks with circles. Matches. BOOK SAYS is on topic. |

## What changed between the three v3 iterations (not rated page by page; I looked at the owner's pages and counted)

1. First v3: BOOK SAYS filled with general page text even when it was not about the picture (P1: the paragraph on acting); heading taken as a caption (P2); P1 still heels.
2. Stricter BOOK SAYS: the 'none' answers rose to 7 and P23 lost its useful relation line; two art pages (P14, P21) were answered NONE.
3. BOOK SAYS may also report notes written beside the parts; decide from the image whether there is a picture. P23 got its relation back; P21 was still NONE. Fix in code: a NONE from v3 is asked again with v2, so a page is no-figure only if both agree (P14 and P21 recovered).

Three prompt iterations is the limit I set; I stopped there.

## Verdict

v3 is not clearly better than v2, and it is not worth running over all books as it stands. Against v2 it is better on 5 known-bad pages, the same on 9 and worse on 9; the helpers marked the text as helping on one page, hurting on five (a caption or credit attached to the wrong picture, pictures merged, a sidebar about other characters pulled in) and making no difference on the rest. The cases the owner named do not turn on text: P1 and P2 have no sentence about the drawing in the book at all, so the model's guess about shoes and hand stays; only P23, where the notes beside the faces are the explanation, benefits. Wherever the page's text does name the picture (a figure number and caption) the answer already had it, because v2 copies the caption.

What I would do instead: keep v2 as the default; use the book text only for pages in the `figure-numbers` case (4 better, 3 same, 1 worse on eight pages: a small sample) and keep v2 for `nearby-text` pages (5 / 6 / 7); this stays a guess until the owner looks at v3 blind on his 8 pages. That change is one line in `FigureLoader` and has not been built. The v3 answers for those 8 pages are in `figure_pages_v3_final.json`.
