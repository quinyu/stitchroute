# The user's levels

The user's own designs, added at the user's word for later use, further testing and reference (SPEC amendment
21): twelve runners, each kept as an open repeat in its smallest form, twenty-one motifs: the twelve signs of the
zodiac, three others and six florets, and four Hungarian Gyergyói patterns, imported from the user's pictures
(amendment 23). `tests/test_levels.py` routes each one and holds it to the cost it had when it was added.

All are black (#1a1a1a, DMC 310, Anchor 403) and red (#bd1136, DMC 321, Anchor 47) on 14-count fabric, routed with
the default settings, except that runner 5 keeps travel to 2 cells, motif 2's red is #ff1500 with no floss code,
Virgo's colour change costs 3 (it has one colour, so that changes nothing), gyergyoi 02 is pink-red, Anchor 28,
and gyergyoi 03 blue, DMC 30 (see below).

## Runners

Each is drawn as its repeating part alone. A flipped part runs from the middle of the canvas's first column to the
middle of its last (half cells 1 to 2 x width - 1), and the copies alternate with its mirror image; a clean part
takes the whole canvas. Crosses are counted in one period, the part and its image; a strand runs along the whole
band, a closed piece does not (crosses that touch, corners included, make a piece). "Upside down" is how each
colour maps onto itself across the band's middle line, which mirror lanes use.

| Runner | Canvas | Part (half cells), period | Upside down | Black | Red |
|---|---|---|---|---|---|
| 5 | 9 x 7 | flipped 1-17, 16 | mirror | 38: closed 19, 19 | 62: a strand of 57, a closed 5 |
| 6 | 14 x 9 | clean 0-28, 14 | half turn | 54: strands 22, 22; closed 5, 5 | 36: a strand |
| 7 | 6 x 9 | flipped 1-11, 10 | mirror | 48: strands 18, 18; a closed 12 | 30: a closed 27, three singles |
| 8 | 11 x 8 | flipped 1-21, 20 | glide by 10 | 54: closed 22, 22, 5, 5 | 56: strands 28, 28 |
| 9 | 6 x 9 | flipped 1-11, 10 | mirror | 47: a strand | 24: closed 4, 16, 4 |
| 10 | 8 x 14 | flipped 1-15, 14 | black mirror, red none | 5: a closed 5 | 67: a strand |
| 11 | 7 x 16 | flipped 1-13, 12 | black mirror, red none | 24: closed 8, 8, 8 | 63: a closed 63 |
| 12 | 4 x 5 | flipped 1-7, 6 | mirror | 21: a strand | 9: a strand |
| 13 | 13 x 10 | flipped 1-25, 24 | glide by 12 | 94: strands 42, 42; closed 5, 5 | 76: a strand |
| 14 | 7 x 9 | flipped 1-13, 12 | mirror | 43: a strand of 42, a single | 39: closed 9, 9, 3, 9, 9 |
| 15 | 15 x 11 | flipped 1-29, 28 | mirror | 62: strands 31, 31 | 132: closed 9, 23, 77, 23 |
| 16 | 20 x 17 | clean 0-40, 20 | mirror | 22: closed 1, 5, 5, 5, 5, 1 | 168: a strand; 40 lines |

- 5 was saved as 48 columns, three periods with a kept repeat; its period is two halves mirrored, so it is flipped.
- 6 was saved as 42 columns, three periods with a kept repeat. It is the same turned half round, but has no mirror
  line across the band, so it stays clean.
- 7 was saved with three periods on its canvas and an open repeat of one part, so that 3 copies stretched it to 50
  columns.
- 16's crosses are mirrored about the middle of columns 0 and 10, but its red lines, a zigzag along the top and the
  bottom, are mirrored about cell edges; a diagonal in a column on a mirror line cannot be its own image, so it
  stays clean.
- Each of 5, 6 and 7 stretches into exactly what was saved.

## Motifs

Crosses are all black but in motifs 2 and 17 to 22. "Mirrored" is how the crosses (and lines) map onto themselves, and
the router finds the same. A straight mirror or a quarter turn turns the diagonals over, so the router solves each
block it pairs again; the half turn and the diagonal mirrors keep them, so it copies each block they pair.

| Motif | Canvas | Crosses | Mirrored | Notes |
|---|---|---|---|---|
| Aries | 22 x 22 | 234 | no | |
| Taurus | 22 x 22 | 203 | no | |
| Gemini | 22 x 22 | 214 | left to right | |
| Cancer | 22 x 22 | 204 | left to right | |
| Leo | 22 x 22 | 262 | no | |
| Virgo | 23 x 22 | 193 | no | |
| Libra | 22 x 22 | 156 | left to right | |
| Scorpio | 22 x 22 | 163 | no | mirrored left to right but for its tail (31 crosses off the mirror) |
| Sagittarius | 21 x 22 | 149 | no | |
| Capricorn | 22 x 22 | 178 | no | |
| Aquarius | 22 x 22 | 201 | no | a meander along the bottom, 6 columns a turn, closed at both ends |
| Pisces | 22 x 22 | 241 | no | two fish facing opposite ways |
| 2 | 22 x 12 | black 72, red 116 | top to bottom | |
| 3 | 14 x 14 | black 24, red 50 | no | |
| 4 | 10 x 11 | black 11, red 38 | no | |
| 17 | 41 x 41 | black 193, red 624 | all eight ways: left to right, top to bottom, both diagonals | a floret of eight matched eighths; red lines, 48 diagonal and 40 straight, at the corners and in the borders |
| 18 | 35 x 35 | black 92, red 441 | all eight ways | a floret; lines in red, 64 diagonal and 32 straight, at the corners and the middles of the sides, and in black, 16 and 16, about the centre |
| 19 | 35 x 35 | black 332, red 365 | all eight ways | a floret; lines in red, 40 diagonal and 24 straight, at the corners, and in black, 48 and 16, in eight small motifs, two in from the middle of each side |
| 20 | 37 x 37 | black 117, red 636 | all eight ways | a floret of crosses alone, no lines; a red cross through the middle, black at its centre, splits it into four quarters, each of red rosettes about a small black cross |
| 21 | 35 x 35 | black 124, red 613 | all eight ways | a floret of crosses alone, no lines; four red rings, each about a single red cross, with black diamonds between them and half diamonds at the sides, among red squares of 3 by 3 |
| 22 | 38 x 38 | black 372, red 528 | all eight ways | a floret of crosses alone, no lines, and the first of even side, so its centre is a hole; a red cross two wide through the middle, checkered black and red at its centre, stepped hooks of red and black in the corners, and a red border along the middle of each side, broken by black at its centre |

## Gyergyói

Hungarian patterns called Gyergyói, after Gyergyószentmiklós (Gheorgheni), a city in Harghita County, Romania, in the
Székely Land of eastern Transylvania. They come from pictures the user supplied at one pixel a cross, made into
projects with `import-picture --crop` (amendment 23): the white paper left empty, black as DMC 310. Gyergyoi 02's
pink-red (#ff0063 in the picture, brighter than any thread) became Anchor 28 Carnation Med Dk (#ee3c5e), the user's
choice and the nearest Anchor thread, with its DMC equivalent 3832, in place of the nearest DMC thread, 603. Gyergyoi
03's blue (#6363ff in the picture) is DMC 30 Blueberry – Medium Light (#6d54d3), the nearest thread of either brand by
far (7.8; the next, 11.2), as the importer chose it; the conversion table has no Anchor thread for it. Gyergyoi 02, 03
and 04 are worked partly in mirrored pairs (amendment 25): a block whose mirror image is a whole block is worked as
that block's route mirrored and worked backwards, where that costs no more; it costs more on 01. The pictures
themselves are not kept here. Each is numbered as the user numbers it; none keeps an open repeat, so each is routed as
drawn.

| Pattern | Canvas | Crosses | Mirrored | Notes |
|---|---|---|---|---|
| gyergyoi 01 | 160 x 41 | 2506 | no | a band: tulips, a checkered rosette and a bird, over a full row across the bottom and a border of 6 columns a period below it; 43 threads |
| gyergyoi 02 | 142 x 82 | 4856, Anchor 28 | no | two animals facing each other across a tree, like mirror images but not exactly; a border of 7 rows above them, another below, and a border band at the bottom; 93 threads |
| gyergyoi 03 | 101 x 69 | 2244, DMC 30 | no | two peacocks facing each other across a tree, over a border; mirrored left to right about the middle column but for the lattice in the peacocks' tails (185 crosses), which on the right is one column off the left's mirror image; 35 threads |
| gyergyoi 04 | 142 x 91 | 4910 | no | two horses on either side of a plant, under a border band of 24 rows that repeats every 22 columns; the band is mirrored about column 71 (but for one cross), the horses and the plant are not quite (434 crosses off); 55 threads |
