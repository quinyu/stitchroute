# The user's levels

The user's own designs, added at the user's word for later use, further testing and reference (SPEC amendment 21):
twelve runners, each kept as an open repeat in its smallest form, twenty-one motifs: the twelve signs of the zodiac,
three others and six florets, four Hungarian Gyergyói patterns, imported from the user's pictures (amendment 23), and
one hundred and sixteen Ukrainian patterns from a book of 1930, thirty-five of them letters, read off redrawn charts
of eleven of its pages, five patterns from a book titled Russian Rushnik, the Jabberwock, patterns from a book of
1938, Risunki, and fifteen pages of alphabets from a book of 1899, Shaposhnikov, with the frames that its eleventh and
twelfth pages set their letters in, the borders and corners of its sixteenth page, the band, anchor, strip, corner and
motto of its seventeenth, the square, band, corners and motto of its eighteenth, the corners, band, strip and motto of
its nineteenth, the corners, plant, border and motto of its twentieth, the corner, star, border and motto of its
twenty-first and the corners, two strips and motto of its twenty-second, each read off a chart.
`tests/test_levels.py` routes each one and holds it to the cost it had when it was added.

All are black (#1a1a1a, DMC 310, Anchor 403) and red (#bd1136, DMC 321, Anchor 47) on 14-count fabric, routed with the
default settings, except that runner 5 keeps travel to 2 cells, motif 2's red is #ff1500 with no floss code, Virgo's
colour change costs 3 (it has one colour, so that changes nothing), gyergyoi 02 is pink-red, Anchor 28, gyergyoi 03
blue, DMC 30, and Russian Rushnik 5, the Risunki patterns and some of Shaposhnikov's have colours of their own
(see below).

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
block it pairs again, or, where that costs no more, works it as its partner's route mirrored and worked backwards
(amendment 25); the half turn and the diagonal mirrors keep them, so it copies each block they pair.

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

## Narodni vyshyvky

Ukrainian patterns from the book Народні вишивки (Narodni vyshyvky, "Folk embroideries"), published by Rusalka in Lviv
in 1930: 1 to 7, 8 to 15, 16 to 23, 24 to 33, 34 to 41, 42 to 51, 52 to 59, 60 to 68, the letters 69 to 92, the
letters 93 to 103 with 104 to 108, and 109 to 116 from eleven of its pages, each signed "Рисував Ф. Гриневич" (drawn
by F. Hrynevych). For each page the user supplied a redrawn chart, drawn about 9.4 to 9.5 pixels a cell over a printed
grid, which `import-picture` does not read, and the book's original scan, to tell the colours apart where the redrawn
chart leaves them in doubt. Each cell of the redrawn chart was read as black, red or empty; the thin lines across some
empty cells are the chart's layout lines, not stitches, as the user said. The red of the second to eighth charts is
dark, so a stitched cell there was taken as red or black by the hue of its pixels, not their brightness. Twelve cells
read nearly even, and all twelve were taken as black: one in the zigzag of black crosses down the red stripe of 15's
right border, as the zigzag runs; two in 20's star panel, one in a stem of 23, one in the red of 31, two in 48, two in
59 and one in 66, as their mirror images are; and two more in 48, the eyes of two of its red leaves, drawn black over
red, as the eyes of all its other leaves are. One of the two hollow red squares down the middle of 25 has a black
centre on the book's page and the other none; the user took the black for a mistake, and both are left blank, as the
redrawn chart has them. One cell of 66, read red by its hue, holds mostly black ink, as black crosses beside red ones
do, and was taken as black, as its mirror image and its repeat are. On the eighth page the original's red is printed
well above its place, as the user warned; no cell there was settled by it. On the tenth the original lies in register,
so a grid was fitted to it and every cell compared with the redrawn chart's, and where the two differ the user
decided: in 107 the redrawn chart puts an extra black cross at its second X, in each of two rows, pushing two red
crosses a cell along, and leaves out the two red crosses of its last column, and in 106 it leaves out two red crosses
near the top, all set as the book has them; 103 (Й) has one cross fewer in its leaf, as the book has it; and three
single cells the original shows red, in 104, 105 and 107, stay empty, as drawn, the last as its repeat has it. The
eleventh lies in register too and was compared the same way, and at the user's word every odd place, in either, was
called out before anything was made: 116's redrawn rows below its third black bar leave the 14-row repeat that the
book keeps to its foot, and are set as the book has them ("The transcribed 116 is faulty"); the redrawn chart's extra
black crosses in 111 and 113 are taken out and the red crosses it leaves out of 110 and 115 added, as the book has
them; where the book itself breaks a repeat or a mirror, and the redrawn chart with it, the cells are set as the
repeat or the mirror has them, among them 111's bottom left corner, redrawn like its other three, the black at the
foot of 111's middle and the corners of the half star at 113's foot; a stray mark of two black crosses above 114's top
edge is left out; and two cells of 110 the book shows red against its mirror, with a third the redrawn chart draws
red, are kept red, and an empty cell at 115's top left corner, red at its other three, is made black, all at the
user's word. Five cells of that redrawn chart read nearly even: three were taken as black, as their mirror images or
repeats are, and two of 110 as the book has them. Each pattern was then written as a picture at one pixel a cross and
made into a project with `import-picture --crop`, black first (the letters are red only). Black is DMC 310 and red DMC
321, at the user's word. The patterns are numbered in each chart's order, the top row left to right, then the bottom
row; on the sixth and eighth pages, whose patterns are not set in two rows, by where each starts, its top edge first,
then its left edge, as the user agreed from a drawing of the page with each pattern framed and numbered. The numbers
are not the book's. 43, 51, 60 and 68 are bands drawn across the page, and are kept so. The ninth page holds
twenty-four letters of a fancy alphabet, drawn sideways: at the user's word they are turned a quarter clockwise,
upright, and numbered 69 to 92 in the page's order, which is the alphabet's from А to Ч, but for І before И (Ґ, Є, Ї,
Й and the letters after Ч are not on it). The tenth page is drawn sideways too and turned the same way, whole, as the
artist's signature reads upright only so: its eleven letters, the rest of the alphabet, are numbered 93 to 103 in the
page's order, Ш, Щ, Ъ, Ы, a letter not identified (a stem down the right with a bowl joined to its lower left, like Ь
turned over), Ѣ, Ю, Э, Я, Ѳ and Й, and its five other patterns 104 to 108, by where each starts, as the user agreed
from a drawing of the turned page; 104 and 106, drawn across the printed page, so run down, and 107 and 108 across.
Each letter stands between the same ornaments above and below, which differ only where its strokes run into them, in
Д's feet and Ц's tail, in Т's foot, whose lower spike is one cross long, and in one cross fewer in М's two ornaments
and О's lower one, and on the tenth page in Щ's tail, in Й's leaf, which stands for its breve, and in one cross fewer
in Ѳ's upper ornament, all as drawn. The patterns stand five or more cells apart, and many have strips beside their
fields that are part of them: the red fringe beside 3, beyond a second black line, as the book's page shows, and, at
the user's word, 10's clover leaves and butterfly, 16's tulips and diamonds, the narrow strip beside 20's stars, 25's
flowers beside its diamonds, 30's flowers beside its lattice, 34's two borders of red sprigs, 38's strip of red
squares, 41's meander, 42's two borders, the strips down the right of 44, 47, 48, 49, 55 and 56, the braids down the
left of 62 and 66, 63's strip of crosses, 64's two borders, 65's diamonds beside its tulips, the toothed edges of 104,
106, 107 and 108 and the ladder down 112's left; those of 38, 41, 44, 47, 49, 65 and 112 touch what they stand beside.
Some repeat at other lengths than what they stand beside: 10's 33 rows and 52 (as the user counted), 16's 12 and 10,
25's 10 and about 24, 34's 6 beside about 38, 38's 4 beside about 42, 42's left border 6 beside 28, 44's and 49's 6
beside 16, 47's 5 beside 14, 55's 8 beside 14, 56's 6 beside about 16, 62's 5 beside 48, 63's 8 beside 14, 64's 10 and
6 beside 28, 65's 12 beside 10, 66's 18 beside 40, 104's and 107's 4 beside 21 and 106's 4 beside 18. Others fit: both
of 30's repeat about every 24 rows, and 41's border (8 beside 16), 42's right border (4 beside 28), 48's strip (6
beside 18), 108's edges (4 beside 16) and 112's ladder (2 beside 22) divide their fields' lengths. Each is kept as the
chart draws it, none as an open repeat: one open repeat takes every column, so 10's strips would line up only every
1716 rows, 16's every 60, 25's every 120, 34's every 114, 38's and 42's every 84, 44's, 49's and 56's every 48, 47's
every 70, 55's and 63's every 56, 62's every 240, 64's every 420, 65's every 60, 66's every 360, 104's every 84, 106's
every 36 and 107's every 84 columns (open repeats of single bands, amendment 26, can now give each strip its own; the
files keep the charts as drawn). Most are mirrored left to right, a few exactly, and the router works some of their
blocks as their mirror images (amendment 25); where a pattern or a strip of one repeats exactly at least twice within
what is drawn, it also copies the route along the period.

| Pattern | Canvas | Crosses | Mirrored | Notes |
|---|---|---|---|---|
| Narodni vyshyvky 1 | 45 x 56 | black 1019, red 698 | no | eight-pointed black stars amid red and black petals and small black squares, between borders of black dotted with single empty cells; mirrored left to right but for 17 crosses; mirror copies of 90 crosses; 39 threads |
| Narodni vyshyvky 2 | 39 x 56 | black 566, red 929 | no | red medallions about black crosses, small black squares and black stars; mirrored left to right but for 10 crosses (its two black squares in the middle are the same square, not mirror images); a half-drop, repeating 17 rows down and 17 columns to the left but for 2 cells (to the right but for 20, as those squares are not mirror images), so every 34 rows straight down but for 18; mirror copies of 261 crosses; 31 threads |
| Narodni vyshyvky 3 | 64 x 56 | black 421, red 1216 | no | a diagonal lattice of red hooks and black bars about a black and red eight-pointed star, red diamonds about black centres, and a red fringe of teeth on the right; mirrored left to right, but for 4 crosses and the fringe; its last 8 rows are its first 8 again, 48 rows on, but for 2 cells; mirror copies of 340 crosses; 47 threads |
| Narodni vyshyvky 4 | 49 x 56 | black 386, red 1049 | no | large red hooked figures, a black eight-pointed star at the top, small black crosses and squares; mirrored left to right but for 6 crosses; mirror copies of 477 crosses; 38 threads |
| Narodni vyshyvky 5 | 31 x 56 | black 401, red 594 | no | a red lattice with diamonds outlined in black about red centres, and small black crosses; mirrored left to right but for 2 crosses; repeats every 26 rows (30 rows drawn twice) but for 4 cells; mirror copies of 171 crosses; 22 threads |
| Narodni vyshyvky 6 | 53 x 56 | black 309, red 1204 | no | a large diamond of red spiral hooks about a black star, black squares at its corners; mirrored left to right but for 6 crosses; its last 8 rows are its first 8 again, 48 rows on, but for 3 cells; mirror copies of 184 crosses, the black top to bottom; 38 threads |
| Narodni vyshyvky 7 | 10 x 57 | black 237, red 84 | no | a narrow strip: red and black rosettes between black crosses, about a red cross in the middle; mirrored both ways but for one cross, the left line being one row longer than the right; the strip between the lines is copied by its half turn (20 blocks); 10 threads |
| Narodni vyshyvky 8 | 37 x 55 | black 938, red 445 | left to right | a diagonal lattice of black about a red and white rosette, red petals in its openings, and down each side a black border three cells wide, its middle column dotted with empty cells; repeats every 28 rows exactly (27 rows drawn twice); mirror copies of 507 crosses, the red top to bottom; 47 threads |
| Narodni vyshyvky 9 | 13 x 55 | black 273, red 172 | left to right | a narrow band: black rosettes with red centres, one every 10 rows, framed by red hooks, between two black lines; repeats every 10 rows exactly, and the router copies its route along them; mirror copies of 63 crosses; 22 threads |
| Narodni vyshyvky 10 | 43 x 55 | black 592, red 614 | no | two strips in one pattern: red clover leaves on black stems, every 33 rows (22 rows drawn twice), and a red and black butterfly, every 52 rows (as the user counted), mirrored top to bottom but for 2 crosses; between and beside them black bands three cells wide with a red cross in every other row of the middle; mirror copies of 76 crosses, the butterfly's black; 33 threads |
| Narodni vyshyvky 11 | 44 x 55 | black 520, red 686 | left to right | red crosses with barred ends one above another, black and red figures between them, and a striped border of black and red down each side; repeats every 30 rows but for 4 cells; mirror copies of 151 crosses; 39 threads |
| Narodni vyshyvky 12 | 37 x 55 | black 919, red 368 | no | white four-petalled flowers left empty on a ground of black lattice and red, with a toothed black edge down each side, a tooth every 4 rows; mirrored left to right but for 6 crosses; a half-drop, repeating 14 rows down and 14 columns to the right but for 5 cells (to the left but for 12), so every 28 rows straight down but for 17; mirror copies of 439 crosses; 31 threads |
| Narodni vyshyvky 13 | 33 x 55 | black 571, red 545 | no | a diagonal lattice of red bars and black about large red diamonds with black inside; mirrored left to right but for 1 cross; repeats every 28 rows but for 1 cell; mirror copies of 236 crosses, the red top to bottom; 30 threads |
| Narodni vyshyvky 14 | 29 x 55 | black 336, red 535 | left to right | black squares framing a red centre, red leaves and a red diamond on black stems; repeats every 26 rows exactly (29 rows drawn twice), and the router copies its route along them; 27 threads |
| Narodni vyshyvky 15 | 41 x 55 | black 537, red 796 | left to right | a red flower of eight petals about a black cross, red branches, black four-lobed figures to either side and a black figure in the middle, and down each side a border of black and red stripes, a zigzag of black crosses down its red; mirror copies of 615 crosses; 29 threads |
| Narodni vyshyvky 16 | 28 x 56 | black 506, red 375 | no | two strips in one pattern: red tulips with black bases on black stems that branch left from a black line, long and short in turn, every 12 rows, and beside them red and black diamonds in turn between black lines, every 10 rows; the tulips repeat but for 1 cell of the last row, the diamonds exactly, and the router copies each strip's route along its own period; 24 threads |
| Narodni vyshyvky 17 | 45 x 56 | black 708, red 815 | no | a large star of red and black about a black centre, snowflakes of black crosses and red figures about it, and a black line down each side; mirrored left to right but for 14 crosses; a half-drop, repeating 20 rows down and 20 columns to the right but for 5 cells (to the left but for 11), so every 40 rows straight down but for 11; mirror copies of 379 crosses; 54 threads |
| Narodni vyshyvky 18 | 37 x 56 | black 721, red 807 | no | red diagonals crossing about black crosses, red and black hearts on stems in the corners, white roundels left empty in the red, and a black line down each side; mirrored left to right but for 34 crosses; mirror copies of 216 crosses, the black top to bottom; 24 threads |
| Narodni vyshyvky 19 | 33 x 56 | black 727, red 540 | no | rows of red rosettes and black ones in a lattice, small black crosses in the white between, and a black line down each side; mirrored left to right but for 3 crosses; repeats every 14 rows but for 2 cells; mirror copies of 483 crosses, the red top to bottom; 42 threads |
| Narodni vyshyvky 20 | 38 x 57 | black 602, red 628 | no | red eight-pointed stars crossed by black rays amid a lattice of small black squares, and beside them, past a black line, a narrow strip of small red figures with black crosses between, ending in a black line toothed every other row; it starts a row above the patterns beside it and ends with a single cross below them, as drawn; the stars mirrored left to right but for 7 crosses; mirror copies of 138 crosses, the black; the router copies the narrow strip's route every 6 rows; 48 threads |
| Narodni vyshyvky 21 | 25 x 55 | black 505, red 397 | left to right | black rosettes marked with a red line and red rosettes with black centres in turn, red branches either side, and a black line down each side; repeats every 20 rows exactly (35 rows drawn twice), and the router copies its route along them; 35 threads |
| Narodni vyshyvky 22 | 49 x 55 | black 1004, red 956 | no | black and red diagonal bands crossing, white flowers left empty in the openings with small black stars among them, and a black line down each side; mirrored left to right but for 16 crosses; mirror copies of 294 crosses; the router copies part of its route 22 columns across; 53 threads |
| Narodni vyshyvky 23 | 31 x 55 | black 363, red 542 | no | red scrolls and hooks about red diamonds with black centres and small black figures, and a black line down each side; mirrored left to right but for 4 crosses; repeats every 26 rows exactly (29 rows drawn twice), and the router copies its route along them; mirror copies of 31 crosses; 33 threads |
| Narodni vyshyvky 24 | 32 x 56 | black 246, red 480 | no | a black stem winding down in steps, with red flowers of four heart-shaped petals on either side in turn, one every 10 rows, and a black line down each side; repeats every 20 rows but for 1 cell, and the router copies its route along them; 29 threads |
| Narodni vyshyvky 25 | 41 x 57 | black 849, red 379 | no | two strips in one pattern: small red and black flowers every 10 rows between black lines, and black diamonds holding red stars, white between, with a hollow red square on the middle line between each two; the flowers repeat exactly, the diamonds about every 24 rows (12 cells off), and the router copies the flowers' route every 10 rows and some of the diamonds' every 24; both hollow squares blank, as the redrawn chart has them; the flowers' strip runs a row lower than the diamonds, as drawn; 43 threads |
| Narodni vyshyvky 26 | 17 x 56 | black 240, red 337 | no | red rosettes with black hearts one above another, black hooks either side, and a black line down each side; mirrored left to right but for 1 cross; repeats every 28 rows but for 1 cell; mirror copies of 140 crosses, the red top to bottom; 22 threads |
| Narodni vyshyvky 27 | 29 x 56 | black 453, red 500 | no | a red diamond about a black and white star between black lines crossing in an X, red and black triangles in its corners, and a black line down each side; mirrored left to right but for 5 crosses; mirror copies of 230 crosses; 32 threads |
| Narodni vyshyvky 28 | 17 x 56 | black 333, red 196 | left to right | black diamonds crossed by red diagonals, one every 12 rows, in a trellis of red, and a black line down each side; repeats every 12 rows exactly, and the router copies its route along them; 11 threads |
| Narodni vyshyvky 29 | 33 x 56 | black 481, red 593 | no | a large star of red leaves about a black ring with black arms, red and black triangles at the sides, and a black line down each side; mirrored left to right but for 20 crosses; repeats every 32 rows but for 4 cells; mirror copies of 264 crosses, the red top to bottom; 30 threads |
| Narodni vyshyvky 30 | 51 x 56 | black 1003, red 669 | no | two strips in one pattern, both repeating about every 24 rows: red and black flowers in black frames between black lines (2 cells off), and red roundels with black centres in a lattice of white bands and black four-pointed figures (3 cells off); the wide strip mirrored left to right but for 59 crosses; mirror copies of 197 crosses, the black; 80 threads |
| Narodni vyshyvky 31 | 25 x 56 | black 319, red 588 | no | red snowflakes about black rings in a lattice of red, and a black line down each side; mirrored left to right but for 3 crosses; repeats every 22 rows but for 4 cells, and the router copies parts of its route along them; mirror copies of 32 crosses; 15 threads |
| Narodni vyshyvky 32 | 14 x 56 | black 260, red 376 | left to right | a red band set with small black squares in white frames, a red cross between each four, and black edges; repeats every 12 rows exactly, and the router copies its route along them; mirror copies of 17 crosses; 21 threads |
| Narodni vyshyvky 33 | 15 x 56 | black 303, red 203 | left to right | red flowers crossed by black, black corner pieces about them, one every 12 rows, between black lines with toothed brackets; repeats every 12 rows but for 1 cell, and the router copies its route along them; 15 threads |
| Narodni vyshyvky 34 | 49 x 56 | black 593, red 656 | left to right | a red star about a red and black ring, black snowflakes about it, and red and black corner pieces above and below, between black lines, with a border of red sprigs outside each line, every 6 rows; the field repeats about every 38 rows (4 cells off), and the router copies the borders' route every 6 rows; mirror copies of 247 crosses, the black; 46 threads |
| Narodni vyshyvky 35 | 37 x 56 | black 610, red 439 | left to right | red flowers of eight petals about black snowflakes in a lattice of small black crosses, red and black figures at the sides, and a black line down each side; repeats every 32 rows exactly (24 rows drawn twice); mirror copies of 441 crosses; 35 threads |
| Narodni vyshyvky 36 | 27 x 56 | black 488, red 389 | left to right | red and black rosettes in a lattice of black diagonals, red figures at the sides, and a black line down each side; repeats every 20 rows exactly (36 rows drawn twice), and the router copies its route along them; 37 threads |
| Narodni vyshyvky 37 | 30 x 56 | black 503, red 419 | no | a black stem zigzagging down with black and red sprigs branching from it, red flowers on the right, and a red and a black line down the left side only; repeats every 12 rows but for 2 cells in its last rows, and the router copies its route along them; its black is one thread; 13 threads |
| Narodni vyshyvky 38 | 49 x 56 | black 688, red 975 | no | a large star of black and red leaves at the centre, red hooks and small black crosses about it, a strip of hollow red squares down the left, every 4 rows, touching the field, and a red line down the right; the field mirrored left to right but for 58 crosses and repeating about every 42 rows (8 cells off); mirror copies of 573 crosses; 58 threads |
| Narodni vyshyvky 39 | 37 x 56 | black 762, red 686 | left to right | an eight-sided frame of red and black about a red square, diamonds of black and red lattice above and below, red crosses, and a black line down each side; repeats every 32 rows exactly (24 rows drawn twice); mirror copies of 435 crosses, the red top to bottom; 46 threads |
| Narodni vyshyvky 40 | 27 x 56 | black 539, red 522 | left to right | red stars of eight petals about black and white centres, red leaves, black brackets at the sides, and a black line down each side; repeats every 24 rows but for 3 cells in its last rows, and the router copies parts of its route along them; mirror copies of 245 crosses, the red; 27 threads |
| Narodni vyshyvky 41 | 30 x 56 | black 596, red 357 | no | black-framed red diamonds with red centres, red sprigs and black figures between them, and down the left a meander of black squares between a red and a black line, every 8 rows; repeats every 16 rows exactly, and the router copies its route along them; 24 threads |
| Narodni vyshyvky 42 | 45 x 56 | black 656, red 892 | no | red four-petalled flowers with black centres in a diagonal black lattice, every 28 rows exactly and mirrored left to right exactly; down the left a border of red diamonds in a black chain, every 6 rows, and down the right black figures dotted with red between black lines, every 4; the router copies the field's route and each border's along their periods; 47 threads |
| Narodni vyshyvky 43 | 51 x 23 | black 410, red 402 | no | a band drawn across the page: red hearts in fours about black stars with red centres, small black crosses between, and a black line along each edge; repeats every 20 columns but for 1 cell, mirrored across the band but for 1 cross, and the router copies parts of its route 20 columns along; mirror copies of 296 crosses, across the band; 32 threads |
| Narodni vyshyvky 44 | 30 x 56 | black 360, red 471 | no | red tulips with black hearts down the left, black figures of stems and curled arms, small red diamonds and red tridents in the middle, and down the right a strip of small black figures between two red lines, every 6 rows, touching the field; the field repeats every 16 rows but for 1 cell, so the two line up only every 48 rows; mirror copies of 138 crosses, top to bottom; 29 threads |
| Narodni vyshyvky 45 | 17 x 57 | black 229, red 320 | both ways | red flowers of eight petals about black centres, one above another, between black lines; repeats every 14 rows exactly, and the router copies its route along them; 23 threads |
| Narodni vyshyvky 46 | 23 x 62 | black 747, red 354 | left to right | red diamonds holding white crosses, framed by white bands that wind down the band as a chain on black, red triangles at the sides; repeats every 20 rows but for 1 cell in its last row, and the router copies parts of its route along them; mirror copies of 233 crosses; 31 threads |
| Narodni vyshyvky 47 | 23 x 62 | black 395, red 477 | no | red pomegranates on black stems branching left from a black line, every 14 rows exactly, and down the right small black figures between black lines, every 5 rows, touching the field, so the two line up only every 70 rows; the router copies parts of the field's route every 14 rows; its black is one thread; 10 threads |
| Narodni vyshyvky 48 | 45 x 56 | black 897, red 557 | no | black eight-armed stars and small black squares in a lattice of black bars, red leaves between them, each with a black eye, and down the right, past an empty column, a strip of small red and black figures between black lines, every 6 rows; the field repeats every 18 rows but for 2 cells and is mirrored left to right but for 1 cross; two of its leaves' eyes, read narrowly red, were taken as black, as all the others are; mirror copies of 241 crosses, the black top to bottom; 59 threads |
| Narodni vyshyvky 49 | 28 x 56 | black 380, red 337 | no | red flowers with black centres on black stems with curled arms, every 16 rows exactly, and down the right a strip of hollow black squares and small red crosses between two red lines, every 6 rows, touching the field, the whole repeating every 48 rows; mirror copies of 168 crosses, top to bottom; 28 threads |
| Narodni vyshyvky 50 | 19 x 56 | black 410, red 233 | no | black diamonds with red centres and red figures with black between them, one above another, between black lines; mirrored left to right but for 1 cross; repeats every 12 rows but for 2 cells, and the router copies parts of its route along them; mirror copies of 54 crosses; 23 threads |
| Narodni vyshyvky 51 | 51 x 23 | black 326, red 223 | no | a band drawn across the page: red figures and black stars in turn on a zigzag of black diagonals, and a black line along each edge, beyond an empty row; repeats every 16 columns but for its last 5; mirror copies of 20 crosses, the black; 19 threads |
| Narodni vyshyvky 52 | 31 x 56 | black 559, red 635 | no | red diamonds framed in black about black centres, in a lattice with small black crosses, a red-centred black square in the middle and black and red corner pieces at the sides, and a black line down each side; mirrored left to right but for 2 crosses; repeats every 26 rows but for 1 cell in its first row, and the router copies parts of its route along them; mirror copies of 217 crosses, the red top to bottom; 45 threads |
| Narodni vyshyvky 53 | 18 x 56 | black 442, red 216 | left to right | a narrow band edged in red: black stars and white flowers with red centres in turn, and a black line down each side; repeats every 13 rows exactly, and the router copies its route along them; mirror copies of 34 crosses; 24 threads |
| Narodni vyshyvky 54 | 55 x 56 | black 747, red 916 | no | red flowers, the largest in the middle, small black rosettes, black stars with hooks, and a black line down each side; a half-drop, repeating 25 rows down and 25 columns across, so every 50 rows straight down: the middle flower comes back as quarters in the corners, and the black stars at the top and bottom as the halves down the sides; 3 to 5 cells break each of these shifts: one black cross missing near the top, a black cross beside each corner flower where the middle one has none, and four crosses missing from the last row; mirrored left to right but for 1 cross; mirror copies of 671 crosses; 60 threads |
| Narodni vyshyvky 55 | 39 x 56 | black 832, red 603 | no | red and black stars in a lattice with white crosses, every 14 rows exactly, and down the right, past an empty column, a strip of red rings in black, every 8 rows, so the two line up only every 56 rows; mirror copies of 320 crosses, the red top to bottom; 39 threads |
| Narodni vyshyvky 56 | 46 x 56 | black 714, red 797 | no | black stars in frames of red and white, red eight-pointed stars and small black crosses, every 16 rows but for 1 cell in its first row, and down the right, past an empty column, small black diamonds and red figures between black lines, every 6 rows, the outer line toothed every other row; the router copies the field's route every 16 rows and the strip's every 6; 58 threads |
| Narodni vyshyvky 57 | 39 x 56 | black 500, red 947 | left to right | red stars with black centres in a lattice of red and white, black diamonds at the sides, and a black line down each side; repeats every 18 rows exactly, and the router copies its route along them and 18 columns across; 59 threads |
| Narodni vyshyvky 58 | 21 x 56 | black 311, red 311 | no | red eight-pointed stars about black crosses, one above another, black figures at the sides, and a black line down each side; mirrored left to right but for 3 crosses; repeats every 18 rows but for 2 cells, and the router copies parts of its route along them; mirror copies of 100 crosses, the red top to bottom; 25 threads |
| Narodni vyshyvky 59 | 37 x 56 | black 364, red 786 | left to right | large red stars with black centres and red and black rosettes in turn, white squares between them, and a black line down each side; repeats every 22 rows exactly, and the router copies its route along them; 30 threads |
| Narodni vyshyvky 60 | 59 x 25 | black 501, red 333 | no | a band drawn across the page: two rows of red rosettes with black rings and centres, black stars between, and along each edge a black line beyond an empty row and a toothed one; repeats every 10 columns but for 1 cell, mirrored across the band but for the same cell, and the router copies parts of its route 10 columns along; mirror copies of 160 crosses, across the band; 15 threads |
| Narodni vyshyvky 61 | 21 x 56 | black 486, red 161 | left to right | a strip of red eight-pointed stars and black snowflakes in turn, and a black line down each side; repeats every 16 rows but for 2 cells near its top, and the router copies parts of its route along them; mirror copies of 60 crosses, the red top to bottom; 25 threads |
| Narodni vyshyvky 62 | 36 x 56 | black 713, red 378 | no | down the left a red and black braid between black lines, every 5 rows exactly, and beside it black stepped figures and diamonds with red centres along a zigzag of red bands, and a black line down its right, the black every 24 rows exactly and the red every 48 but for 1 cell, so braid and field line up only every 240 rows; the router copies its route along the braid and the field's black; 39 threads |
| Narodni vyshyvky 63 | 27 x 56 | black 383, red 203 | no | down the left, between black lines, small red and black crosses in turn, every 8 rows exactly, and beside them black stems with red flowers and black branches reaching right to an open edge, every 14 rows exactly, so the two line up only every 56 rows; the router copies its route along both; 28 threads |
| Narodni vyshyvky 64 | 59 x 60 | black 1134, red 578 | no | down the left black and red stars, every 10 rows exactly; in the middle, between black lines, black snowflakes about red diamonds, red corner pieces at the sides and small hollow red squares, a half-drop repeating 14 rows down and 14 columns across but for 1 cell each way, so every 28 rows straight down but for 2 (two black crosses), and mirrored left to right but for the same 2; and down the right red tulips on black stems, every 6 rows exactly; borders and field line up only every 420 rows; the router copies parts of its route along each; mirror copies of 4 crosses; 59 threads |
| Narodni vyshyvky 65 | 21 x 56 | black 313, red 312 | no | down the left red diamonds in a black zigzag edge, every 12 rows exactly (the edge every 4, the diamonds every 6), and beside them, past a black line both touch, red tulips on black stems reaching right to an open edge, every 10 rows exactly, so the two line up only every 60 rows, more than is drawn; mirror copies of 124 crosses, the red top to bottom; 5 threads |
| Narodni vyshyvky 66 | 52 x 56 | black 1090, red 851 | no | down the left a red and black braid between black lines, every 18 rows but for 1 cell, and beside it a large X of black and red bands about a diamond with a red star in it, red stars at the sides, and a black line down its right; the field is mirrored left to right and repeats every 40 rows, both exactly, a half-drop of 20 rows down and 20 columns across but for 2 cells each way, so braid and field line up only every 360 rows; one cell of its bands, read red by its hue, holds mostly black ink, as black crosses beside red ones do, and was taken as black, as its mirror image and its repeat are; mirror copies of 123 crosses, the red; 64 threads |
| Narodni vyshyvky 67 | 11 x 56 | black 204, red 116 | left to right | a narrow strip of red stars with black centres and black hourglass figures in turn, and a black line down each side; repeats every 14 rows exactly, and the router copies its route along them; mirror copies of 56 crosses, the black; 21 threads |
| Narodni vyshyvky 68 | 60 x 23 | black 300, red 528 | top to bottom | a band drawn across the page: two rows of red stars with black centres, black rosettes between, and along each edge a toothed black line; repeats every 10 columns exactly, and the router copies its route along them; mirror copies of 84 crosses, the black; 39 threads |
| Narodni vyshyvky 69 | 18 x 37 | red 199 | no | the letter А; mirror copies of 2 crosses; 7 threads |
| Narodni vyshyvky 70 | 17 x 37 | red 187 | no | the letter Б; mirror copies of 20 crosses, top to bottom; 9 threads |
| Narodni vyshyvky 71 | 17 x 37 | red 200 | no | the letter В; mirror copies of 18 crosses; 7 threads |
| Narodni vyshyvky 72 | 17 x 37 | red 159 | no | the letter Г; mirror copies of 1 cross, top to bottom; 6 threads |
| Narodni vyshyvky 73 | 19 x 37 | red 216 | no | the letter Д; its feet reach down through the lower ornament; mirror copies of 20 crosses; 8 threads |
| Narodni vyshyvky 74 | 17 x 37 | red 168 | no | the letter Е; mirror copies of 20 crosses, top to bottom; 9 threads |
| Narodni vyshyvky 75 | 25 x 37 | red 265 | left to right | the letter Ж; mirror copies of 92 crosses; 10 threads |
| Narodni vyshyvky 76 | 17 x 37 | red 177 | no | the letter З; mirror copies of 18 crosses; 8 threads |
| Narodni vyshyvky 77 | 9 x 37 | red 115 | no | the letter І; narrower ornaments of its own; mirrored left to right but for 6 crosses; mirror copies of 19 crosses, top to bottom; 5 threads |
| Narodni vyshyvky 78 | 17 x 37 | red 195 | no | the letter И; mirrored left to right but for 6 crosses; mirror copies of 18 crosses; 5 threads |
| Narodni vyshyvky 79 | 16 x 37 | red 182 | no | the letter К; mirror copies of 16 crosses; 6 threads |
| Narodni vyshyvky 80 | 17 x 37 | red 186 | no | the letter Л; mirror copies of 3 crosses; 6 threads |
| Narodni vyshyvky 81 | 25 x 37 | red 284 | no | the letter М; one cross fewer than the other letters in each ornament, as drawn; mirror copies of 26 crosses; 8 threads |
| Narodni vyshyvky 82 | 17 x 37 | red 197 | no | the letter Н; mirrored left to right but for 2 crosses; mirror copies of 9 crosses, top to bottom; 4 threads |
| Narodni vyshyvky 83 | 17 x 37 | red 172 | no | the letter О; one cross fewer than the other letters in its lower ornament, as drawn; mirror copies of 2 crosses, top to bottom; 4 threads |
| Narodni vyshyvky 84 | 17 x 37 | red 186 | left to right | the letter П; mirror copies of 3 crosses; 5 threads |
| Narodni vyshyvky 85 | 17 x 37 | red 162 | no | the letter Р; 7 threads |
| Narodni vyshyvky 86 | 17 x 37 | red 167 | no | the letter С; mirror copies of 20 crosses, top to bottom; 8 threads |
| Narodni vyshyvky 87 | 21 x 35 | red 196 | no | the letter Т; curls at its foot, and the spike of its lower ornament one cross long, not three, as drawn, so it stands 2 rows shorter; mirrored left to right but for 1 cross; mirror copies of 37 crosses; 6 threads |
| Narodni vyshyvky 88 | 17 x 37 | red 176 | no | the letter У; mirror copies of 19 crosses, top to bottom; 7 threads |
| Narodni vyshyvky 89 | 19 x 37 | red 193 | left to right | the letter Ф; narrower ornaments of its own; mirror copies of 27 crosses; 9 threads |
| Narodni vyshyvky 90 | 17 x 37 | red 192 | no | the letter Х; mirrored left to right but for 5 crosses; mirror copies of 19 crosses; 6 threads |
| Narodni vyshyvky 91 | 18 x 37 | red 203 | no | the letter Ц; its tail reaches down through the lower ornament; mirror copies of 19 crosses, top to bottom; 6 threads |
| Narodni vyshyvky 92 | 17 x 37 | red 157 | no | the letter Ч; 5 threads |
| Narodni vyshyvky 93 | 25 x 37 | red 273 | left to right | the letter Ш; mirror copies of 19 crosses, top to bottom; 7 threads |
| Narodni vyshyvky 94 | 25 x 37 | red 287 | no | the letter Щ; its tail reaches down through the lower ornament; mirrored left to right but for 16 crosses, its tail; mirror copies of 18 crosses, top to bottom; 7 threads |
| Narodni vyshyvky 95 | 20 x 37 | red 183 | no | the letter Ъ; a wavy flag at its top left; 5 threads |
| Narodni vyshyvky 96 | 19 x 37 | red 211 | no | the letter Ы; mirror copies of 20 crosses, top to bottom; 8 threads |
| Narodni vyshyvky 97 | 17 x 37 | red 173 | no | a letter not identified: a stem down the right, with a bowl joined to its lower left, like Ь turned over left to right, as the book's page has it too; mirror copies of 20 crosses, top to bottom; 7 threads |
| Narodni vyshyvky 98 | 20 x 37 | red 196 | no | the letter Ѣ; the wavy flag of Ъ and a bar through its stem; 7 threads |
| Narodni vyshyvky 99 | 22 x 37 | red 242 | no | the letter Ю; mirror copies of 21 crosses, top to bottom; 8 threads |
| Narodni vyshyvky 100 | 17 x 37 | red 183 | no | the letter Э; mirror copies of 17 crosses; 5 threads |
| Narodni vyshyvky 101 | 17 x 37 | red 195 | no | the letter Я; mirror copies of 3 crosses; 6 threads |
| Narodni vyshyvky 102 | 17 x 37 | red 183 | no | the letter Ѳ, О with a bar across; one cross fewer than the other letters in its upper ornament, as drawn; mirrored left to right but for 11 crosses; mirror copies of 17 crosses, top to bottom; 5 threads |
| Narodni vyshyvky 103 | 17 x 37 | red 201 | no | the letter Й: И with a leaf of 5 crosses at its top right for the breve, one fewer than the redrawn chart draws, as the book has it, at the user's word; mirrored left to right but for 11 crosses; mirror copies of 27 crosses, top to bottom; 7 threads |
| Narodni vyshyvky 104 | 25 x 45 | black 352, red 209 | left to right | drawn across the printed page, so down the turned one: round black spots and small hollow black squares in pairs, in turn, red diamonds between them and red arcs about them, and down each side, past an empty column, a toothed black edge, a tooth every 4 rows; the field repeats every 21 rows but for 1 cross in its last row, red in the book too, so field and edges line up only every 84 rows; the router copies parts of its route along both; mirror copies of 163 crosses; 25 threads |
| Narodni vyshyvky 105 | 45 x 45 | black 244, red 392 | all eight ways | a medallion: four red petals edged in black about a black centre, in a ring of black crosses, red curls and sprigs about them, and at each of its four points a spike with small sprigs; the router copies its route by the half turn and both diagonal mirrors; 26 threads |
| Narodni vyshyvky 106 | 25 x 45 | black 360, red 306 | left to right | drawn across the printed page, so down the turned one: red diamonds with black centres in turn with red figures with black hooks at their sides, and down each side, past an empty column, a toothed black edge, a tooth every 4 rows; the field repeats every 18 rows exactly, with the two red crosses near its top that the book has and the redrawn chart leaves out, added at the user's word, so field and edges line up every 36 rows; the router copies parts of its route along the field; mirror copies of 66 crosses, the black top to bottom; 25 threads |
| Narodni vyshyvky 107 | 55 x 27 | black 432, red 411 | top to bottom | a band across the turned page: large X's of red bands edged with black crosses, between each two a diamond with a red cross in it, red and black triangles against the edges, and along each edge, past an empty row, a toothed black line, a tooth every 4 columns; the field repeats every 21 columns exactly once set as the book has it, at the user's word (an extra black cross the redrawn chart puts at the second X, in each of two rows, taken out, and the two red crosses of the last column added), so field and edges line up only every 84 columns; the router copies parts of its route along both; 20 threads |
| Narodni vyshyvky 108 | 55 x 27 | black 570, red 417 | top to bottom | a band across the turned page: red diamonds checkered with black, black hourglass figures with red centres between them, red and black triangles against the edges, and along each edge, past an empty row, a toothed black line, a tooth every 4 columns; repeats every 16 columns exactly, and the router copies its route along them; 31 threads |
| Narodni vyshyvky 109 | 33 x 56 | black 582, red 544 | left to right | two black four-pointed stars dotted with white, each on a black bar across, among red petals and white crosses, and down each side, past an empty column, a black line; repeats every 28 rows exactly and is mirrored exactly, once two cells the book and the redrawn chart leave empty, in its top bar and at its left, are black, at the user's word; the router copies parts of its route along the repeat; mirror copies of 186 crosses, the black; 36 threads |
| Narodni vyshyvky 110 | 35 x 56 | black 443, red 902 | no | red diamonds edged with white bands that cross in X's, a black star in the red of each, half diamonds at the sides; repeats every 30 rows exactly, with the four red crosses beside the bands' crossings that the book has and the redrawn chart leaves out; mirrored left to right but for 6 crosses, three pairs in a short diagonal, red on one side and black on the other, as the book has them, at the user's word; mirror copies of 498 crosses; 53 threads |
| Narodni vyshyvky 111 | 49 x 56 | black 685, red 911 | left to right | large X's of red bands, black bars across their crossings with black arrowheads and diamonds, and between them white fields with small black and red figures; repeats every 44 rows exactly and is mirrored exactly once set at the user's word: the redrawn chart's extra black cross near the bottom right corner taken out and its red at a bar's end made black, and where the book breaks the repeat too, three red crosses added to the top left corner, the bottom left corner redrawn like the other three and the black at the foot of the middle added; mirror copies of 535 crosses; 48 threads |
| Narodni vyshyvky 112 | 26 x 56 | black 388, red 275 | no | red tulip sprigs on curved stems from black stalks with black arrowheads, toward the right, and down the left a black ladder; repeats every 22 rows exactly, and the router copies parts of its route along them; 24 threads |
| Narodni vyshyvky 113 | 35 x 56 | black 443, red 693 | left to right | two large red flowers with black crosses at their hearts, red leaves at the sides, a small black star between them and half of one at the foot; repeats every 30 rows but for two red crosses of its top row, of a motif cut off above it, as drawn; the redrawn chart's extra black cross in the star taken out and the half star's two corner crosses added, at the user's word; mirror copies of 436 crosses; 36 threads |
| Narodni vyshyvky 114 | 41 x 56 | black 754, red 590 | left to right | black bars across with arrowheads, every 36 rows, and between them red petals with black spots about black four-pointed stars with long arms; repeats every 36 rows exactly and is mirrored exactly once a red cross the book and the redrawn chart draw against both is taken out and a stray mark of two black crosses above its top edge left out, at the user's word; mirror copies of 560 crosses; 33 threads |
| Narodni vyshyvky 115 | 49 x 56 | black 838, red 929 | no | a medallion in a square: a black and red star at its heart, red petals with black spots about it, small black stars and red diamonds, and down each side, past an empty column, a black line; the red crosses the redrawn chart leaves out and the book has, and those the book leaves out where its mirror and its repeat have them, added at the user's word; mirrored left to right but for 2 crosses, at the top corners, the left made black at the user's word; mirror copies of 819 crosses; 82 threads |
| Narodni vyshyvky 116 | 17 x 56 | black 316, red 208 | left to right | a narrow band: red flowers of four petals with black hearts in turn with black stars, between black lines; repeats every 14 rows exactly, as the book has it to its foot, the redrawn chart's rows 35 to 55, which leave the repeat, set as the book has them at the user's word; the router copies parts of its route along the repeat; mirror copies of 56 crosses, the black; 18 threads |

## Russian Rushnik

Patterns from a book titled Russian Rushnik, named after that title at the user's word, each read off a chart the user
supplied. Pattern 1's chart is 170 x 395 pixels, drawn 5 pixels a cell over a grid, with no scan of the book's page.
Each cell was read as black, red or empty by the mean colour of its inner 4 x 4 pixels, none of them in doubt: every
empty cell's darkest channel is 218 or more, every black cell's brightest 64 or less, and every red cell's red is
above its green by 88 or more. Before anything was made, its one odd place was called out: a cell at (29, 12),
counting from 0 at the top left, is empty on the chart where its mirror image, (1, 12), and the same place in the
lower half of the field, (29, 42), are red; it is red, at the user's word. The pattern was then written as a picture
at one pixel a cross and made into a project with `import-picture --crop`, black first; black is DMC 310 and red DMC
321, as for Narodni vyshyvky. It is made of bands of rows, one above another, parted by red lines, that repeat across
at different lengths: a top band of black crowns over red blocks set between them, every 4 columns, and below it a
field of stars and a band of diamonds, every 30; the chart seems to draw one period of these two, from one of their
mirror lines, x = 0, past the other, x = 15. So one open repeat across it would repeat only every 60 columns ("That
pesky little top row would make this a large length"), and it is kept as drawn, not as an open repeat (amendment 26
gives each band an open repeat of its own: the tests stretch it so, centred, to 31, 61 and 91 columns, every row then
mirrored about the middle and the crowns whole at both ends). The user also sent a photograph of the cloth itself,
which is not kept: the pattern is stitched across both ends of a towel, with lace below it, and it has two diamonds to
each star, as the chart has; it is too coarse to show single crosses, and does not reach the towel's sides, where the
bands end.

Pattern 2's chart is 620 x 755 pixels, drawn the same way, red on white; each cell was read as red or empty the same
way, none of them in doubt: every empty cell's darkest channel is 207 or more, every red cell's green 58 or less and
its red above its green by 107 or more. It shows a town of towers and houses with a four-petalled flower on a branch
at each side, above two lines, and below them a tulip between two beasts over a dotted border, the tulip's stem
running down through it. The flowers are mirrored exactly both ways; the town is drawn freehand, its buildings
overlapping, and where a part is mirrored, it is mirrored exactly. Before anything was made, its odd places were
called out, and all are kept as drawn at the user's word: the beasts and the border are mirrored about x = 60, the
tulip and its stem of two lines about x = 61, so the tulip's lower leaf touches the beast's foreleg on the right and
is parted from it by a white diagonal on the left; the tulip's tip, two columns wide at x = 60 and 61 between the
lines, forks at y = 105 to x = 59 and 62; and the lower line runs from x = 0, a cell further left than the upper line
and the border, which run from x = 1; all end at x = 119. It was made into a project as pattern 1 was; red is DMC 321.

Pattern 3's chart, of a towel's ends, is 975 x 515 pixels, drawn the same way, red on white, its red a little darker
than pattern 2's; each cell was read as red or empty the same way, none of them in doubt: every empty cell's darkest
channel is 217 or more, every red cell's green 59 or less and its red above its green by 82 or more. Two square panels
of 81 x 81 cells, each with four solid squares about a square of nested squares, stand side by side in a chain border
9 cells wide, parted by a band 11 cells wide of rings and lattices every 8 rows about a centre of its own. Each panel
maps onto itself all eight ways about its centre, the right panel is the left moved 92 columns, and the border's sides
are its top turned about the corner, all exactly. Before anything was made, its two odd places were called out, and
both are made as suggested, at the user's word: where the band meets the border at the bottom, (94, 93) and (96, 93)
are red, so that the junction has the bar of three cells at x = 94 to 96 that the one at the top and the border's own
junctions over each panel's centre have; and at the band's centre (97, 49) is red, so that its middle row is a bar of
five cells, x = 93 to 97, mirroring (93, 49). The whole is then mirrored exactly both ways about (95, 49). It was made
into a project as patterns 1 and 2 were; red is DMC 321, as for them. Mirrored, its route is copied by its symmetry
and costs more than the near-mirror route the pattern as drawn had: 19,687 with 148 threads, against 19,284 with 117.

Pattern 4's chart is 180 x 420 pixels, drawn the same way, red on white; each cell was read as red or empty the same
way, none of them in doubt: every empty cell's darkest channel is 230 or more, every red cell's green 56 or less and
its red above its green by 97 or more. It has no odd places. Three bands of rings between double lines, a ring every 8
columns with a dot between each two, part two fields of stars; the upper field is two periods of 16 rows tall, the
lower one, and the three ring bands and all three periods of the field are alike, cell for cell. Across, the field
repeats every 32 columns, mirrored about x = 0 and x = 16, and the ring bands every 8, mirrored about every fourth
column: so, as for pattern 1, the chart draws one period, 32 columns, from a mirror line, x = 0, and the pattern as
drawn is not mirrored, column 0 having no partner. Up and down, each band and each period of the field is mirrored
about its middle row. It was made into a project as patterns 1 to 3 were; red is DMC 321.

Pattern 5's chart is 606 x 510 pixels, drawn 6 pixels a cell over a grid, in three colours on white: a red, a darker
red and a blue. Each cell was read by the mean colour of its inner 5 x 5 pixels, none of them in doubt: every empty
cell's darkest channel is 230 or more, the reds' red 190 to 208 and the darker reds' 128 to 143, both above their
green by 70 or more, and the blues' blue above their red by 150 or more. The chart's red, #c84053, is pinker than the
book's others; red is DMC 321 as for them. Before anything was made, the darker red was chosen, at the user's word, to
go with 321: DMC 221, Shell Pink - Very Dark, which differs from 321 by 13.2 (CIEDE2000), as near as any candidate to
the chart's own 13.9 between its red and darker red; and the blue is DMC 995, Electric Blue - Dark, the nearest to the
chart's #0a6eac, by 5.4. A rooster between two hens that face it, the darker red drawing their feathers, eyes and
beaks, stands on a border of blue scrolls and red hearts in three units, mirrored about x = 48. Its odd places were
called out first: at the user's word, a blue dot at the border's right end, at (94, 74), is moved to (93, 74), the
mirror image of the one at (3, 74), so the border is mirrored exactly; and the hens, which are near mirror images
about x = 47.5, half a column from the border's line, but differ in 44 cells of breast, beak, tail, legs and wing
lines, drawn freehand, are kept as drawn.

| Pattern | Canvas | Crosses | Mirrored | Notes |
|---|---|---|---|---|
| Russian Rushnik 1 | 30 x 75 | black 300, red 646 | no | three bands parted by two red lines: black crowns over red blocks set between them, a crown every 4 columns; a red eight-pointed star in a black diamond, black bars at its corners and red sprigs at its sides; and two red diamonds edged in black about black and red centres, small diamonds above them and black forks at their foot, the field and the diamonds every 30 columns; the cell (29, 12), empty on the chart, red at the user's word; mirrored left to right about x = 15 but for the 44 crosses of its first column, which only the copy before it would pair; the router copies parts of its route along the top band and the red lines; mirror copies of 304 crosses; 31 threads |
| Russian Rushnik 2 | 120 x 147 | red 6050 | no | a town of towers, a flag on the tallest, a dome patterned on one side and houses below, with a four-petalled flower on a branch at each side, whole at the top left and the right and cut by the edges below the one and above the other; two lines; a tulip on a stem of two lines between two beasts that face it; a dotted border the stem runs through; the beasts and the border mirrored about x = 60, the tulip about x = 61, and its tip and the lower line's first cell as drawn, at the user's word; 75 threads |
| Russian Rushnik 3 | 191 x 99 | red 7641 | both ways | a towel's ends: two square panels side by side, each of four solid squares about nested squares and mapped onto itself all eight ways, in a chain border, parted by a band of rings and lattices; the band's bottom junction with the border and its centre made mirrored as suggested, three cells, at the user's word; 148 threads |
| Russian Rushnik 4 | 32 x 80 | red 1100 | no | three bands of rings between double lines, a ring every 8 columns, parting two fields of stars, two periods of 16 rows above and one below; one period across, 32 columns, drawn from a mirror line, the field repeating every 32 columns and the rings every 8; 26 threads |
| Russian Rushnik 5 | 97 x 81 | red 1589, darker red (DMC 221) 133, blue (DMC 995) 519 | no | a rooster between two hens that face it, on a border of blue scrolls and red hearts in three units; the border mirrored about x = 48, its one stray dot moved at the user's word, the hens near mirror images, drawn freehand, kept as drawn; 78 threads |

## Jabberwock

A chart the user sent as "the Бармаглот" (the Jabberwock), not knowing what it is meant to show, named Jabberwock at
the user's word. The user supplied the chart alone, 620 x 605 pixels, drawn 5 pixels a cell over a grey grid, red on
white. Each cell was read as red or empty by the mean colour of its inner 4 x 4 pixels, none of them in doubt: every
empty cell's darkest channel is 199 or more, every red cell's green 34 or less and its red above its green by 130 or
more. It seems to show two wings, a fan of feathers or fingers with a sword hilt and guard across from it, a sprig of
small crosses between them and slanting limbs below, filled with lattices: white pluses every 6 columns and 4 rows,
every other row of them shifted by 3, in the body and the fan; white columns with bars across every 4 columns and 2
rows down the middle; white squares of 2 x 2 every 3 cells in the wings' feathers. Before anything was made, its one
odd place was called out: a red cross at (72, 99), counting from 0 at the top left of the cropped grid, in a white
column of the middle stripe, white on every other row from y = 59 to 103; it is white, at the user's word. The sprig's
steps along its stem, 6 cells diagonally three times and then 5 twice, were left as drawn. The pattern was then
written as a picture at one pixel a cross and made into a project with `import-picture --crop`; red is DMC 321, as for
Narodni vyshyvky. It is the largest of the levels in one colour, 5698 crosses, and is not mirrored.

| Pattern | Canvas | Crosses | Mirrored | Notes |
|---|---|---|---|---|
| Jabberwock | 120 x 117 | red 5698 | no | two wings of slanting feathers, white squares in their upper parts and white pluses in their lower; a fan of fingers or feathers at the right; at the left what looks like a sword's hilt and guard, mirrored about its middle row; a sprig of small crosses on a diagonal stem between the wings and the fan; slanting limbs below; the body and the fan filled with white pluses, a striped column between them; the cross (72, 99), red on the chart, white at the user's word; 26 threads |

## Risunki

Patterns from a book of 1938, "Рисунки для вышивок" (Designs for embroidery), issue 1, named Risunki at the user's
word and numbered in chart order from its first page inside, the cover's rose border not among them. As for Narodni
vyshyvky, the user sends each page twice, the book's page and a redrawn chart of it, and the cells are read off the
redrawn chart, the book's page settling doubtful ones. The book is printed in four colours whose plates are out of
register in places, its green and red overprinting a dark brown where they meet. The flosses are the user's choice, to
be kept for the rest of the book as far as possible: blue #6085b8, DMC 334 Baby Blue – Medium, Anchor 977; red
#bd1136, DMC 321, Anchor 47, as for the other books; green #36b26b, DMC 912 Emerald Green – Light, Anchor 209; and
yellow #fdd769, DMC 743 Yellow – Medium, Anchor 302.

Page 1's redrawn chart is 875 x 494 pixels, drawn 5 pixels a cell, in blue, red, green and yellow on white. Each cell
was read by the mean colour of its inner 4 x 4 pixels as the nearest of white, blue (#486498), red (#b9190f), green
(#588c50) and yellow (#f0c828), and as in doubt where none was within 60 of it. Six patterns stand on the page,
numbered by their top edges and then from the left: a corner of a key border at the top left, a band of squares at the
top right, a band of flowers, an upright band at the right, a corner of another key border at the bottom left and a
band of a vine. Before anything was made their odd places were called out, and each was settled as suggested, at the
user's word; coordinates count from 0 at the top left of each pattern. In pattern 1 the book's page draws the left
arm's lowest key about a row shorter, ending the arm at y = 38; the redrawn chart's, kept, ends it at y = 39, so that
the left arm is the top arm turned about the corner's diagonal. In pattern 2 the book's page has a white square of 2 x
2 cells on rows 8 and 9 every 8 columns, at x = 4, 12 and so on to 92; the redrawn chart leaves out every other one,
and those at x = 12, 28, 44, 60, 76 and 92 are white, as the book has them. In pattern 3 the first repeat, x = 0 to
23, has its stem, leaves and lower flower a cell left and a row up of where the repeat of 24 puts them; they are put
in step, as the third repeat has them, and the stem's cross at (24, 17), missing where the first repeat meets the
second, is filled; the last upper leaf, a cell right and a row down and over the stem at (84, 12), is put in step too.
Both ends are kept as drawn, without the parts of flowers the edges would cut. In pattern 6 the first two repeats, x =
0 to 31, stand a cell left and a row up of the rest, the third changing over midway; they are put in step with the
repeat of 16, the left end kept as drawn, without the part of a leaf the edge would cut, its first berry keeping the
red cross drawn in that leaf's place, at (4, 6). Pattern 4's blue is the least clear colour on the redrawn chart,
nearer green there than elsewhere, and ten of its cells were in doubt; as the band's repeat and its mirror about x =
13 have them, (10, 1), (10, 27), (10, 53), (21, 19) and (20, 20) are blue, the last two read as green, and (16, 6),
(17, 7), (11, 13), (15, 31) and (17, 33) are empty. Where the book's green and red overprint, the redrawn chart reads
each cell the same way in every repeat. One more odd place, found after the others were settled: in pattern 5 both
charts draw the left arm's top key a row shorter than its others, its red square 3 rows tall, not 4; at the user's
word it is made like the others by repeating its middle row, y = 4, under the closing bar at the top as drawn, so that
the pattern is 39 rows tall, not 38, and its left arm is the bottom arm turned about the corner's diagonal but for
that bar. Each pattern was then written as a picture at one pixel a cross and made into a project with `import-picture
--crop`.

Page 2's redrawn chart, 870 x 514 pixels, was read the same way. It holds three bands across the whole of the book's
grid, 170 columns: blue bellflowers on a winding red stem with green leaves (7); red roses and a blue pansy among
green leaves between two blue lines, chequered on their inner sides, which belong to it, at the user's word (8); and
bunches of blue grapes under red arches with green leaves (9). The column either side of the grid, empty on the
redrawn chart, is margin, where the book's colours only spill over. The book's red and green print 2 to 4 pixels below
its blue, under half a cell, and at most 2 pixels across; each lies within about a quarter of a cell of the printed
grid, and the redrawn chart has every colour in the right cells against the others, no colour or part of one a row or
column off. Its few slips of colour were corrected, as the user asked, where the book and the repeats agree: in
pattern 7 the right bellflower's green cap, drawn red at (162 to 165, 2), is green, and the red at (166, 3) goes;
(147, 14), blue where the red stem meets the flower, is red; (137, 15) is red and (2, 16) green. The other odd places
were called out first and settled as suggested, at the user's word. In pattern 7 the middle bellflower's white slit
lies a cell left of the other two's and (90, 10) is blue where they have white, and the right one has a white cross at
(158, 8) where they have blue, on both charts; both are made like the left one. In pattern 8, where the redrawn chart
departs from both the book and the other rose, it follows the book: the right rose's top notch, (124, 7), (125, 7) and
(124, 8), and (7, 26) are red, (55, 28) and (169, 33) green, and (55, 17), (3, 24), (2, 31) and (4, 31) empty; the 14
leaf cells in which the two roses still differ, on both charts, are kept as drawn. In the pansy, drawn once, the user
ruled (83, 28) blue and the green crosses at (66, 22) and (72, 33) removed, as the book has them. In pattern 9 the
first leaf and the red line under it, x = 0 to 22, stand a cell right of where the repeat of 49 puts them, on both
charts, the red curl beside them in step; they are put in step, the edge cutting off the leaf's first column; and the
first and third bunches lose the grape crosses the others lack, at (31, 16), (31, 17) and (131, 8).

Page 3's redrawn chart, 840 x 524 pixels, was read the same way. Five patterns stand on it, numbered by their top
edges and then from the left: a band of sickles and hammers at the top left (10); a corner at the top right, with
hammer-and-sickle medallions along its top and down its right (11); a corner at the left, with a hammer and sickle in
its corner square (12); a band of red flowers in the middle (13); and a band of red flowers and green swirls at the
bottom right (14). The book's red prints up to 2 pixels right of its blue and 2 to 4 pixels below it, its green up to
2 pixels off, under half a cell; where red runs beside a blue line it partly overprints it and looks dark, as along
pattern 10's fringes and pattern 12's bottom red line, where the redrawn chart is right. The odd places were called
out first and settled as suggested, at the user's word. In pattern 10 the first unit's blue cross at (10, 10), which
the other three units lack on both charts, is removed. In pattern 11, where the hammer's handle crosses the sickle,
the redrawn chart swaps the two colours in the top arm's third medallion and the right arm's upper one; as the book
and the other medallions have them, (69, 9) and (88, 28) are blue and (68, 10) and (87, 29) red. A cell of the
sickle's lower curve, blue in medallions 1 and 3 and empty in the others in the book itself, is blue in all five: (30,
20) and (77, 67) are blue. The right arm's cross lacks a cherry's stem that the top arm's has, on both charts; (75,
51) and (76, 51) are red. Where the red frame lines meet, the book's solid red corner is followed: (92, 3) and (94,
5), empty, and (94, 3), drawn blue, are red. The first medallion's circle, cut off by the arm's left end, is made like
the others at its top left: (0, 8) is empty and (1, 9) blue. The inner zigzag's last cross, (66, 69), green on the
redrawn chart and blue in the book, stays green as the repeat has it, and the sprig in the inner corner, not
mirror-symmetric on either chart, is kept as drawn. In pattern 12 the upright half lacks, on both charts, the
scalloped red line inside the frame and two crosses in each arch that the bottom half has; it is made the bottom
half's mirror image about the corner's diagonal, which adds 30 red crosses and moves one, (19, 34), a row up, the
hammer and sickle in the corner square left as drawn; and the bottom arm's last column gets the red cross at (102, 53)
that the repeat has and both charts lack. In pattern 14 each flower's extra red cross on its left, on the redrawn
chart only, is removed, at (4, 7), (23, 9) and (42, 7), and the right-hand swirl's red stem is put a column right, in
step with the repeat as the book has it: (53, 12), (54, 12), (52, 13) and (53, 13) are red, (52, 12) and (51, 13)
empty. The doubtful cells, pattern 12's (40, 52) and (82, 52) and pattern 13's (54, 6), are white, as the book and the
repeats have them.

Page 4's redrawn chart, 785 x 479 pixels, was read the same way. Three bands stand on it, one under another: red
stripes between blue borders (15); blue branches with red leaves and berries, and under them a strip of red and blue
pairs (16); and a wide blue zigzag with red sprigs and blue stems in the triangles above and below it, among blue
curls (17). The book's red prints 1 to 4 pixels left of its blue, and in pattern 17 also 2 pixels above it, under half
a cell; in pattern 15 it spreads about 1.5 pixels into the white on either side, so that its stripes look wider than
they are, and the redrawn chart is right. The odd places were called out first and settled as suggested, at the user's
word. In pattern 15 the top two blue lines, y = 0 and 3, end a column short of the other two on both charts; (152, 0)
and (152, 3) are blue, so that all four end together. In pattern 16 the redrawn chart has a red cross at (21, 7) that
the book lacks, and so has each of its five copies every 24 columns; (21, 7), (45, 7), (69, 7), (93, 7), (117, 7) and
(141, 7) are empty. In pattern 17 the middle part under the zigzag's peak, a trapezoid on rows 5 to 28 from x = 74 − y
to x = y + 78, is drawn turned over left to right on both charts, as the user saw; it is turned back about x = 76,
which changes 386 cells, so that the band is turned upside down every 40 columns and repeats every 80. The red cross
at (45, 20), which none of the figure's other copies has, is removed.

The book draws 25 blue curls, small spirals of line, in the white of pattern 17; the redrawn chart traces them through
cells, and those 81 cells, the only doubtful ones on the page, are white. At the user's word the curls are kept as
lines in the blue, about as curvy as the book draws them, in one shape pooled from all of them that repeats with the
band. Turned upside down every 40 columns, each curl is a copy of one of seven in the band's first 40 columns. On the
book's page, its crosses masked, each copy was turned or mirrored to a common orientation, as its spiral's sense and
opening show, aligned to an eighth of a cell, and all 25 were averaged. A path of single steps along cell edges and
cell diagonals was fitted to the averaged curl's centreline by least squares, with a price on each step: an octagonal
loop 3 cells across, opening into a tip of two steps that turns inward, 9 steps in all. Each of the seven curls is
that path turned or mirrored as its copies are, at the whole cell where most of it lies on the book's ink, even the
one that the book draws smaller; where the book's outer arm ends against a cross, in three of them, the path ends a
step short, against it, and two get the tails of two steps that the book draws them with. Every copy is the exact
image of its curl under the band's turn, so the curls repeat with the band, and one copy that the book leaves out, its
holes at x = 145 to 148, y = 16 to 19, is added. No line crosses or runs along a cross, and no cell has two diagonals.

Page 5's redrawn chart, 740 x 469 pixels, was read the same way, in blue, red and yellow. Five patterns stand on it:
an upright band of diamonds and hooks between toothed blue edges (18); a corner of a border along the top and down the
right, red flowers and blue curls about a winding double blue line (19); an upright band of red stars and blue
diamonds between blue keys (20); a square of red flowers in a blue lattice, inside the corner (21); and a band of red
and yellow figures inside a blue frame (22). The book's plates are badly out of register on this page, its red up to
1.3 cells above its blue and warped as well, so its red was not compared cell by cell; its blue lies on the redrawn
chart's and settled the doubtful places. The odd places were called out first and settled as suggested, at the user's
word. Pattern 18 is mirrored about row 41 but for its ends and a spur, as both charts draw it: its top row gets the
blue crosses that the bottom row has, at x = 0, 1, 3, 6, 22 and 23, and its upper hook the two-cross blue spur that
the lower one has, at (18, 28) and (19, 27). In pattern 19 the top arm's second repeat, 30 columns on, has 10 blue
crosses that the first lacks, on the redrawn chart only, thickening its stem and the leaves at its base; (42, 2),
(42, 3), (41, 4), (44, 5), (47, 6), (41, 7), (48, 7), (42, 8), (42, 9) and (48, 9) are empty. Pattern 21 is a lattice
that repeats 8 cells right and 8 down. The redrawn chart has 7 blue crosses at its top right that the book and the
lattice lack, now empty: (22, 5), (23, 5), (21, 6), (22, 6), (23, 6), (21, 7) and (22, 7); and its bottom left corner
lacks, on both charts, the red hook of 5 crosses that the other three corners have, now added at (0, 22), (0, 23),
(1, 23), (1, 24) and (2, 24). Pattern 22's nine greyish cells, blue smudged by the yellow beside them, are blue, as
the book has them, and its seven pale cells white or yellow, as its repeat has them; pattern 18's one pale cell,
(18, 20), is white, as its mirror image is.

Page 6's redrawn chart, 875 x 494 pixels, was read the same way, in blue, red and green. The book prints six of its
seven patterns turned through 45 degrees, as corners whose arms run down to the left and right from a point; the
redrawn chart turns them back into square corners, a cell of the book still a cell, and its turn matches the book's
printed corners closely, so its shapes were kept and only made even. Numbered in the book's order, which the redrawn
chart does not keep, they are: a red corner with white curls along both arms (23); a green one like it (24); an
upright band of red keys between blue lines (25); a blue key corner with red squares (26); a corner of red and blue
flowers inside a blue comb edge (27); a blue chain corner (28); and a blue meander corner (29). The odd places were
called out first and settled as suggested, at the user's word, with the user's own changes to 24 and 26. Each corner's
arms are cut to the same length, which drops stray cells at the end of the longer arm. In 23 the third curl's one
white cell, (39, 9), and its turned copy, (9, 19), are red, as in the other curls. In 24 the curls sit off the middle
of the band in the book too, with about 2.1 cells of green outside them and 2.8 inside, which the redrawn chart rounds
to 2 and 3; a row of green is added outside each arm, at the user's word, for 3 and 3. In 26 the top cell of each
arm's last leg, (38, 2) and (2, 38), is filled; at the user's word the corner piece's doubled inner walls are made
single, so that its walls run on into the straights, its small red square is grown to 3 x 3, at x and y = 8 to 10, to
stay a cell off the walls, and the inner blue line is moved in to a cell off the keys. In 27 the flowers sat 2 cells
off the top comb but 1 off the right one; they are moved a column inwards, 2 cells off both, as the book spaces them,
which puts the corner flower on the diagonal. The chain, 28, is blue, as the book prints it; the redrawn chart has it
green. The redrawn chart's meander, 29, is the book's mirrored about the corner's diagonal, its arms swapped, and is
mirrored back. The middle band, 25, is as drawn: the book's red plate is out of register in its lower half, adding red
at the ends of some keys, and the redrawn band repeats exactly.

Page 7's redrawn chart, 850 x 534 pixels, was read the same way, in blue and red. Three patterns stand on it: a corner
inside a blue frame along the left and the bottom, a bouquet of red and blue buds and leaves about a stem on the
corner's diagonal (30); a block of blue diamonds and red frames cut from an all-over pattern (31); and a band of red
stars above and below a winding blue chain (32). The book's inks lie up to half a cell above and to the left of its
printed grid, so the redrawn chart's placing was kept; its shapes match the book's. The book draws the stars' petals
with half crosses along their slanting edges, which cannot be stitched here, and the redrawn chart's whole-cross
petals are kept, at the user's word. The odd places were called out first and settled as suggested, at the user's
word, with the user's own change to two of 30's curls. Pattern 30's thin curls are back stitch, as the book draws
them; the redrawn chart sometimes runs them through half-cell points, so each is a whole-cell version of the redrawn
chart's, and each curl is the exact image of its partner about the corner's diagonal. The left bud's lower red spiral,
its holes at x = 7 to 9, y = 19 to 22, is the upper one's image about the bud's own axis, which follows the book more
closely, and so is its partner on the lower bud. The two curls at the stem's lower fork, at x = 11 to 14, y = 25 to
27, and x = 16 to 18, y = 29 to 32, are drawn in the book one as a ring of crosses and one as a thin spiral, and in
the redrawn chart both as small hooks; both are back stitch, a step longer than the redrawn chart's, that step
straight, so that they curl in with a 135 degree turn, at the user's word. The upper left red bud's blue tendrils have
no image at the lower right red leaf on either chart and are kept, so only the red is mirrored. Pattern 31 repeats 13
cells left and 13 down, and 15 right and 15 down. The redrawn chart has two blue crosses that the book and the repeat
lack, now empty, (57, 25) and (56, 26), and one pale cell, (26, 3), white as its copies are; its left edge, at y = 28
to 36, and its top right cell are trimmed off the repeat on both charts, and are kept. Pattern 32 repeats every 56
columns, the lower stars the upper ones 28 columns on, turned over, and each star's two sprigs have a back-stitch
stalk of two diagonal steps. Both charts put the middle lower star's right sprig a column too far out; it is moved in,
at x = 71 to 78, y = 12 to 18, as the other five sprigs stand. Both ends cut through the outer sprigs alike, as the
band's half turn has them, and the right end's stalk loses the extra step that ran past the edge.

Page 8's redrawn chart, 865 x 549 pixels, was read the same way, in blue, red, green and yellow; the book's grid is
printed yellow and was fitted on its lines' low blue. Three patterns stand on it: an upright band, a red line winding
between blue and green steps, blue bars and yellow squares inside a red frame (33); a red zigzag band with yellow
squares along it, blue leaves and yellow dots (34); and a band of green and blue motifs with red and yellow steps
between two blue bars (35). The user asked for 33 and 35 also downscaled by two, their two-cell lines one cross wide,
as alternates: 33a and 35a. The book's inks lie up to a cell apart, its red and yellow partly printed over its green
and blue; ink by ink, its shapes match the redrawn chart's. The odd places were called out first and settled as
suggested, at the user's word. Pattern 33's first repeat has an extra red pair at its lower turn, (4, 25) and (5, 25),
where the book and the second repeat step corner to corner as at every other turn; it is now empty. The band repeats
every 36 rows, each half the other mirrored across the band with the blue steps green; both charts turn the red line a
row early at the bottom end, completing its last step, and start the top blue bar a row below the frame, and both are
kept. Pattern 33a is 33's even columns and rows: the red line's steps lie half a cell out of step with the rest, so it
sits half a cell up and meets the upper steps corner to corner, and the top bar starts at the top. The redrawn chart
draws pattern 34's band and leaves with half cells and its dots as pale outlines only, which would hardly show on
white, and the user left its rendition open. Its band is 7 crosses wide, the redrawn chart's whole and half cells,
with its tips three crosses flat, a two-cell notch inside each turn and the redrawn chart's yellow squares; each leaf
is three columns of four crosses, sheared a cell a column, nearer the book's leaves than the redrawn chart's slimmer
ones; each dot is a filled diamond 5 crosses across, a row further out than the redrawn chart's outlines, clear of the
leaves. Both charts hang the leaves over the troughs lower than the band's half turn would, clear of the dots above
them, and so does 34. The part of a dot that the redrawn chart sketches past the right end, which the book lacks, is
left out; both charts cut the left end halfway up an arm and the right end a cross short of a trough, and both are
kept. Both charts space pattern 35's six motifs 22, 21, 22, 22 and 22 columns apart, the book's drawing lying off its
grid at about 43.5 cells a pair; the last four are moved a column right, which spaces them evenly and leaves a cross
between the motifs and the bars' ends on both sides. Five cells that the redrawn chart blends blue and yellow, read as
green, (30, 3), (28, 5), (34, 7), (32, 9) and (76, 9), are blue as their copies are. Pattern 35a is 35's motif columns
and its rows in pairs, its bars a cross longer at both ends so that they still pass the motifs.

Page 9's redrawn chart, 850 x 534 pixels, was read the same way, in blue, red, green and yellow. Three patterns stand
on it: a floral band, red flowers on blue stems with green leaves above a blue scroll with red rosettes, over a cord
of blue and red links between blue bars (36); a strip ending in a point, two green diamonds in yellow fields and a red
cross on blue between red squares, inside borders of red and green arrows, the whole outlined (37); and a band of red
flowers and blue motifs with rows of green crosses, between two green bars (38). The book's inks lie up to half a cell
apart; ink by ink, its shapes match the redrawn chart's but where said. The odd places were called out first and
settled as suggested, at the user's word. The redrawn chart adds green the book does not have, and at the user's word
it is left out: the middle of every link of 36's cord and of one rosette in each pair, and the middles of 38's red
crosses, are empty. Pattern 36 repeats every 24 columns; its ends are as both charts have them, the left one cut a
column right of a flower's middle, its stem without the cells at (0, 9) and (0, 14) that the repeat has, the right one
two columns left of it. The redrawn chart draws 37's red squares beside the cross three rows deep where the book draws
them four, as the squares at both ends; they are now four. It also has red at (10, 5), (14, 5), (10, 65) and (14, 65),
beside the diamonds' end tips, where the book has yellow, and blends red and blue at the upper diamond's lower tip,
(12, 22), where the book has blue as at the other tips; both now follow the book, so that every diamond tip is one red
cell between white ones, and the strip's middle repeats every 42 rows, its borders every 8. Both charts draw a thin
line about the strip a cell clear of its crosses, down both sides and around the point, with a flat cell at its tip;
it is blue back stitch. The book draws the petals of 38's flowers with diagonal edges, which the redrawn chart gives
as half cells; these are left out, so that each petal is a chevron with straight sides, a point towards the flower's
blue middle and a notch in its outer end, a white cell clear of the next. Both charts draw the rows of green crosses
as thin lines across 2 x 2 cells; they are green back stitch, two diagonals each. The redrawn chart ends the bars a
cell short of the last green cross and motif, which the book's bars reach; they are a cell longer at the right. Both
charts start the band with a blue '>' two cells in from the bars' start, not a motif's cut-off end, and it is kept.

Page 10's redrawn chart, 850 x 534 pixels, was read the same way, in blue, red and green; the book's grid is brown on
this page and its inks darker. Three patterns stand on it: a lattice of red and blue rhombuses (39), a lattice of
small red rhombuses (40) and a runner of red stars and green sprigs between blue zigzag bars (41). The odd places were
called out first and settled as suggested, at the user's word. The user noted, and the book bears out, that 39's blue
rhombuses are checkerboards like its red ones; the redrawn chart fills the four cells two steps from each blue middle
along its row and column, 20 in all, and these are left out. The lattice's outer rows and columns close it and keep
their cells. The book fills one white dot of a red rhombus, at (28, 18), taken for spread ink. Pattern 40 is as drawn:
the book lacks blue at (8, 5) and (16, 17) and fills two red rhombuses' middles, at (28, 4) and (36, 4), taken for
print faults, as the repeat has them. Pattern 41 is in whole crosses, at the user's word. The book draws the bars'
teeth and the stars' petals with slanting edges, which the redrawn chart gives as half crosses; these are left out,
but for the bars' left ends, at (0, 2) and (1, 3) and at (0, 31) and (1, 32), made a whole tooth, and the side petals'
two inner half crosses, made whole so that all eight petals are alike, two slanting columns of four crosses. The
redrawn chart draws the first star a column right of and a row above the others, where the book has all four 38
columns apart at one height; it is moved to them. Both charts put the first two sprigs a column right of midway
between the stars; they are moved to midway, so that the motifs repeat every 38 columns. The sprigs are otherwise as
drawn.

Page 11's redrawn chart, 850 x 534 pixels, was read the same way, in blue, red, green and yellow; the book's plates
are out of register by up to a cell here, differently in each part of the page, and its thin green lines are back
stitch. Four patterns stand on it: a column of three octagons between green meanders (42), an upright strip of red and
blue diamonds and red flags between red zigzags (43), a band of three medallions (44) and a band of crossed red
zigzags and combs (45). The odd places were called out first and settled as suggested, at the user's word. In pattern
42 the redrawn chart gives each octagon's yellow rhombus one cell thick in its upper half, with a half cross at its
top point, and two in its lower, and its blue middle a step too wide; the book has an even band two cells wide, the
cells 6 and 7 steps from the octagon's middle, about a blue diamond of the cells up to 3 steps from it, a white ring
between, and these are taken. The user noted, and the book bears out, that the blue diamonds are framed in green back
stitch; they are, and so is each yellow rhombus's outer edge, which the book outlines in all three octagons, but for
its steps at the left and right points, which would run along the lattice's green crosses. The redrawn chart draws
neither. The straight lines down both sides, at x = 4 and 29, and the meanders between x = 0 and 2 and between 31 and
33 are back stitch, as both charts draw them, the canvas taking in the clear columns they run in. The yellow squares
at the octagons' corners are kept four rows deep, like the red ones, though the book prints their top rows faintly;
its blue smear at (26, 40) is taken for a print fault. Pattern 43 is in whole crosses, at the user's word: the book
draws its diamonds, flags and zigzags with slanting edges, which the redrawn chart gives as half crosses, 860 of them;
these are left out, so that shapes that touched stand a cell apart on a stair. The diamonds' slits are centred white
slots of whole cells, 2 wide and 3 deep in the red diamonds and 3 wide and 2 deep in the blue, where the redrawn
chart's are 3 cells wide in one row and 2 in the other in ten places. The gems at the top get a flat top row, at y =
0, rising a row above the flags as in the book, and the zigzags run a cross a row at 45 degrees, at x = 0, 1, 2, 1 and
their mirror images, their turning points falling on rows rather than between them. The green lattice of 2 x 2 boxes
joined at their corners, a ring of them about each four diamonds, is back stitch, as both charts draw it, the topmost
box closed where the redrawn chart draws half its top; the strip ends through the fourth four diamonds, as drawn. The
redrawn chart gives 44's middle medallion the outer ones' colours; the book, followed, prints it the other way: a red
frame and stem, a blue body, a yellow diamond about a blue middle cross at (33, 15), and blue flowers with red
middles. The dividers, green, blue and green on the left and blue, green and blue on the right, and the band's uneven
ends are as both charts have them. In pattern 45 the redrawn chart draws the red zigzags as slanting strokes that stop
two cells short of each other where they turn inwards; the book's meet. They are made two crosses wide at 45 degrees,
meeting in four red crosses on rows 8 and 17, their outer turning points a column further in, so that each motif stays
mirrored both ways. The redrawn chart's second comb has its last row a column left; (58, 22) is made white and
(60, 22) blue, as the first comb has it. The combs, a column wider in the book only because its blue plate is shifted,
are otherwise as drawn.

Page 12's redrawn chart, the book's last, 850 x 534 pixels, was read the same way, in blue and red. The book's red ink
is spread by about half a cell on this page, so that its red lines and edges read a cell wider than the redrawn
chart's throughout; these were read as drawn. Seven motifs stand on it in two rows, numbered by their top edges and
then from the left: a windmill (46), a medallion between small diamonds (47) and a hare (48) above, and an anchor
(49), a stork (50), a boar (51) and a fox (52) below, the anchor first because its rope's end rises highest. The odd
places were called out first and settled as suggested, at the user's word. The redrawn chart draws 47's medallion 21
rows high: its red diamond has three widest rows, its white middle of 2 x 2 stands half a row off the cells, and each
of the bars beside it is a row thicker than the book's. The book's medallion, taken, is 20 rows high, a diamond of 14
x 14 crosses about a white middle of 2 x 2 and bars 1, 2 and 1 rows thick, their pointed ends, drawn as half crosses,
ended square. The book prints it a row above the middle of the small diamonds beside it; it is centred between them,
so that its frame's top and bottom rows are level with the diamonds' outer tips and the pattern is mirrored both ways.
In the hare the redrawn chart leaves a gap of three cells in the front foot, (6, 16) to (8, 16), filled red as the
book has it. The thin lines are back stitch: the windmill's window bars in blue, two across at y = 8 and 9 from x = 11
to 13 and one upright between them at x = 12; the points of the anchor's flukes in blue, one stitch up from each tip's
outer corner, at x = 0 and 19 from y = 18 to 19, where the redrawn chart draws slivers; and the stork's legs and feet
in red, the raised leg along y = 22 from x = 2 to 9 and the standing leg down x = 11 from y = 22 to the foot's cross
at (10, 29), that foot's three toes as drawn. The raised foot's toes, which the redrawn chart draws as two chevrons
half a cell high, are made a cell high, hanging from the leg's end at (2, 22) and (3, 22). The stork's white eye at
(8, 2), which the book's print does not show, is kept; the fox and the boar are as drawn.

| Pattern | Canvas | Crosses | Mirrored | Notes |
|---|---|---|---|---|
| Risunki 1 | 65 x 40 | blue 493, red 57 | no | a corner of a key border along the top and down the left, red bars in the keys and a red square in the corner; the top arm repeats every 26 columns, and the left arm is the top turned about the corner's diagonal, cut after two keys, its lowest key as the redrawn chart has it, at the user's word; 10 threads |
| Risunki 2 | 97 x 18 | blue 1018, red 50 | no | a blue band between solid borders two rows deep, drawn in squares of 2 x 2 cells: white squares about two rows of red squares, 8 columns out of step, and a white square on rows 8 and 9 every 8 columns, as the book's page has them, at the user's word; repeats every 16 columns, mirrored about a line every 8, and the router copies its route along the repeat; 27 threads |
| Risunki 3 | 93 x 28 | blue 377, red 175, green 105 | no | red flowers above and below a winding blue stem in turn, every 24 columns, with green leaves, between two blue lines; the first repeat and the last upper leaf put in step, at the user's word, both ends as drawn; the router copies the red's and the green's route every 24 columns; 30 threads |
| Risunki 4 | 27 x 57 | red 532, blue 367, yellow 100 | no | an upright band between red lines: red and blue figures about a pinwheel of blue and yellow triangles, a unit every 26 rows, and between units a blue bar with yellow triangles above it and red below, or the other way round, in turn, so that the band repeats every 52 rows; mirrored left to right about x = 13 but for the pinwheel, whose blue and yellow trade places (40 crosses a side); cut through a unit at both ends; the router copies the blue's route every 26 rows and works some of the red's blocks as their mirror images; 37 threads |
| Risunki 5 | 43 x 39 | blue 333, red 124 | no | a corner of a key border along the bottom and up the left, red squares in the keys; the bottom arm repeats every 18 columns, and the left arm is the bottom turned about the corner's diagonal, ended by a closing bar; its top key, a row short on both charts, made like the others, at the user's word; 11 threads |
| Risunki 6 | 93 x 24 | blue 291, green 220, red 116 | no | a vine between two blue lines: a blue zigzag stem with red berries on green leaves above and below it in turn, every 16 columns; the first three repeats put in step, at the user's word, the left end as drawn; the router copies the blue's and the green's route every 16 columns; 32 threads |
| Risunki 7 | 170 x 20 | blue 450, green 398, red 337 | no | blue bellflowers with green caps hanging from a red stem that winds in arches and curls into loops, with green leaves, every 60 columns; the right bellflower's cap and a few cells corrected, and the middle and right bellflowers made like the left, at the user's word; repeats every 60 columns exactly, and the router copies its route along the repeat; 36 threads |
| Risunki 8 | 170 x 41 | green 1316, blue 1104, red 1021 | no | red roses with red buds, a blue pansy and a small blue flower among green leaves and stems, between two blue lines chequered on their inner sides; the roses repeat every 107 columns, the pansy is drawn once, and the two roses' leaves differ in 14 cells, as both charts draw them; the cells the redrawn chart misread corrected after the book, the pansy's at the user's word; the router works two blocks of the blue lines as the mirror images of the other line's; 50 threads |
| Risunki 9 | 170 x 20 | green 829, red 540, blue 399 | no | bunches of blue grapes under red arches, green vine leaves between the arches and small red curls at their feet, every 49 columns; the first leaf put in step and three grape crosses removed, at the user's word; repeats every 49 columns exactly, and the router copies its route along the repeat; 22 threads |
| Risunki 10 | 60 x 26 | blue 575, red 128 | no | blue sickles and hammers between blue and red zigzags, inside blue lines with blue and red fringes; repeats every 16 columns, the first unit's extra blue cross removed, at the user's word; the router copies its route along the repeat; 21 threads |
| Risunki 11 | 98 x 70 | red 743, blue 645, green 120 | no | a corner of a border along the top and down the right: blue sickles with red hammers in five medallions, mirrored in turn, with a red tulip and two blue crosses with red cherries between them, a square in the corner, red frame lines and blue triangles outside and a green and blue zigzag inside; the right arm is the top arm turned about the corner's diagonal, the top arm running on with the tulip and one more medallion; corrected where the medallions and crosses differ and at the frame's corner, at the user's word, the sprig in the inner corner as drawn; 88 threads |
| Risunki 12 | 103 x 62 | red 979, blue 858, green 161 | no | a corner of a border along the bottom and up the left: red arches about blue T-shapes and green bars, every 21 columns, a blue hammer and sickle in a red frame in the corner square, and a blue edge with green dashes outside; the upright half made the bottom half's mirror image about the corner's diagonal, at the user's word, the hammer and sickle as drawn; 94 threads |
| Risunki 13 | 77 x 22 | blue 304, red 182, green 174 | no | red flowers between blue bell-like shapes and green stems, every 34 columns, between blue edges with green zigzags that repeat every 10; the ends as drawn; the router copies routes along both repeats; 27 threads |
| Risunki 14 | 55 x 17 | red 182, green 114, blue 99 | no | red flowers with blue centres between green swirls, every 38 columns, each second flower and swirl the first's mirror image top to bottom, between blue dotted edges that repeat every 4; the flowers' extra crosses removed and a stem put in step, at the user's word; the router copies routes along the repeats; 23 threads |
| Risunki 15 | 153 x 17 | blue 764, red 612 | no | red stripes two crosses wide slanting down to the right every 4 columns, joined at the top and the bottom in turn, between blue borders of two lines with two rows of dots between them; the top lines lengthened by a column, at the user's word; repeats every 8 columns; the router works the bottom border as the top's mirror image; 4 threads |
| Risunki 16 | 151 x 25 | blue 952, red 600 | no | blue branches with red leaves and berries, every 24 columns, between blue lines, and under them a strip of red and blue pairs every 8; a red cross the book lacks removed from each repeat, at the user's word; repeats every 24 columns, and the router copies its route along the repeats; 86 threads |
| Risunki 17 | 152 x 29 | blue 1422, red 577 | no | a wide blue zigzag with red sprigs and blue stems in the triangles above and below it, turned upside down every 40 columns, so that it repeats every 80; the middle part, drawn turned over, turned back and a stray red cross removed, at the user's word; 26 blue curls in lines, 108 diagonal and 131 straight, of one shape pooled from the book's and repeating with the band, one the book leaves out added; 63 threads |
| Risunki 18 | 24 x 83 | blue 512, red 326 | no | an upright band between toothed blue edges: three red and blue diamonds 33 rows apart, and between them red squares in blue corners, blue hooks and a slanting red line, the lower ones the upper ones' mirror images; the top row and the upper hook's spur made like the bottom's, at the user's word; mirrored about row 41, and the router works the lower half's blocks as the upper half's mirror images, worked backwards; 37 threads |
| Risunki 19 | 78 x 60 | blue 726, red 523 | no | a corner of a border along the top and down the right: a winding double blue line with red flowers and blue curls on either side, the top arm's two repeats 30 columns apart, a flower with blue curls in the corner and others down the right arm, drawn freely; the second repeat's extra blue crosses removed, at the user's word; 54 threads |
| Risunki 20 | 17 x 75 | red 400, blue 318 | no | an upright band of red eight-pointed stars with blue centres and blue diamonds with red centres, in turn, between blue keys; repeats every 28 rows and is mirrored both ways, and the router copies its route along the repeat; 29 threads |
| Risunki 21 | 25 x 25 | red 240, blue 150 | no | a square cut from a lattice of blue diagonal bars that cross every 16 cells, with red flowers with white centres between them, repeating 8 cells right and 8 down; the extra blue crosses at the top right removed and the bottom left corner's red hook added, at the user's word; the router copies the red's routes along the lattice and works the blue's lower blocks as the upper ones' mirror images about the middle row; 29 threads |
| Risunki 22 | 77 x 11 | blue 318, yellow 232, red 143 | no | a blue frame about red H shapes with blue centres between yellow figures, and small yellow diamonds with red centres between them, every 18 columns; repeats every 18 columns and is mirrored both ways, and the router copies its route along the repeat; 27 threads |
| Risunki 23 | 41 x 41 | red 780 | no | a corner of a red border along the top and down the left, white curls every 9 cells running along both arms and round the corner, the left arm the top one given a quarter turn; turned square from the book's corner as the redrawn chart has it; the third curl's white cell made red and the top arm cut to the left arm's length, at the user's word; 2 threads |
| Risunki 24 | 42 x 42 | green 812 | no | a corner of a green border along the top and down the right, white curls every 13 cells running along both arms and round the corner, the right arm the top one given a quarter turn; turned square from the book's corner as the redrawn chart has it; the right arm cut to the top arm's length, and a row of green added outside each arm so that the curls have 3 cells of green on both sides, at the user's word; 2 threads |
| Risunki 25 | 23 x 79 | red 512, blue 350 | no | an upright band between blue lines: red keys in mirrored pairs with small blue squares and dots between them; repeats every 20 rows and is mirrored left to right, and the router copies its route along the repeat; 43 threads |
| Risunki 26 | 39 x 39 | blue 326, red 121 | no | a corner of a blue key border along the top and down the left between blue lines, red squares in the keys and a red square in the corner key; the top arm repeats every 18 columns, and the left arm is the top turned about the corner's diagonal; the arms' last legs closed, the corner key's doubled walls made single, its red square grown to 3 x 3 and the inner line moved a cell closer, at the user's word; mirrored about its diagonal, and the router copies 3 blocks' routes across it; 11 threads |
| Risunki 27 | 41 x 41 | blue 350, red 116 | no | a corner along the top and down the right: a blue comb edge outside, and inside it red and blue four-petalled flowers in turn, every 8 cells, the red ones with blue centres and the blue ones with red, a red one in the corner; the flowers moved a column inwards, 2 cells off both combs, which puts the corner flower on the diagonal, at the user's word; mirrored about its diagonal, and the router copies 18 blocks' routes across it; 18 threads |
| Risunki 28 | 42 x 43 | blue 248 | no | a corner of a chain along the top and down the left: long links with slanting ends between two lines, a link every 19 cells, and a slanting link at the corner; blue as the book prints it, where the redrawn chart has it green, and the left arm cut to end at the same point of a link as the top arm, at the user's word; the left arm's links lie a cell further from the corner than the top arm's, which the corner link's slant forces; 1 thread |
| Risunki 29 | 41 x 41 | blue 280 | no | a corner of a blue meander along the top and down the right: square spirals, the line turning back at an X between two hooked spirals, and a large spiral in the corner; the X comes a spiral further from the corner on the top arm than on the right one, as the book has it; mirrored back about the corner's diagonal to the book's hand and the right arm cut to the top arm's length, at the user's word; 5 threads |
| Risunki 30 | 43 x 43 | blue 325, red 225 | no | a corner inside a blue frame along the left and the bottom: a bouquet about a stem on the corner's diagonal, red buds with blue tendrils at the top, a red leaf at the right, blue buds with red sepals at the left and the bottom, red sprigs across the stem and blue grapes in the corner; back stitch in 16 lines, 44 diagonal steps and 22 straight: 4 red spirals on the sepals, 4 blue antennae on the blue buds, two blue double spirals at the stem's top fork and two blue spirals at its lower fork, whole-cell versions of the book's thin curls, in pairs mirrored about the diagonal, the lower fork's two lengthened with a straight last step, at the user's word; the red is mirrored about the diagonal, and the router copies 12 blocks' routes across it; 31 threads |
| Risunki 31 | 77 x 41 | blue 813, red 582 | no | a block cut from an all-over pattern: blue diamonds of four triangles with hooked inner lines, red square frames with blue centres, and red stepped frames about small blue diamonds, repeating 13 cells left and 13 down, and 15 right and 15 down; two stray blue crosses removed and a pale cell made white, at the user's word; its left edge and top right cell trimmed off the repeat as both charts have them; the router copies no routes across it; 66 threads |
| Risunki 32 | 159 x 19 | red 710, blue 434 | no | a band of red eight-pointed stars with blue centres, in turn above and below a winding blue chain that arches over and under them, each star with a small red sprig at either side on a back-stitch stalk of 2 diagonal steps, 12 stalks; whole-cross petals where the book has half crosses, as the redrawn chart draws them, at the user's word; repeats every 56 columns, the lower stars the upper ones turned over; the middle lower star's right sprig moved a column in and the right end's stalk cut at the edge, at the user's word; both ends cut through the outer sprigs alike; the router copies 148 blocks' routes along the repeat and its half turn; 66 threads |
| Risunki 33 | 20 x 80 | red 480, blue 182, green 96, yellow 80 | no | an upright band: a red line winding between two red bars, blue and green steps on either side of it, and blue bars beside yellow squares; repeats every 36 rows, each half the other mirrored across the band with the blue steps green; the first repeat's extra red pair at the lower turn removed, at the user's word; the red line's early turn at the bottom end and the top bar's start a row down kept, as both charts have them; the router copies 19 blocks' routes along the repeat and the green steps' half turn; 26 threads |
| Risunki 33a | 10 x 40 | red 120, blue 46, green 24, yellow 20 | no | pattern 33 downscaled by two, its lines one cross wide, an alternate at the user's word: its even columns and rows, the red line half a cell up so that it meets the upper steps corner to corner; repeats every 18 rows; the router copies 14 blocks' routes along the repeat and the green steps' half turn; 18 threads |
| Risunki 34 | 133 x 23 | red 734, yellow 287, blue 228 | no | a red zigzag band with yellow squares along it, a pair of blue leaves and a yellow dot under each peak and over each trough; in whole crosses where the book sketches the idea, at the user's word: the band 7 crosses wide with flat tips and a notch inside each turn, the leaves three columns of four crosses, the dots filled diamonds 5 across; repeats every 28 columns, the leaves over the troughs lower than the band's half turn puts them, as both charts have them; no dot past the right end; the router copies 21 blocks' routes along the repeat; 30 threads |
| Risunki 35 | 132 x 14 | blue 840, green 312, red 144, yellow 144 | no | a band between two blue bars: green motifs with two red steps in turn with blue motifs with two yellow steps; motifs 3 to 6 moved a column right to an even 22-column spacing and five blended cells made blue, at the user's word; repeats every 44 columns; the router copies 12 blocks' routes along the repeat and the motifs' half turns; 16 threads |
| Risunki 35a | 67 x 7 | blue 212, green 78, red 36, yellow 36 | no | pattern 35 downscaled by two, its bars one cross high, an alternate at the user's word: the bars a cross longer at both ends, to pass the motifs; repeats every 22 columns; the router copies 12 blocks' routes along the repeat and the motifs' half turns; 10 threads |
| Risunki 36 | 118 x 23 | blue 643, red 583, green 130 | no | a floral band: red flowers on blue stems and green leaves, above a blue scroll with red rosettes and small red flowers, over a cord of blue and red links between two blue bars; repeats every 24 columns, the cord every 8; the redrawn chart's green in the links' middles and one rosette's in each pair left out, at the user's word; both ends as both charts have them; the router copies 52 blocks' routes along the cord, the leaves' repeat and the bars; 66 threads |
| Risunki 37 | 25 x 81 | blue 725, red 289, green 244, yellow 168 | left to right | a strip ending in a point: two green diamonds in yellow fields between red squares and a red cross on blue, inside blue borders with red and green arrows; repeats every 42 rows, the borders every 8; the squares beside the cross made four rows deep, the red beside the diamonds' end tips made yellow and a blended tip blue, after the book, at the user's word; outlined in blue back stitch a cell clear of the crosses, 139 straight steps and 24 diagonal; the router copies 29 blocks' routes along the yellow's repeat and half turn and across the strip; 69 threads |
| Risunki 38 | 117 x 19 | red 296, green 234, blue 188 | top to bottom | a band between two green bars: red flowers of four chevron petals about a blue middle, in turn with blue motifs about red crosses, and green crosses between them above and below; repeats every 28 columns; the flowers in whole crosses, the book's diagonal edges left out, and the green crosses in green back stitch, two diagonals across 2 x 2 cells each, 208 steps; the red crosses' green middles left out and the bars a cross longer at the right, after the book, at the user's word; the blue '>' at the left end kept as both charts draw it; the router copies 31 blocks' routes along the repeat, from the upper green crosses to the lower and along the bars; 59 threads |
| Risunki 39 | 49 x 25 | blue 358, red 128 | both ways | a blue diagonal lattice about red rhombuses drawn as checkerboards, with blue checkerboard rhombuses between them; repeats every 12 cells both ways, the outer rows and columns closing the lattice; the blue rhombuses made checkerboards like the red, as the book has them where the redrawn chart fills four more cells in each, at the user's word; the router copies 67 blocks' routes along the red's repeat and across the half turn; 20 threads |
| Risunki 40 | 49 x 25 | blue 324, red 216 | both ways | small red rhombuses with white middles in a lattice of blue diagonal lines; repeats every 8 cells both ways; as drawn, the book's two missing blue crosses and two filled middles taken for print faults; the router copies 94 blocks' routes along the repeat and across the half turn; 29 threads |
| Risunki 41 | 131 x 33 | blue 654, green 411, red 256 | no | a runner between two blue zigzag bars: red stars of eight petals and green sprigs in turn; the motifs repeat every 38 columns, the bars every 4; in whole crosses, at the user's word: the half crosses left out, but for the bars' first tooth and the stars' inner petal ends, made whole so that every petal is alike; the first star moved a column left and a row down and the first two sprigs a column left, to repeat with the others, at the user's word; the router copies 30 blocks' routes along the motifs' repeat and half turn; 21 threads |
| Risunki 42 | 33 x 91 | green 540, blue 363, yellow 300, red 216 | no | a column of three octagons in a green lattice, each about a blue diamond in a yellow rhombus, with red and yellow squares in its compartments and blue corners, between green straight lines and meanders; repeats every 30 rows, each octagon turned half round about its middle, the lines mirrored left to right; the yellow rhombuses made an even two cells wide and the blue diamonds a step smaller, after the book, at the user's word; framed in green back stitch about the blue diamonds and outside the yellow rhombuses, at the user's word, and the side lines as drawn, 802 straight steps; the router copies 49 blocks' routes along the repeat and half turn; 72 threads |
| Risunki 43 | 34 x 89 | red 632, blue 406 | left to right | an upright strip: groups of four diamonds, red above and below and blue at the sides, all slotted, between blue diamonds and red flags, inside red zigzags; repeats every 24 rows; in whole crosses, at the user's word: the half crosses left out, the slots centred, the gems' flat tops added and the zigzags a cross a row; a green back stitch lattice of 2 x 2 boxes joined at their corners, a ring of them about each four diamonds, 676 straight steps, its green in the palette for that alone; the router copies 95 blocks' routes along the repeat; 56 threads |
| Risunki 44 | 69 x 31 | blue 492, red 390, green 186, yellow 26 | top to bottom | a band of three medallions between upright blue and green bars, each a stepped diamond with flowers above and below; the outer two blue, red and blue about a yellow middle, the middle one red, blue and yellow about a blue middle, as the book has it where the redrawn chart copies the outer ones, at the user's word; the router copies 32 blocks' routes along the bars and across the half turn; 40 threads |
| Risunki 45 | 65 x 26 | blue 552, yellow 352, red 280, green 130 | no | a band between two green checkerboard borders: blue motifs crossed by red zigzags in yellow fields, in turn with blue and red combs; repeats every 33 columns, the borders every 2; the zigzags in whole crosses, meeting where they turn inwards as the book has them, and the second comb's last row put in step, at the user's word; the router copies 11 blocks' routes along the repeat, the borders and the yellow's half turn; 20 threads |
| Risunki 46 | 26 x 17 | blue 110, red 36 | no | a windmill: a red tower among blue sails on a blue mound; the window's bars in blue back stitch, 5 straight steps; 5 threads |
| Risunki 47 | 70 x 20 | blue 224, red 152 | both ways | a stepped blue medallion about a red diamond with a white middle, blue bars on either side, red tabs above and below them and two small blue diamonds with red middles at each end; the medallion 20 rows high with its bars 1, 2 and 1 rows thick, after the book, and centred between the small diamonds, at the user's word; the router copies 19 blocks' routes from the upper small diamonds to the lower and across the half turn; 14 threads |
| Risunki 48 | 41 x 22 | red 194, blue 146 | no | a hare leaping to the left over blue grass, shaded in blue; the gap in its front foot filled, as the book has it, at the user's word; 8 threads |
| Risunki 49 | 19 x 34 | blue 123, red 51 | no | a blue anchor with a red rope wound about it; the flukes' points in blue back stitch, 2 straight steps; 3 threads |
| Risunki 50 | 19 x 32 | red 112, blue 18 | no | a red stork standing on one leg on a red line, its cap and wing feathers blue; the legs and feet in red back stitch, 15 straight steps and 7 diagonal, the raised foot's toes made a cell high, at the user's word; 7 threads |
| Risunki 51 | 37 x 25 | red 344, blue 169 | no | a boar walking to the left over blue ground, its bristles and shading blue; as drawn; 12 threads |
| Risunki 52 | 42 x 23 | red 232, blue 127 | no | a fox walking to the left over blue ground, shaded in blue; as drawn; 7 threads |

## Shaposhnikov

Patterns from a Moscow album of 1899, "Альбомъ азбуки и узоровъ для вышиванія по канвѣ" (Album of the alphabet and of
patterns for embroidery on canvas), in the spelling of before 1918, named Shaposhnikov at the user's word, after the
publisher on its cover, and numbered in chart order from its first page inside; the cover has no chart. As for the
other books, the user sends each page twice, the book's page and a redrawn chart of it; the cells are read off the
redrawn chart and checked against the book's page. Red is DMC 321 and black DMC 310, as for the other books. A page of
letters is one pattern, keeping the page's layout, with a region for each letter, named after it, and for each motif
beside the letters (SPEC amendment 28), so that each is routed on its own.

Page 1's redrawn chart, 850 x 600 pixels, is drawn 5 pixels a cell, red on white. Each cell was read as red where the
red of its middle 2 x 2 pixels exceeds their green by more than 60; none is in doubt, the excess being 30 or less or
80 or more. The book's page, 970 x 683 pixels, was then read between its own grid lines, found where the page darkens
along each row and column, about 5.6 pixels apart but uneven, and the two readings compared. They disagree in 19
cells. Ten are faint in the book's page, its red there reading 59 to 76 where a white cell between two red ones reads
up to 76 and a lone red cell 67 or more, and were kept as the redrawn chart has them, but for one in the Ж (below).
The other nine are the redrawn chart's slips, called out first and put right as the book has them, at the user's word;
in the pattern's own coordinates, from 0 at the top left of its 162 x 114 cells, the redrawn chart's less 4 each way:
the О's crosses (125, 30) and (128, 49), which the book does not have, are white; the К's (37, 40), the Т's (52, 63)
and (48, 66), which make the Т mirrored, and the Щ's tail, (52, 112) to (54, 112) and (51, 113), which the redrawn
chart leaves short, are red. Of the two crosses that keep the Ж from being mirrored, the lower left one, (128, 10),
faint in the book's page, is white at the user's word; the upper right one, (134, 7), and the other letters are as
drawn. The page has 28 letters in four lines, А to З, И to П, Р to Ц and Ч, Щ, Ѣ, Э, Ю, Я; it lacks Й, Ш, Ъ, Ы, Ь, І,
Ѳ and Ѵ. The regions were made as `split-regions --gap 1` makes them, each taking the crosses with at most one empty
cell between them and the empty cells they close in, except that В and Г, a single empty column apart, came as one and
were split at that column. Routed letter by letter, the page takes 186 threads at a cost of 10028 as the test counts
it; routed whole, without its regions, it would take 184 at 10035, three of them running from one letter to another.
Each letter routed on its own, the router finds its mirror image where it has one: twelve letters have blocks worked
as the mirror image of others, В, И, Э and Ю top to bottom and the rest left to right, and the Н's half turn copies
seven blocks' routes; on the page as a whole none is found.

Page 2's redrawn chart, 850 x 590 pixels, is drawn 5 pixels a cell in red and black on white, its last rows taken by
the redrawer's address. Each cell was read by the mean of its middle 2 x 2 pixels: white where every channel is above
200, red where red exceeds green by more than 70, black where every channel is under 90; none is in doubt. The book's
page, 970 x 683 pixels, its black ink brownish, was read between its own grid lines, found along strips of the page
without ink: white where its darkness, 255 less the mean of the channels, is under 70, else red where its red exceeds
its green by more than 0.45 of its darkness, else black. It is the redrawn chart moved down a row. The two readings
disagree in five cells only, each faint in the book's page, its darkness 72 to 77 where white reads up to 77 and ink
84 or more, and kept white as the redrawn chart has them; red is never read as black, nor black as red. The page has
29 letters in three lines, А to К, Л to У and Ф, Х, Ц, Ч, Ш, Ѣ, Э, Ю, Я, and five crowns below them; it lacks Й, Щ, Ъ,
Ы, Ь, Ѳ and Ѵ. Lines 1 and 3 are red with a black stripe down each stem, line 2 black with a red one, and the crowns
red with black details. Н is drawn the old way, its bar slanting like a Latin N's, У as the old оу with a loop below,
and Я as the small yus, Ѧ. The letters mirrored by their shape, Ж, І, П, Т, Ф, Х, Ш and Я, and Ц but for its tail, are
mirrored exactly, colours and all, and so is each crown; every stripe is closed in by the other colour. Two places
were called out first, both the book's own, and kept as drawn at the user's word; in the pattern's coordinates, from 0
at the top left of its 162 x 110 cells, the redrawn chart's less 4 each way: the С's lower curl, the О's but a cross
short at (107, 49), its stem a row longer; and the У's loop, its right side a row longer than its left, which leaves a
cross open at (148, 54) between its bottom bar and that side. The regions, one for each letter and one for each crown,
Crown 1 to Crown 5 from the left, were made as `split-regions --gap 1` makes them, all 34 shapes coming apart without
help. Routed region by region, the page takes 193 threads at a cost of 9849 as the test counts it, black 3824 and red
6025; routed whole, 193 threads at 9862, none of them running from one region to another. Each region taking its black
and then its red, the thread changes colour 67 times, where the page routed whole changes once. The router copies
routes by symmetry within 16 of the regions, crowns 1 to 3 among them.

Page 3's redrawn chart, 830 x 600 pixels, is drawn 5 pixels a cell in red and black on white and was read as page 2's
was; none of its cells is in doubt. The book's page, 970 x 683 pixels, was read between its own grid lines, found
along strips of the page without ink as on page 2; it is the redrawn chart moved two columns right. As the user
observed, this book prints its grid and its black from one plate, so that its black always stands on the grid, and its
red from another: here the red stands about a fifth of a cell up and a tenth of a cell left of the grid and spills
into the white cells above and to the left of a red stroke. The book's page was therefore read a little up and left of
each cell's middle, and a cell taken as red where its darkness is 100 or more. Its letters are 28 Gothic capitals in
four lines, А to З, И to П, Р to Ч and Ш, Ѣ, Э, Ю, Я, each red with a black shading stripe, stepped on its left,
beside its main stem; it lacks Й, Щ, Ъ, Ы, Ь, І, Ѳ and Ѵ. The odd places were called out first and all lie in the
redrawn chart. Five letters stand elsewhere than in the book: the М a column left of the book's, the У, the Ш and the
Ѣ a row higher and the Э a row higher and a column left, where the book stands each line's letters on one baseline and
the М evenly between the Л and the Н; in Р, С and Т the red stands a row higher against the black than the book's,
which leaves the feet of the Т a row above its line and its stripe running a row past its stem; and the top of the Ю
stands a row higher, which makes the letter a row taller. These are as the book has them, at the user's word, the Т as
the user's observation that the black stands on the grid has it. So are a few single cells, in the pattern's
coordinates, from 0 at the top left of its 158 x 113 cells, the redrawn chart's less 4 each way once the letters are
placed: the А's two black steps, (5, 8) and (5, 12); the Ж's black tooth (128, 6) and red cross (136, 8), which mirror
its right side; the Р's red curl (1, 65), its lower black tooth at (4–5, 74) for (4, 73), and the feet of the Р's and
the С's stripes, (7, 76) and (26, 76); and in the Ю, (100, 95) white and (111, 96) red. Four red crosses that the book
seems to have, in the Е (116, 8), the З (155, 10), the П (153, 47) and the Т (56, 77), are as redrawn, the first three
at the user's word and the Т's like the П's, as are 26 cells where the book's red partly fills a white cell beside a
stroke, and the Ф's (90, 75), faint in the book, is red as redrawn. The regions, one for each letter, were made as
`split-regions --gap 1` makes them, all 28 shapes coming apart without help. Routed letter by letter, the page takes
151 threads at a cost of 9137 as the test counts it, black 1731 and red 7406, the thread changing colour 55 times;
routed whole, 146 threads at 9133, three of them running from one letter to another. The router copies routes by
symmetry within the Ж, the Ф and the Я.

Page 4's redrawn chart, 850 x 590 pixels, is drawn 5 pixels a cell, red crosses and black back stitch on white, its
last rows taken by the redrawer's caption. A cell was read as red where at least 9 of its middle 4 x 4 pixels have
their red above 110 and exceeding their green by more than 60. A back stitch was read along each cell edge and each
cell diagonal where at least 3 of the 4 pixels between its ends are dark, their luminance under 100 and their red
exceeding their green by less than 45, so that the deep red grid lines of a red cell do not count; inside the pattern
21 segments have 2 dark pixels, 18 of them a grid line beside red or the end of another stroke, and 3 the curl tips
below. The page holds the first half of an alphabet of large Latin capitals, A to G in the top line and H, J, K, L, M,
N in the bottom line, with no I beside the J, red with black vines winding round their stems and ending in curls, and
between those lines the start of a small Cyrillic alphabet, а to і, red alone. The regions are named after the
letters, the small Cyrillic ones in lower case, so that А, В and Е are not taken for A, B and E. The back stitch is
black, DMC 310, and red comes first in the palette, so that each letter's back stitch is worked after the crosses it
borders. The book's page, 970 x 683 pixels, is the redrawn chart moved a column right and a row down; its black stands
on its grid, as the user observed of this book, and its red about a fifth of a cell up and a tenth of a cell right of
it. Read so, the book's red and the redrawn chart's disagree in 12 cells, three of them called out below and the rest
white in both, the book's red spilling into them; the book's back stitch and the redrawn chart's agree but for the
four stitches below. The odd places were called out first; in the pattern's coordinates, from 0 at the top left of its
162 x 110 cells, the redrawn chart's less 4 each way: where a red stem meets a vine, the book runs the red up to the
vine's diagonal, so that 244 cells in all 13 large letters are half red; with no half crosses to use, they are white
as redrawn. The D's (87, 30), red in the book as the same cell of the B and of the E is in both, and the G's (154, 7),
beside its stem's red (155, 7), are red; the б's (23, 52), red in the book alone, which would close the fork at the
top of its stem that the в, г and е have, is white as redrawn. The stitch (142, 28)-(143, 29), which the redrawn chart
leaves out of the third of the four repeats of the G's left vine, is added; and three curl tips shorter than a cell,
in the B, the J and the H, are each a whole stitch into the middle of its loop, (45, 37)-(44, 37), (29, 109)-(30, 109)
and (12, 96)-(11, 97), as the B's other two curls of that shape end. All are at the user's word, and so are the
regions' names. The back stitch has 1466 diagonal steps and 826 straight. The regions were made as
`split-regions --gap 1` makes them, all 23 shapes coming apart without help and no back stitch lying between two of
them. Routed letter by letter, the page takes 219 threads at a cost of 13286 as the test counts it, red 7427 and black
5859, the thread changing colour 27 times; routed whole, 224 threads at 13246, one of them running from one letter to
another. The router copies routes by symmetry within nine letters, the A, H, K and M and the а, б, ж, и and і.

Page 5's redrawn chart, 850 x 605 pixels, is drawn as page 4's, and its red was read the same way; none of its cells
is in doubt. Its black lines are about 3 pixels wide, so each cell edge and each cell diagonal was judged by its two
halves instead: by the share of the points along its middle line, from 0.12 to 0.44 of its length and from 0.56 to
0.88, interpolated between pixels, that are dark, their luminance under 110 and their red exceeding their green by
less than 45, or under 65 and by less than 70, where a black line's end blends into red. A back stitch was read where
both halves are at least three quarters dark. The page holds the rest of the large Latin capitals, O to U in the top
line and V, X, Y, Z in the bottom line, with no W, as page 4 has no I, and between those lines the small Cyrillic
letters к to т, with у and ф left of the V and х and ц right of the Z, red alone. The regions are named as page 4's.
The book's page, 970 x 683 pixels, is the redrawn chart moved a column left; its black stands on its grid and its red
about a fifth of a cell right of it. Read so, the book's red and the redrawn chart's disagree in 4 cells, faint in the
book's page and red as redrawn; where a red stem meets a vine the book again runs the red up to the vine's diagonal,
174 cells half red, white as redrawn, as on page 4. In the pattern's coordinates, from 0 at the top left of its 162 x
113 cells, the redrawn chart's less 4 each way, one stitch read along the bottom edge of a red cross below the X, (57,
108)-(58, 108), is the red's dark edge and is left out. The book's back stitch and the redrawn chart's agree but for
the curls' ends and three joins. The odd places were called out first and settled as suggested, but for the joins, at
the user's word. The redrawn chart stops 20 spiral tails halfway into their loops, with half a diagonal and sometimes
a hook, where the book draws a whole diagonal; each is that whole diagonal. Of the 122 small curls, diamonds of three
sides, 85 end in a whole stroke from the loose end of the open side to the middle, 25 in a hook of half a cell and 12
in a dot, where the book draws all of them alike; the 37 hooks and dots are each that whole stroke, as page 4's curl
tips are, so that the O's left curls now match its right ones. Where a ribbon ends at a stem, at (40, 17) in the P,
(51, 5) in the Q and (86, 17) in the R, the redrawn chart fills the cell black and the book draws two diagonals
crossing, a badly drawn join, as the user judged it; a cell takes one diagonal back stitch, and the one running down
to the right, which closes the join without leaving a line's end, is kept. The back stitch has 1227 diagonal steps and
738 straight. The regions were made as `split-regions --gap 1` makes them, all 24 shapes coming apart without help and
no back stitch lying between two of them, in the order it finds them, which puts the ц before the х. Routed letter by
letter, the page takes 204 threads at a cost of 11696 as the test counts it, red 6724 and black 4972, the thread
changing colour 22 times; routed whole, 199 threads at 11694, one of them running from one letter to another. The
router copies routes by symmetry within thirteen letters, the O, T, V, X and Y and the м, н, о, с, т, ф, х and ц.

Page 6's redrawn chart, 845 x 600 pixels, is drawn 5 pixels a cell in red, black and yellow on white, its last rows
taken by the redrawer's caption. A cell was read by the mean of its middle 2 x 2 pixels: white where all three
channels are above 200, yellow where red is above 180, green above 150 and blue under 110, red where red is above 110
and exceeds green by more than 70, and black where all three are under 90; none was in doubt, and the page has no back
stitch. It holds large Cyrillic capitals in three lines, А to З, then Ч, Щ, Ы, Ъ, Ѣ, Э, Ю, Я and a full stop, a red
square of 4 x 4, then И, І, К, Л, М, Н, О, red, the letters of the first and third lines with one or two yellow
flowers each on black sprigs, and below them small block capitals, а to м without й, of red blocks of 2 x 2 joined by
black crosses. The regions are named after the letters, the small ones in lower case as on pages 4 and 5, and the full
stop has a region of its own. The book prints the flowers' yellow as grey hatching, which the user read as yellow
crosses, as the redrawn chart has them; the palette is red, DMC 321, black, DMC 310, and yellow, DMC 743 Yellow –
Medium, at the user's word. The book's page, 970 x 683 pixels, stands on the redrawn chart's cells, its red about a
fifth of a cell up and left of its grid, so that 212 cells beside red are pink in the book; they are white as redrawn.
Read so, the book's crosses and the redrawn chart's agree but for the six cells below; each of the 20 flowers is a
pinwheel of 16 yellow crosses about a red one, in two mirror images. The odd places were called out first and settled
as suggested, at the user's word; in the pattern's coordinates, from 0 at the top left of its 161 x 112 cells, the
redrawn chart's less 4 each way: the book draws the inner stroke of the И's and the І's top curl two cells wide, where
the redrawn chart draws it one cell wide, and (6, 67), (6, 68), (30, 67) and (30, 68) are red, as the book has them.
The М's right flower has a 17th yellow cell, (107, 75), and the small в a black cross at a stem's joint, (27, 100),
that the book and the other flowers and joints lack; both are empty. The small з's two waist marks of 3 red crosses,
where every other block has 4, are as both charts have them, and the redrawer's mark at the top edge is left out. The
regions were made as `split-regions --gap 1` makes them, all 36 shapes coming apart without help. Routed letter by
letter, the page takes 213 threads at a cost of 11059 as the test counts it, red 7577, black 2663 and yellow 819, the
thread changing colour 68 times; routed whole, 205 threads at 11041, three of them running from one letter to another.
The router copies routes by symmetry within seventeen letters, the Ж, Щ, Ѣ, Ю, И, М, Н and О and the а, в, г, д, е, ж,
з, и and л.

Page 7's redrawn chart, 845 x 580 pixels, the last of the four pages of mixed styles, was read as page 6's, in red,
black and yellow; none of its cells was in doubt, and it has no back stitch. It holds the rest of page 6's large
Cyrillic capitals with flowers, П to Х and then Ц, Ч, Щ, Э, Ю, Я, with no Ш, the small block capitals н to ш, and on
the bottom line the digits 1 to 5, the small block capitals ѣ, э, ю and я and the digits 6 to 0, the digits black and
edged with red down their left sides. The regions are named as page 6's, each digit by its numeral, and the palette is
page 6's. The book's page, 970 x 683 pixels, is the redrawn chart moved a column right and a row down, its red in
register this time; read so, the book's crosses and the redrawn chart's agree but for the three cells below, and 12
black cells that the book's red overlaps are black, as redrawn. The odd places were called out first and settled as
suggested, at the user's word; in the pattern's coordinates, from 0 at the top left of its 161 x 108 cells, the
redrawn chart's less 4 each way: the redrawn chart gives the Э's flower 14 yellow crosses, where the book has the
pinwheel of 16 that the other 17 flowers have, and (96, 46) and (97, 46) are yellow. It also starts the small я's top
bar a cross to the right of the corner of the red block below it, where the book has a black cross, as at every
block's corners, and (99, 95) is black. The redrawer's mark at the top edge is left out. The regions were made as
`split-regions --gap 1` makes them, all 39 shapes coming apart without help. Routed letter by letter, the page takes
221 threads at a cost of 10612 as the test counts it, red 6425, black 3450 and yellow 737, the thread changing colour
90 times; routed whole, 215 threads at 10604, eight of them running from one letter or digit to another. The router
copies routes by symmetry within 23 regions: the П, Т, Ф, Ц, Щ and Ю, the н, о, п, р, с, т, ф, ц, ш, э, ю and я, and
the 3, 6, 8, 9 and 0.

Page 8's redrawn chart, 850 x 600 pixels, was read as page 6's, in red, black and yellow. It starts the large Cyrillic
capitals afresh, А to Д and Е to К in two lines, red, each stem crowned with a black flower and girt with a black
ring, and under them stand three crowns: the first with black crosses and a black band, the middle one with a yellow
band, the last with black squares. Each letter and each crown is a region, the crowns named Crown 1 to Crown 3 as page
2's, and the palette is page 6's with yellow before black, so that the back stitch comes after the yellow crosses it
borders. The book's page, 970 x 683 pixels, is the redrawn chart moved a column right and a row down. The book draws
the middle crown's band in thin black lines: the redrawn chart gives it as 26 yellow crosses in the cells the book
marks with an X, with a pale glow in the cells between them, which the book leaves blank and which are left empty. The
user pointed out what the redrawn chart leaves out of the band, a cross of straight lines in its middle and more back
stitch at its two ends: the outline of a cross of five cells and, at each end, that of a stepped piece of four, mirror
images of each other, 32 straight steps of black back stitch along the grid lines, the cells inside them empty as in
the book. The odd places were then called out and settled at the user's word; in the pattern's coordinates, from 0 at
the top left of its 162 x 114 cells, the redrawn chart's less 4 each way: the book gives the Б's bowl two red crosses
more, (49, 32) and (48, 33), as the В's bowl has them, and the Д's left foot one more, (126, 37), the mirror image of
one in its right foot, and they are red. It leaves two cells of the Е's black ring white, (11, 69) and (10, 70), where
every other ring is the same on both sides of its stem, and they are black, as redrawn. The curl under the З is the
З's, and the middle crown, which ends in a single cross that touches it, is moved down two rows, so that all 13 shapes
come apart without help when the regions are made as `split-regions --gap 1` makes them; the crown's top cross is at
(80, 92) and its band's middle cross outlines (80, 105), (79, 106) to (81, 106) and (80, 107). The redrawer's centre
marks are left out. Routed letter by letter, the page takes 111 threads at a cost of 9259 as the test counts it, red
6976, black 2208 and yellow 75, the thread changing colour 26 times; routed whole, 115 threads at 9289, one of them
running from one region to another. The router copies routes by symmetry within 10 regions: the А, Б, В, Г, Е, Ж and И
and the three crowns.

Page 9's redrawn chart, 820 x 595 pixels, was read as page 6's, in red, black and yellow. It goes on with page 8's
capitals, Л to П and Р to Ф in two lines, red, each stem crowned with a black flower and girt with a black ring, and
under them stand three crowns again: the first drawn in single red crosses, the middle one with black crosses, the
last with black clubs, the first and last with a band of net. Each letter and each crown is a region, the crowns named
Crown 1 to Crown 3, and the palette is page 6's. The book's page, 970 x 683 pixels, is the redrawn chart moved two
columns right and a row down. The book draws the two nets in thin black lines, an X in every other cell: the redrawn
chart gives them as yellow crosses in those cells, with a pale glow in some of the cells between them, which the book
leaves blank and which are left empty, as on page 8. No back stitch was found on the page. The odd places were called
out and settled at the user's word; in the pattern's coordinates, from 0 at the top left of its 156 x 111 cells, the
redrawn chart's less 4 each way. Where the book differs from the redrawn chart, it is followed: the М's top bar runs a
cross further at its right end, to (59, 5), the mirror of its left end; the С's upper arm runs a cross further at its
tip, to (57, 60), and its curl is a cross thinner, (50, 61) empty; the У's left drop is solid at (100, 60), leaving
one empty cell below it. Where the book and the redrawn chart agree but a shape does not match its mirror or its like,
it is made to: the Н's left ring gets the black cross at (68, 18) that its mirror and every other ring of its kind
have; the third crown's net gets the X at (126, 101) that mirrors (134, 101); the middle crown's right arm gets the
red cross at (92, 98) that mirrors (64, 98), and its base's left corner is made the mirror of its right one, (66, 107)
red and (68, 107) and (70, 108) empty; the Л's right foot is made as the other six feet of its line, (23, 31) red and
(23, 32) empty, and the П's two inner heels get the bottom crosses that the М's and Н's have, (138, 36), (139, 36),
(145, 36) and (146, 36). The first crown's centre, (29, 104), darker in the book than its red, stays red, as drawn.
The redrawer's centre marks are left out. The 13 shapes come apart without help when the regions are made as
`split-regions --gap 1` makes them. Routed letter by letter, the page takes 115 threads at a cost of 8850 as the test
counts it, red 6393, black 2280 and yellow 177, the thread changing colour 26 times; routed whole, 119 threads at
8877, none of them running from one region to another. The router copies routes by symmetry within 8 regions: the М,
Н, П, Т and Ф and the three crowns.

Page 10's redrawn chart, 845 x 565 pixels, was read as page 9's, in red and black alone. It ends the alphabet: Х, Ц,
Ч, Ш and Ѣ in the first line and Э, Ю and Я in the second, red, each stem crowned with a black flower and girt with a
black ring as on pages 8 and 9, with an anchor at each end of the second line, red and shaded black down one side, and
under them the digits 1 to 9 and 0, red, dotted black. Each letter, anchor and digit is a region, the anchors named
Anchor 1, the large one at the left, and Anchor 2, and the palette is page 9's without its yellow. The book's page,
970 x 683 pixels, is the redrawn chart moved a column right and a row down. The odd places were called out and settled
at the user's word; in the pattern's coordinates, from 0 at the top left of its 161 x 105 cells, the redrawn chart's
less 4 each way. The redrawn chart gives each of the nine flowers of the first line a black cross that the book leaves
white and that the flowers of the second line and of page 9 lack: the book is followed, (8, 3), (21, 3), (41, 3), (53,
3), (83, 3), (103, 3), (114, 3), (124, 3) and (143, 3) empty. The book's Ш lacks the black cross of its left and
middle rings, (99, 18) and (110, 18), which its right ring and every other ring have: the redrawn chart's black is
kept. Where the book and the redrawn chart agree but a shape does not match its like or its mirror, it is made to: the
left arm of the Ш's middle flower, a cross thicker than the arms of the other eleven flowers, loses (108, 7), (109,
8), (110, 9) and (111, 10); the Х's legs, which mirror each other half a cross to the left of its flowers and ring,
are made to mirror them, the right leg moved a cross right, so that the feet end under the ends of the top bar, at 0
and 27. The notches under the stems of the Х's right flower and the Ш's middle one, (20, 8) and (113, 8), and the cell
between the Ѣ's bowl and its curl, (156, 25), read red in the book but only in their lower part, as the red plate's
bleed does elsewhere, and stay empty, as drawn. The redrawer's centre marks are left out. The 20 shapes come apart
without help when the regions are made as `split-regions --gap 1` makes them. Routed region by region, the page takes
90 threads at a cost of 7263 as the test counts it, red 5065 and black 2198, the thread changing colour 39 times;
routed whole, 96 threads at 7280, none of them running from one region to another. The router copies routes by
symmetry within 9 regions: the Х, Ц and Ш, both anchors and the digits 3, 6, 8 and 0.

Page 11's redrawn chart, 850 x 615 pixels, holds fifteen large Latin capitals, A to E, F to K and L to P, with no I,
each in a frame of black lines, and under the frames the digits 1 to 9 and 0 and a full stop. The letters' strokes are
red crosses and their curls red back stitch, and each carries a black sprig of crosses whose stem is black back
stitch; the digits are red, their flourishes red back stitch. The fourth letter of the middle line is taken as J: it
drops below the line as a J does, and page 4 too has a J and no I. The book's page, 970 x 683 pixels, is the redrawn
chart moved a row down; of the 2565 cells that either fills, 2563 agree, and the two that do not are the frame's and
the redrawer's, below. The redrawn chart draws its back stitch 2 pixels wide on the grid lines, but its curls stray up
to 2 pixels off them. A cell's edge or diagonal was read where at least 3 of 4 points along it lie on the line, and
both its ends; where both diagonals of a cell, or a diagonal and the two edges of the corner it cuts, were read, the
line's pixels decided between them; and the reading was checked letter by letter against the redrawn chart, a stray
black stitch at the A's top and two stray diagonals at its inner curl taken out and the tip of its right curl and a
stitch of the G's curl put in. At the user's word the letters are kept without their frames, which are made patterns
of their own (Shaposhnikov 11a, 11b and 11c, below), and the pattern starts at the frames' top left corner, the
redrawn chart's (4, 4), so that the frame patterns' lines, on 0, 32, 64, 96 and 128, fall where the book's do; it is
cut at the ink's far edges, 158 x 115 cells. The odd places were called out and settled at the user's word; in the
pattern's coordinates, the redrawn chart's less 4 each way. Where the E's eye meets its stem, the redrawn chart fills
a cell, (148, 19), where the book has only the lines: it is left empty, the stem running on from (148, 19) to (148,
20) and the eye closing onto it at (148, 20). Where the J's two lower curls cross, (116, 57), the book draws two lines
crossing and the redrawn chart a cross: the user chose the two diagonals in back stitch, but a cell takes one diagonal
back stitch, so the cross stays, at the user's word, which looks the same. The redrawer's mark at the left edge is
left out. The 26 shapes come apart without help when the regions are made as `split-regions --gap 1` makes them.
Routed region by region, the page takes 108 threads at a cost of 7146 as the test counts it, red 6331 and black 815,
the thread changing colour 30 times; routed whole, 109 threads at 7137, none of them running from one region to
another. No letter is symmetric, and the router copies no route.

The frames are black lines of crosses on every 32nd row and column, 31 cells inside. The page's last column of frames,
round the E, the K and the P, is 32 inside, its line a cell further out, in the book and the redrawn chart alike; the
other twelve's 31 is kept. Where lines meet, the cell on each side of the meeting along each line is left white and
the four cells diagonal to it filled, so that a corner turns on a diagonal step, an edge meets a line in a T of three
steps and two lines cross in a ring of four; the redrawn chart fills one of those white cells at the T on the right
edge between the K and the P, which the book leaves white as at every other, and the book is followed. Shaposhnikov
11a is one frame, 33 x 33. A row or a grid of frames has T's along its edges and rings inside, which no one tile
repeated gives, so Shaposhnikov 11b is two frames side by side, 65 x 33, the part from the middle of the first to the
middle of the second, with the line between them, an open repeat across, so that the row runs to as many frames as
wanted, and Shaposhnikov 11c is two by two, 65 x 65, the same part an open repeat across and down, for a grid as large
as wanted. As saved, 11b stretches to five frames and 11c to five by three, as the page sets them; a column of frames
is 11b turned. So stretched, 11a takes 4 threads at a cost of 289 as the test counts it, 11b 10 at 1116 and 11c 20 at
2661; the tests also stretch them to 2, 5 and 9 frames in a row and to grids of 2 x 2, 5 x 3 and 3 x 6, and find the
book's corners, T's and rings in each.

Page 12's redrawn chart, 850 x 600 pixels, holds nine more large Latin capitals, Q to U and V to Z, with no W, as page
5 has none, and a Gothic K under a crown, each in a frame of black lines as on page 11, and under the frames the
Cyrillic capitals А to П and Р to Ѳ in a plain block letter, with a full stop. The Latin letters are drawn as page
11's: red crosses, their curls red back stitch, and a black sprig of crosses whose stem is black back stitch; the
crowned K is crosses alone. Each block letter is red above and black below, and the full stop is black; the block
letter's А and Л look somewhat like Я and its М like Ж, and they are named by their places in the alphabet. The book's
page, 970 x 683 pixels, lies on the redrawn chart's grid with no shift. Every cross of the redrawn chart is in the
book in its colour; of the 3573 cells that either fills, the 200 that the book alone fills are its red plate's spread
beside the strokes, the thicker ink of its curls and two cells that its sprigs' black stems cross. The redrawn chart
draws its back stitch 1 pixel wide on the grid lines, in a dull red or in black; it was read as page 11's was, a
line's ends looked for within a pixel of the grid point, and the red told from the stems' black, which turns dark
brown where a stem meets its letter. The last diagonal of the X's and the Z's stems, which shades from black into the
letter's red, is made black like the other seven stems' ends, at (48, 50) to (49, 51) and (112, 45) to (113, 44) in
the pattern's coordinates. The frames are page 11's, five by two of them, each 31 cells inside, the last column too;
all 841 of their crosses agree in the book and the redrawn chart, and they are Shaposhnikov 11c stretched to five by
two, as a test checks, so they get no pattern of their own. As on page 11 the letters are kept without the frames, and
the pattern starts at the frames' top left corner, the redrawn chart's (4, 5); it is cut at the ink's far edges, 159 x
110 cells. The odd places were called out and settled as proposed, at the user's word; in the pattern's coordinates.
The S's lower curl, which both sources draw off the grid from (89, 25) to (86, 29), 3 across and 4 down, runs its
upright a step further, to (89, 26), and turns in three diagonals to (86, 29), as the curl's left side turns. The И's
thin stroke, which both draw off the grid from the right stem's top at (93, 78) to the left stem at (91, 81), is red
back stitch, a diagonal, an upright and a diagonal through (92, 79) and (92, 80), the only back stitch of the block
letters. The redrawer's web address under the chart is left out. The regions are the shapes that
`split-regions --gap 1` makes but for two: the V's right arm, which stands three cells clear of its stroke, is joined
to it, and the Д's foot and the Е, a column apart, are parted; the crown and the Gothic K are regions of their own, as
the crowns of pages 2, 8 and 9 are. Routed region by region, the page takes 137 threads at a cost of 8114 as the test
counts it, red 5990 and black 2124, the thread changing colour 79 times; routed whole, 115 threads at 8137, 11 of them
running from one region to another. The router copies routes by symmetry within 14 regions: the crown, А, Ж, И, К, Л,
М, Н, П, Ф, Х, Ц, Ш and Я; in the Ф it warns that a seam between two copied blocks takes two travel steps where one
would do.

Page 13's redrawn chart, 810 x 490 pixels, 5 a cell, holds the Cyrillic capitals А to Н in black and О to Ъ in red,
then the black Ы, Ѣ, Э, Ю, Я and Ѳ between a large Latin Y and Z, and the Latin capitals A to M and N to X, all the
Latin letters in red and black. The Latin alphabet has 25 letters, I and J being one; its ninth letter, which does not
drop below the line as page 11's J does, is named I, at the user's word. There is no Ь, as on the album's other pages,
and no back stitch. The redrawn chart shows 162 x 98 of the book's 170 x 120 cells, moved 6 columns and 6 rows; the
book has no ink outside them. Of the 2511 cells that either fills, 2258 agree. Of the 253 that do not, 12 are black
cells that the red overlaps where red meets black in the Latin letters, kept black, the black being printed with the
grid; three are the С's and the Ф's cells below; and the other 238 are pink cells beside red strokes, where the book's
red spreads about half a cell all round, among them the P's cell below. Every black cross agrees. The odd places were
called out and settled as proposed, at the user's word, all three as the book; in the pattern's coordinates. The С,
mirrored top to bottom in the book, gets the red cross at (37, 26) that the redrawn chart leaves out, the mirror of
(37, 20). The Ф, mirrored both ways in the book, loses the redrawn chart's cross at (69, 23) and gets one at (76, 24).
The P's cell at (30, 84), which the redrawn chart fills and the book leaves white, is left white, the bowl's last row
but one four cells long, as the R's is. The redrawer's centre marks, border and web address are left out, and the
pattern is cut at the ink, 154 x 90 cells. The 58 shapes come apart without help when the regions are made as
`split-regions --gap 1` makes them, the Ы's two strokes one shape. Routed region by region, the page takes 148 threads
at a cost of 6675 as the test counts it, red 3300 and black 3375, the thread changing colour 50 times; routed whole,
138 threads at 6727, 12 of them running from one region to another. The router copies routes by symmetry within 26
regions: А, Е, Ж, З, И, І, К, Л, М, Н, О, П, Р, С, Т, У, Ф, Х, Ц, Ч, Ш, Щ, Ы, Э, Ю and Ѳ; it warns of seven seams
between copied blocks, in the Ж, the Ф, the Х and the Щ, that take two or three travel steps where one would do.

Page 14's redrawn chart, 815 x 545 pixels, 5 a cell, holds the Cyrillic capitals А to Р in black and С to Ѳ in red,
with a red full stop; the Fraktur Latin capitals A to M in black and N to Y in red; the black digits 1 to 5 and 6 to 0
with the Fraktur Z between them; and the saying НЕ НАДОБЕНЪ КЛАДЪ КОГДА ВЪ СЕМЬѢ ЛАДЪ, every letter red in its top
four rows and black in its bottom four, each letter alike wherever it comes. The Latin alphabet has 25 letters again,
its ninth named I as on page 13. The Cyrillic lines have no Ш, and no Ь though the saying has one, and there is no
back stitch. The redrawn chart shows 162 x 105 of the book's 170 x 120 cells, moved 4 columns and 6 rows; the book has
no ink outside them. Of the 2022 cells that either fills, 1952 agree. Of the 70 that do not, three are black cells
that the book inks only faintly, two in the Fraktur K and one in the 4's slant, kept; the other 67 are pink cells
beside red strokes, nearly all to the right of or below one, where the book's red is printed a little off the grid.
Every red cross of the redrawn chart is in the book, and every black one. The odd places, all in the book itself, were
called out and settled as proposed, at the user's word, all as the book; in the pattern's coordinates. The Ю's round
part has the middle cell inside its right side, at (129, 20), but not the one inside its left, at (128, 20), where
every other upright on its line splits a cell to each side at its middle row. The Е and the З have no middle cell
outside their uprights, at (45, 3) and (70, 3), where Б, В, Г and Р have one. The Fraktur U's left upright and the V's
left and middle ones stop a row above the foot, where N and W run theirs into it, so the U's left foot at (87, 61) is
a lone cross. The redrawer's centre marks, border and web address are left out, and the pattern is cut at the ink, 155
x 101 cells. The 68 letters, digits and full stop come apart without help when the regions are made as
`split-regions --gap 1` makes them, the Ы's two strokes, the U's and the V's pieces and the M's last stroke each one
shape with the rest; the saying's words, two empty columns apart where its letters are one, make 7 regions more, cut
by the columns they take, since at gap 1 КЛАДЪ, КОГДА and ЛАДЪ fall in two shapes each. Routed region by region, the
page takes 119 threads at a cost of 6135 as the test counts it, red 2826 and black 3309, the thread changing colour 18
times; routed whole, 104 threads at 6146, 14 of them running from one region to another. The router copies routes by
symmetry within 47 regions; it warns of 28 seams between copied blocks, 26 in letters and one each in КЛАДЪ and КОГДА,
that take two or three travel steps, or once a thread break, where one would do.

Page 15's redrawn chart, 815 x 540 pixels, 5 a cell, holds the Cyrillic capitals А to У and Ф to Ѳ in red, followed by
the red digits 1 to 7; the script Latin capitals A to K, L to T and U to Z in black, with the black digits 8, 9 and 10
and a red crown beside the last of them; and the red Roman numerals I. to IX., each with its full stop. The Latin
alphabet has 25 letters again, its ninth named I as on pages 13 and 14. The Cyrillic lines have no Щ, as page 14's
have no Ш, and there is no back stitch. The redrawn chart shows 162 x 105 of the book's 170 x 120 cells, moved 6
columns and 6 rows; the book has no ink outside them. Of the 2255 cells that either fills, 1914 agree. Of the 341 that
do not, one is the A's black cross below; the other 340 are red in the book and white in the redrawn chart, 337 of
them pale cells beside red strokes, where the book's red spreads about half a cell to either side, and three inked
nearly as strongly as the strokes: in the 4 at (132, 16), on the right arm of VIII's V at (119, 97), which the other
four V's do not have, and between the feet of IX's X at (144, 99). The odd places were called out and settled at the
user's word; in the pattern's coordinates. The A's black cross at (5, 38), which the redrawn chart has and the book
does not, is taken out, the black being printed with the grid; the three strong red crosses are left out, as the
redrawn chart has them. The redrawer's centre marks, border and web address are left out, and the pattern is cut at
the ink, 155 x 100 cells. The 69 letters, digits and the crown come apart without help when the regions are made as
`split-regions --gap 1` makes them, the Ы's two strokes, the W's two parts and the 10's two digits each one shape; the
Roman numerals make 9 regions more, each with its full stop and named with it, I. to IX., the names I, V and X being
the Latin letters'. They are cut by the columns they take, since at gap 1 the stops after IV, V and IX stand apart.
Routed region by region, the page takes 132 threads at a cost of 5708 as the test counts it, red 2867 and black 2841,
the thread changing colour twice; routed whole, 124 threads at 5703, 7 of them running from one region to another. The
router copies routes by symmetry within 17 regions, the crown among them; it warns of four seams between copied
blocks, two in the Х, one in the К and one in V., that take two to four travel steps where one would do.

Page 16's redrawn chart, 850 x 590 pixels, 5 a cell, holds two borders and four corners in red, black and yellow round
an alphabet of tall, interlaced letters, which is left out at the user's word, being too calligraphic to be of use.
Each border and corner is made a pattern, named by the page's number and a letter in chart order: Shaposhnikov 16a,
the corner of a border along the top and down the left; 16b and 16c, the top left and top right corners; 16d, the
corner of a border along the top and down the right; and 16e and 16f, the bottom left and bottom right corners. A cell
was read by the mean of its middle 2 x 2 pixels: white where all three channels are above 200, yellow where red is
above 180, green above 150 and blue under 110, red where red is above 110, green under 130 and red exceeds green by
more than 45, and black where all three are under 90; the rest, in the left border the 188 cells whose middles its
diagonal back stitches cross and the like in the alphabet, were read as having no cross. The left border's black back
stitch is drawn 1 pixel wide along the grid lines and the cells' diagonals; a cell edge or diagonal was read where all
4 of the pixels along it are dark (luminance under 100, red exceeding green by under 40), outside black crosses: 415
of them, 227 straight and 188 diagonal, each on a line of the book's. The redrawn chart draws the book's 170 x 120
cells a row higher than the book does, and the book has no ink outside what it shows. Of the 5237 cells that either
fills with a cross, yellow counted, 5047 agree. Of the 190 that do not, 71 are in the alphabet; of the rest, 44 are
cells of the left border whose middles its diagonal back stitches cross, dark in the book, 48 are its yellow, which
the book prints as a pale pink stipple, read as red in 32 cells where it is thick and as white in 16, and which is
made yellow, DMC 743, as page 6's hatching was, 15 are pale red cells beside red strokes, where the book's red
spreads, and 12 are taken up below. The odd places were called out and settled at the user's word; in each pattern's
coordinates.

16a is cut at the ink, 36 x 106 cells. Down the left, between double frame lines, black and red outside and red and
black inside, the red dotted, a large motif, a black back-stitched snowflake with a yellow heart of 2 x 2 in a ring of
red, and a smaller one, four black back-stitched arrows pointing at a yellow ring between four red blocks, take turns
every 30 rows, crosses and back stitch alike, the page cutting off the foot of the last large motif; along the top run
the corner's large motif and one small one, the frame lines going two cells on. Inside its outer lines the top band
had 1 blank row where the other sides have 2: at the user's word the three outer lines along the top are moved up a
row, and the dots of the top's dotted line a cell along with them, so that the corner is its own mirror image about
its diagonal, crosses and back stitch, as far as the top arm reaches, as its inner corner and its motifs already were;
the dotted red line now runs 4 cells from the corner each way. 16d is cut at the ink, 31 x 105 cells: down the right,
a chain of black diamonds and red petals, every 17 rows, between strips of red and black every 6, the page cutting it
where two diamonds meet; along the top, the same border turned, cut 10 columns out. Its chain mirrors left to right
and top to bottom and its corner is its own mirror image about its diagonal, but that the redrawn chart drops six red
crosses of a row of petals, (17, 85) to (19, 85) and (21, 85) to (23, 85), which the book and every other repeat have,
and that both charts have a black cross at (15, 21) whose mirror images and repeats are white: the six red crosses are
put in and the black one taken out. A test checks both corners and both repeats. In 16b the book has five black
crosses at the end of the top curl, (19, 3) to (20, 5), that the redrawn chart leaves white; the black being printed
with the grid, they are put in, and the book's red cross at (8, 13), beside the flower's stem, is left out, as the
redrawn chart has it, as on page 15. 16c, 16e and 16f are as both charts have them, 37, 39 and 40 cells square, and
16b is 38. The redrawer's centre marks, border and web address are left out. Routed, 16a takes 65 threads at a cost of
4201 as the test counts it, red 1914, black 2097 and yellow 190; 16b takes 4 at 906, 16c 11 at 923, 16d 34 at 3539,
16e 11 at 958 and 16f 8 at 876. The router works parts of 16a's red and yellow and of 16d's red as mirror images of
others, and copies routes across the diagonals of 16c, 16e and 16f, about which parts of them are mirrored; it warns
of one seam between copied blocks, in 16a's yellow, that takes two travel steps where one would do.

Page 17's redrawn chart, 825 x 600 pixels, 5 a cell, holds a band, an anchor, a strip, a corner and a motto, in red, a
second red, black and yellow. Each is made a pattern, named by the page's number and a letter in chart order:
Shaposhnikov 17a, the band along the top; 17b, the anchor beside it; 17c, the strip down the right; 17d, the corner
below the band; and 17e, the motto inside the corner, СЧАСТЬЮ НЕ ВѢРЬ — БѢДЫ НЕ ПУГАЙСЯ, don't trust good fortune,
don't be afraid of misfortune. A cell was read by the mean of its middle 2 x 2 pixels: white where all three channels
are above 200, yellow where red is above 180, green above 150 and blue under 110, red where red exceeds green by more
than 40 and is 144 or more, the second red where red exceeds green by more than 30 and is above 90 and at most 136,
and black where all three are under 90. Of the rest, outside the redrawer's frame, centre marks and web address, 11
are pale cells inside yellow leaves, tinted by the yellow round them and blank in the book, and 2 are cells that the
Й's thin red lines cross; none has a cross. The redrawn chart draws the book's 170 x 120 cells 3 columns to the left
and 2 rows lower than the book does. A book cell was read as paper where its luminance is 190 or more, or 175 or more
with red exceeding green by under 45; as red where red exceeds green by 40 or more and luminance is 75 or more, full
red under 135 and pale red from 135; and otherwise as black where flat and dark, luminance under 60 with a spread
under 25 or under 75 with a spread under 15, the spread being the standard deviation of the luminance of the pixels
sampled, and as grey where not. Of the 5578 cells that either fills, 5330 agree.

The book prints the redrawn chart's two reds as its full red, (189, 72, 78) on average over the 1831 cells the redrawn
chart draws in its red, (166, 54, 53), and a pale red, (208, 131, 132), over the 777 it draws in its dark red, (120,
57, 50): the same cells, the lightness the other way round. The full red is DMC 321, as everywhere; the second is DMC
498, Red – Dark (#970b2c, Anchor 1005), darker than 321 as the redrawn chart draws it, at the user's word, and is
called dark red here. The redrawn chart's yellow, (225, 203, 26), is the book's grey stipple, (110, 91, 88), and is
made yellow, DMC 743, as page 6's grey hatching was. Of the 248 cells that differ, 89 are black that the book prints
thin, luminance 56 to 105, read as grey, and 6 grey read as black; 59 are red near the line between the book's full
and pale reds; 64 are pale red beside red strokes, where the book's red spreads, among them the cells the Й's thin
lines cross; 22 are faint marks read as grey, all but one paler than luminance 135; 2 are cells of the anchor's rope
that the book prints too pale to tell from grey and 5, 4 of the strip's dark red and 1 of the corner's yellow, too
pale to tell from the paper; and 1 is taken up below. The odd places were called out and settled at the user's word;
in each pattern's coordinates.

17a is cut at the ink, 81 x 42 cells: along the top, red flowers between black buds over a black zigzag, every 16
columns, cut through a bud at each end; a black line and a red; a strip of red scrolls and black slanting bars every
28 columns, each repeat its own half turn; a red line and a black; and the top strip mirrored. The redrawn chart
leaves out a black cross at the top of the second whole bud, (30, 1), which the book has, as do the other buds and the
bud's mirror image at (30, 40); it is put in. 17b, 27 x 41 cells, is a yellow anchor, exactly its own mirror image
left to right, with a rope in dark red winding round its shank. 17c, 44 x 108 cells, the strip down the right, does
not repeat: it is a panel of red and dark red scrolls, yellow leaves, black sprigs and a red flower, drawn freely and
cut to a rectangle, scrolls and a sprig poking in at its left edge; of the 545 crosses in its top 40 rows, only 305
are matched 68 rows down, where its scroll comes again. That scroll, down its right edge, with the sprig and scroll
above it, is drawn again 68 rows down but for three cells, (41, 8), (42, 8) and (37, 17), where the book's copies
differ as the redrawn chart's do; and its flower, within 4 cells of the yellow cross at its heart, (27, 59), is the
same turned a quarter or mirrored. It is kept as drawn. 17d, 103 x 63 cells, is a corner: up the left, black scrolls
with a red flower spray and a black ring round yellow leaves; along the bottom, red flowers, a ring round yellow
leaves and black curls every 58 columns, the second unit cut short at the corner's end. The two units differ in 11
cells, as in the book: a slanting black stroke of 4 cells into the first ring is missing from the second, 6 black
crosses on the curls stand in one unit only, and a flower of the first unit has a red cross fewer. It is kept as
drawn. A test checks 17a's repeats, mirror and half turn, 17b's mirror, 17c's copies and flower, and 17d's 11 cells.

17e, 68 x 23 cells, is the motto in two lines, red letters whose lower three rows are black, a red dash after the
first line and a black full stop after the second; a region for each letter, named after it, those met more than once
numbered in reading order (С 1 to С 3, and А, Е, Н, Ь and Ѣ 1 and 2), one for the dash and one for the full stop, 28
in all. The letters stand a column apart, so they come apart at gap 0, the Ы's two strokes put together. The Й's
breve, a red cross with a short red line beside it, keeps the cross and makes the line a red back stitch across the
cell beside it, (56, 14) to (57, 13); its И's thin stroke, which runs two rows down for each column across, is a red
back stitch across the one blank cell it crosses, (55, 18), from (56, 18) to (55, 19), at the user's word. The
redrawer's centre marks, frame and web address are left out. Routed, 17a takes 38 threads at a cost of 3422 as the
test counts it, red 1806 and black 1616; 17b 6 at 884; 17c 63 at 4465; 17d 41 at 3692; and 17e, region by region, 54
at 1279, red 697 and black 582, each thread in one region and the thread changing colour 51 times. The router copies
17a's routes along its repeats and across its middle strip's half turns, and within 7 of 17e's letters, both А's and
Н's, the П, the Й and the Я; it warns of no seams.

Page 18's redrawn chart, 820 x 570 pixels, 5 a cell, holds a square, a band, two corners and a motto, in red, black
and yellow. Each is made a pattern, named by the page's number and a letter in chart order: Shaposhnikov 18a, the
square at the top left; 18b, the band beside it; 18c, the corner at the bottom right, its arm running up the right
side; 18d, the motto below the band, БЫЛО БЫ СЧАСТІЕ / А ДНИ ВПЕРЕДИ, if only there were happiness, the days are
ahead; and 18e, the corner at the bottom left. The cells of both charts were read as on page 17; none of the redrawn
chart's falls in its second red. Of the 179 cells it leaves undecided inside the redrawer's frame, 151 are cells that
a diagonal back stitch crosses, 22 are pale cells inside yellow leaves, tinted by the yellow round them and blank in
the book, 2 are the cells that the И's thin red strokes cross and 4 are the redrawer's centre marks; none has a cross.
The redrawn chart draws the book's 170 x 120 cells 3 columns to the left and 3 rows higher than the book does. Of the
5945 cells that either fills, 5505 agree.

The book prints the redrawn chart's red, (166, 54, 52) on average over its 2323 cells, in a full red, (180, 76, 77),
and none of them pale: the page has one red, DMC 321. Its black, (43, 46, 36), is the book's black, (60, 48, 52), DMC
310. The redrawn chart's yellow, (224, 202, 30), is a thin black X in each cell in the book, (109, 96, 97) on average
over its 889 cells, and is made yellow, DMC 743, as on pages 6 and 17. Of the 440 cells that differ, 176 are the
band's white blocks, taken up below; 157 are blank cells that the book greys where a back stitch crosses them or runs
along their edge, luminance 77 to 175; 49 are black that the book prints thin, luminance 52 to 81, read as grey, and 3
yellow read as black; 26 are red beside red strokes, where the book's red spreads, among them 3 where the book prints
the И's thin strokes; 28 are faint marks read as grey, all but one of luminance 134 or more; and 1 is a yellow cross
that the book does not have. Four of them, 2 of the red, the darkest grey mark and the yellow cross, are taken up
below. The odd places were called out and settled at the user's word, all as proposed; in each pattern's coordinates.

18a is cut at the ink, 32 x 32 cells: a red eight-armed star in a red frame, yellow sprigs at the frame's corners and
the middles of its sides, a black and white checker ring round the frame, and black blocks round the edge outlined in
black back stitch, 188 steps, 100 diagonal and 88 straight. Its crosses are exactly the same about both diagonals and
turned half way round, but not mirrored straight or turned a quarter, which the checker ring, an even number of cells
along each side, cannot be. Its back stitch is the same all eight ways but that both charts lack two pieces: one of
the eight small chevrons along the edges, at the top right, three steps, (23, 1) to (22, 0) to (21, 1) and (22, 1) to
(21, 1); and the diagonal at the top left corner, (3, 3) to (4, 4), that the other three corners have. The book has no
ink at either. Both are put in, at the user's word. 18b, 67 x 31 cells, is a band: along the top and the bottom a red
line, two rows of red crosses every 3 columns with a white 2 x 2 block between each two, and another red line,
mirrored top to bottom; between them a black scroll with red flowers, every 38 columns. The book draws each white
block as one thin black X from corner to corner, which the redrawn chart fills with four black crosses; each is made
four black diagonal back stitches, its cells blank, 44 blocks and 176 steps, at the user's word. The scroll's second
repeat lacks three black crosses that the first has, (52, 23), (59, 14) and (66, 17), in both charts; they are put in,
at the user's word, so that it repeats exactly.

18c is cut at the ink, 63 x 106 cells, an L-shaped corner between black frame lines: an arm down the right, 35 columns
wide and 106 rows long, and a foot along the bottom, 35 rows deep and 63 columns long. Down the arm's middle run red
interlace, yellow leaves and red-striped yellow flowers with black curls in back stitch, mirrored left to right every
26 rows, so the same every 52; down its side lanes, small yellow sprigs every 12 rows; and the foot is the arm
mirrored about the corner's diagonal, back stitch and all, but for two red crosses where the foot is cut off at its
left end. Five slips are put right, at the user's word: the yellow cross at (55, 32), which the book does not have and
the repeat does not want, is taken out, and one at (55, 87), which the book has and the mirror wants, put in; and of
those that both charts share, the extra yellow cross by the inner lane's last sprig, (32, 66), is taken out, the
corner leaf's (51, 96), the mirror image of (53, 94), put in, and the curl at the inner corner, which both draw a row
low and a step short, given the loop of its mirror image in the foot, 6 steps for 5. Its back stitch is 82 steps, 54
diagonal and 28 straight.

18d, 60 x 23 cells, is the motto in two lines, red letters whose lower rows are black, three in the first line and
four in the second, without stops; a region for each letter, named after it, those met more than once numbered in
reading order (Б, Ы, С, А, Д and И 1 and 2, and Е 1 to 3), 24 in all. The letters stand a column apart, so they come
apart at gap 0, the parts of the Ы's, the И's and the І put together. Each И's thin stroke, drawn across the one blank
cell between its stems, is a red back stitch across it, (22, 17) to (21, 18) and (54, 17) to (53, 18), as on page 17,
at the user's word, the cell in its letter's region. 18e is cut at the ink, 83 x 53 cells, an L-shaped corner: an arm
down the left, 41 columns wide, and one along the bottom, 41 rows deep; along the outer edge a black Greek key every 8
cells between red lines, and inside black eight-pointed stars about rosettes of red diamonds every 22 cells, with red
T-sprigs and crosses between them. It is exactly its own mirror image about the corner's diagonal once the corner
star's two red crosses at (30, 24) and (31, 24), which the book has and the redrawn chart drops, are put in, at the
user's word. A test checks each pattern's repeats and mirrors, as above, and the pieces put in and taken out.

The redrawer's centre marks, frame and web address are left out. Routed, 18a takes 27 threads at a cost of 1536 as the
test counts it, red 509, black 855 and yellow 172; 18b 20 at 2579; 18c 79 at 5293; 18d, region by region, 48 at 1154,
red 613 and black 541, each thread in one region and the thread changing colour 47 times; and 18e 54 at 4803. The
router copies the routes of 21 of 18a's blocks across its half turn and diagonals, works 18b's lower red line as the
mirror image of its upper, and copies routes within 7 of 18d's letters, the О, both А's, the Н, both И's and the П; it
warns of three seams in 18a, two in red and one in yellow, where the symmetry fixed the ports and the seam takes 2 or
4 travel steps or a thread break where one step would do.

Page 19's redrawn chart, 840 x 595 pixels, 5 a cell, holds two corners, a band, a strip turning a corner and a motto,
in red and black. Each is made a pattern, named by the page's number and a letter in chart order: Shaposhnikov 19a,
the corner at the top left; 19b, the band of bells beside it; 19c, the strip down the right, turning the corner at the
bottom right; 19d, the motto in the middle, НА ХОРОШІЙ ЦВѢТОКЪ / ЛЕТИТЪ МОТЫЛЕКЪ., onto a fine flower flies the
butterfly (мотылёк is a small butterfly or a moth); and 19e, the corner at the bottom left. The cells of both charts
were read as on page 18. Leaving out the redrawer's frame and the web address below the patterns, the redrawn chart
leaves 22 cells undecided: 19 are red crosses of 19e's bottom zigzag, which the redrawer draws in a duller red than
the page's other red, as it draws the zigzag's other 5, and which the book prints red, as they are made; 2 are the
redrawer's centre mark at the top, left out like its other centre marks, one of them a black cell at the left edge;
and 1 is the cell that the Й's thin red stroke crosses. The redrawn chart draws the book's 170 x 120 cells 1 column to
the left and 1 row higher than the book does, but for the motto's second line, which it draws a further row lower
(taken up below). Of the 6181 cells that either fills, the second line compared a row apart, 5320 agree.

The book prints the redrawn chart's red, (165, 54, 53) on average over its 2876 cells, in one full red, (187, 74, 83):
the page has one red, DMC 321. Its black, (44, 46, 36), is the book's black, (60, 40, 42), DMC 310. The book's red
plate stands up to a third of a cell to the left of its black and grid, more on the right half of the page, so a
cell's middle still reads true. Of the 861 cells that differ, 655 are red beside red strokes, where the book's red
spreads, luminance 141 to 190; 91 are red that the book prints pale, 135 to 155; 63 are black that it prints thin,
read as grey, 47 to 122; 42 are faint marks read as grey, 24 of them specks of luminance 138 to 173 and 18 on the
book's heavier tenth grid lines, 164 to 175; and 10 are taken up below: 5 full red crosses where the redrawn chart is
blank, 2 red crosses that the book lacks, 2 black crosses that the redrawn chart lacks and 1 black cross that the book
lacks. The odd places were called out and settled at the user's word, all as proposed; in each pattern's coordinates.

19a is cut at the ink, 81 x 46 cells, an L-shaped corner: an arm along the top, 81 columns long and 26 rows deep, and
one down the left, 46 rows long and 26 columns wide. Along the outer edge runs a black Greek key every 8 cells over a
line of small red crosses and a red line; inside, black eight-petalled flowers with red hearts and, between them, red
leaf sprigs on black stems that slant up and down by turns, every 24 cells, so the same every 48; then a red saw-tooth
edge every 6. The left arm is the top arm mirrored about the corner's diagonal, on which a sprig lies, but for two red
crosses of the line of small crosses, (3, 45) and (5, 45), that the left arm's last row lacks where the book cuts it
off, kept as drawn at the user's word. Two of the key's hooks along the top lack the black cross under their turn,
(18, 0) and (26, 0), which every other hook along the top has and their mirror images down the left have; the redrawn
chart has neither, and the book is blank at the first and faintly grey at the second, luminance 158. They are put in,
at the user's word. 19b, 43 x 23 cells, is a band hung from a black line: red flowers in black squares, black arrows
hung with red crosses and black bells, every 12 columns and mirrored about each motif; it has no odd places.

19c is cut at the ink, 55 x 110 cells, an L-shaped corner: a strip down the right, 27 columns wide, and a foot along
the bottom, 27 rows deep and 55 columns long, cut short at its left. Between a red line on the strip's inner side and,
on its outer, a frame of a red line, black dots and another red line, a black stepped meander winds round red
three-pronged flowers and red herringbone leaves, the same every 42 rows but for (44, 40), where the meander turns
into the corner. The foot is the strip mirrored about the corner's diagonal but for three crosses, two red and one
black, that its first column lacks where the book cuts it off, (0, 87) to (0, 89), kept as drawn at the user's word.
Its slips are put right, at the user's word: the first flower's two outer prongs, (48, 31) and (48, 33), which the
redrawn chart drops and the book and the next flower have, are put in, red, and the book's third red cross between
them left out, as the next flower has none; the corner's (11, 99), which the book has and its mirror image (44, 66)
has in both charts, is put in, black; and the foot's red (8, 93) and black (8, 101), which both charts lack and the
strip has, at (38, 63) and (46, 63), in each of its repeats, are put in. The herringbone's red at (40, 52) and (40,
54), which the book leaves white, is kept, as the leaf's other rows step and as the strip's earlier repeat has it at
(40, 10) and (40, 12).

19d, 72 x 30 cells, is the motto in two lines, red letters whose lower rows are black, three words in the first line
and two in the second, with a full stop. The redrawn chart draws the second line a row lower than the book does, whose
black is printed with its grid; it is set a row higher, as the book has it, at the user's word. A region for each
letter, named after it, those met more than once numbered in reading order (О and Т 1 to 4, Ъ 1 to 3, and К, Л and Е 1
and 2), and one for the full stop, 31 in all; the cells are given to the regions by their columns, as Ц's tail touches
В at a corner. Each И's thin stroke, across the one blank cell between its stems in the third red row, is a red back
stitch across it, from its top right to its bottom left, as on pages 17 and 18, at the user's word, the cell in its
letter's region: ХОРОШІЙ's Й, (38, 5) to (37, 6), and ЛЕТИТЪ's И, (18, 25) to (17, 26), whose stroke the redrawn chart
leaves out and the book tints. НА's А is left open between its legs, as the redrawn chart draws it and as on page 18;
the book's red there is only its red plate out of register.

19e is cut at the ink, 95 x 55 cells, an L-shaped corner: an arm up the left, cut at its top, and one along the
bottom, cut at its right end, each 31 cells across. Outside runs a black zigzag with red crosses every 4 cells;
inside, between black lines, black-framed rosettes with red diamond hearts, one up the left arm and two along the
bottom with a red lyre between them. Where the zigzags meet, the corner is its own mirror image about its diagonal.
The left arm's rosette is mirrored top to bottom, and the bottom arm's two are mirror images about the lyre, each of
itself, but for two black crosses, (94, 32) and (94, 36), that the bottom arm's last column lacks where the book cuts
it off, kept as drawn at the user's word. The two arms are near mirror images only: the bottom rosettes have pairs of
red leaves at their sides that the left one lacks, and the small black X knots below them are drawn the other way
round, 24 pairs of cells in all, kept as drawn. Its slips are put right, at the user's word: the black (18, 17), which
the redrawn chart drops and the book and its mirror image (18, 5) have, is put in, and the stray black just below the
bottom zigzag's point at (6, 54), which the book does not have and no other point has, is taken out; and of those both
charts share, the left rosette's (25, 3), (25, 4) and (26, 15) are put in, black, as their mirror images have them,
the first bottom rosette's heart (43, 31) put in and its (40, 33) taken out, black, as the second rosette has them,
and the red (5, 51) where the zigzags meet put in, as the bottom zigzag's run has it and the left zigzag's has its
mirror image (3, 49). A test checks each pattern's repeats and mirrors, as above, and the pieces put in and taken out.

The redrawer's centre marks, frame and web address are left out. Routed, 19a takes 54 threads at a cost of 3178 as the
test counts it, red 1565 and black 1613; 19b 20 at 1456; 19c 48 at 4225; 19d, region by region, 62 at 1483, red 801
and black 682, each thread in one region and the thread changing colour 59 times; and 19e 49 at 4390. The router
copies 19b's routes along its 12-column repeat, solving its mirrored blocks on their own, and copies or mirrors routes
within 10 of 19d's letters, the Н, А, Х, Ш, Й, Ц, И, М and both К's; it warns of no seams.

Page 20's redrawn chart, 830 x 580 pixels, 5 a cell, holds three corners, a plant, a narrow border round one of the
corners and a motto, in red, black and yellow. Each is made a pattern, named by the page's number and a letter in
chart order: Shaposhnikov 20a, the corner at the top left; 20b, the plant beside it, as the user reads it; 20c, the
floral corner at the right, an arm down the right turning into a foot along the bottom; 20d, the narrow key border
round 20c; 20e, the motto in the middle, ДОБРАЯ СЛАВА — / НАИЛУЧШЕЕ БОГАТСТВО, the same in today's spelling: a good
name is the best wealth (слава, fame or repute; богатство, riches); and 20f, the corner at the bottom left. The cells
of both charts were read as on page 19. Leaving out the redrawer's frame and the web address below the patterns, the
redrawn chart leaves 9 cells undecided: 4 are its centre marks at the top and the left edge, left out like its other
centre marks; 3 are pale yellow cells in 20f's lattice, (22, 33), (30, 33) and (62, 33), each between two yellow
crosses, which the book leaves white, luminance 215 to 233, as are their repeats, and which are left out; 1 is a cross
of 20c's foot, (16, 72), which the reading leaves undecided and the book prints red, luminance 113, and which is made
red; and 1 is the cell that the И's thin red stroke crosses. The redrawn chart draws the book's 170 x 120 cells 2
columns to the left and 2 rows higher than the book does. Of the 5961 cells that either fills, 5880 agree.

The book prints the redrawn chart's red, (159, 52, 49) on average over its 3111 cells, in one full red, (184, 84, 85):
the page has one red, DMC 321. Its black, (44, 43, 34), is the book's black, (52, 36, 39), DMC 310. The redrawn
chart's yellow, (219, 193, 28), is a thin black X in each cell in the book, (120, 103, 104) on average over its 524
cells, and is made yellow, DMC 743, as on page 18. The book's red plate stands true to its black and grid on this
page. Of the 81 cells that differ, 29 are red that the book prints pale, luminance 135 to 159; 21 are black that it
prints thin, read as grey, 51 to 86; 3 are red that it prints dark where the red meets black, 52 to 72; 13 are faint
marks read as grey, 9 specks of luminance 125 to 174 and 4 on the book's heavier tenth grid lines, 145 to 173; 9 are
yellow X's, 5 in red-ringed cells read as red, 111 to 145, and 4 printed faint, 178 to 185; 2 are a faint pink inside
one black hook of 20f's edge strip, (2, 43) and (3, 43), luminance 152 and 161, where every other hook is white, left
blank; and 4 are taken up below: 2 red crosses and 1 yellow cross that the book lacks, and the cell of the И's stroke.
The odd places were called out and settled at the user's word, all as proposed; in each pattern's coordinates.

20a is cut at the ink, 74 x 44 cells, an L-shaped corner: an arm along the top, 74 columns long and 27 rows deep, cut
at its end, and one down the left, 44 rows long and 27 columns wide, cut at its foot. Between a black and a red line
outside and a red and a black line inside run a black running scroll every 7 cells; a band between red lines of
black-ringed red rosettes and small red-ringed black crosses by turns, the same every 20 cells, with red triangles off
the lines beside each rosette; and the scroll again, the arm mirrored top to bottom. The left arm is the top arm
mirrored about the corner's diagonal. The top scroll's last hook lacks the black cross at the end of its top, (72, 3),
which the scroll below, its mirror image, has at (72, 23), as do all the scroll's other hooks; both charts lack it and
the book is white there, luminance 216. It is put in, at the user's word. 20b, 30 x 30 cells, is the plant: red curled
shoots at the top and the left, and black stalks curving up from its foot to a black feathered leaf at the right;
drawn freely, with no repeat or mirror, it has no odd places.

20c is cut at the ink, 64 x 94 cells, an L-shaped corner: an arm down the right, 29 columns wide and cut at its top,
and a foot along the bottom, 29 rows deep and 64 columns long, cut short at its left, each along a red line on its
inner side, with red and black flowers, leaves and curls. Inside its red line, the arm is mirrored left to right about
column 50 and, from row 9 down, top to bottom about row 36, and the foot top to bottom about row 80; the foot is the
arm mirrored about the corner's diagonal, but for four black crosses of its first flower that the foot lacks where the
book cuts it off, (0, 75), (1, 74), (0, 85) and (1, 86), which the arm's flower has at (45, 30), (44, 31), (55, 30)
and (56, 31), kept as drawn, as on page 19, at the user's word. The red (2, 92) and (10, 92) at the bottom of that
flower, which the book leaves white, luminance 234 and 224, and which the flower's top lacks at (2, 68) and (10, 68),
their mirror images, as does the arm's flower at (62, 32) and (62, 40), are taken out, as the book has them. Of the
slips both charts share, put right at the user's word: the red (57, 4) of the arm's top flower, which its other side
lacks at (43, 4), as do its own top row at (57, 0) and the same flower further down at (57, 29), is taken out; the
arm's upper left is given the 14 red crosses of a stem's end, (43, 11), (44, 11) and (43, 12), and of a leaf from (38,
19) to (41, 23), which the upper right has as their mirror images and the arm's lower half has mirrored top to bottom;
the arm's lower half is given the red (43, 55) and (57, 55), which its upper half has at (43, 17) and (57, 17) and the
foot at (25, 73) and (25, 87), and rid of the red (48, 51), (52, 51) and (54, 52), which its upper half lacks at (48,
21), (52, 21) and (54, 20), as (54, 52)'s other side does at (46, 52); and the foot is given the red (22, 68) and (23,
69) of a leaf, which its other side has at (22, 92) and (23, 91) and the arm at (38, 52) and (39, 53).

20d is cut at the ink, 74 x 104 cells, the narrow border round 20c, a column and a row apart from it, its strip down
the right 9 columns wide and its foot along the bottom 9 rows deep: a black key between red lines, broken every 24
cells by a black knot in a red frame. The foot is the strip mirrored about the corner's diagonal; it has no odd
places. It is made a pattern of its own, as its own design, at the user's word.

20e, 83 x 27 cells, is the motto in two lines, red letters whose lower rows are black, two words and a dash in the
first line and two words in the second; the Д's feet reach a row below its line. A region for each letter, named after
it, those met more than once numbered in reading order (А 1 to 5, О 1 to 3, and Б, В, Е, Л, С and Т 1 and 2), and one
for the dash, 30 in all; the cells are given to the regions by their columns. НАИЛУЧШЕЕ's И's thin stroke, across the
one blank cell between its stems in the third red row, which both charts tint (luminance 162 in the book), is a red
back stitch across it, from its top right to its bottom left, (12, 22) to (11, 23), as on pages 17 to 19, at the
user's word, the cell in its letter's region.

20f is cut at the ink, 74 x 54 cells, an L-shaped corner: an arm up the left, cut at its top, and one along the
bottom, cut at its right end, each 26 cells across. Outside runs an edge strip of black hooks and red blocks with
yellow hearts; inside, between black and red lines, red lozenges in a yellow lattice; both every 8 cells. The corner
is its own mirror image about its diagonal once the yellow cross at (15, 42) is taken out, which the book does not
have, luminance 222, and which its mirror image (11, 38) and the cell a repeat further along, (23, 42), lack in both
charts; it is taken out, at the user's word. A test checks each pattern's repeats and mirrors, as above, and the
pieces put in and taken out.

The redrawer's centre marks, frame and web address are left out. Routed, 20a takes 29 threads at a cost of 3040 as the
test counts it, red 1292 and black 1748; 20b 8 at 698; 20c 65 at 4685; 20d 30 at 2071; 20e, region by region, 61 at
1418, red 759 and black 659, each thread in one region and the thread changing colour 59 times; and 20f 66 at 4214,
red 2095, black 671 and yellow 1448. The router copies or mirrors routes within 12 of 20e's letters, all five А's, the
three О's, the Я, the Н, the И and the Ш; it warns of no seams.

Page 21's redrawn chart, 835 x 580 pixels, 5 a cell, holds a corner, a star, a border and a motto, in red, dark red,
black and yellow. Each is made a pattern, named by the page's number and a letter in chart order: Shaposhnikov 21a,
the corner at the top left; 21b, the star at the top right; 21c, the border along the bottom, turning up at the right;
and 21d, the motto in the middle, СЧАСТЛИВЪ ТОТЪ, / КТО ВИНА НЕ ПЬЕТЪ., in today's spelling Счастлив тот, кто вина не
пьёт: happy is he who drinks no wine. The cells of both charts were read as on page 20. Leaving out the redrawer's
frame and the web address below the patterns, the redrawn chart leaves 13 cells undecided: 2 are its centre marks at
the left edge, left out like its centre mark at the top, which it draws black and the book leaves white, luminance
220; 2 are cells of the star, (18, 11) and (15, 20), drawn in a red between its bright red and its dark red, which the
book prints bright red, luminance 131 and 128, as their mirror images are, and which are made bright red; 6 are pale
cells beside ink in 21c, (123, 10), (125, 39), (115, 50), (101, 56), (147, 66) and (19, 68), which the book leaves
white, luminance 213 to 235, and which are left out; and 3 are the cells that the motto's thin strokes cross, the two
И's and the comma's. The redrawn chart draws the book's 170 x 120 cells where the book does. Of the 6241 cells that
either fills, 5401 agree.

The book marks its red with thin red X's, not filled squares, as the user points out, so a red cell's average reads
paler than its ink: the redrawn chart's red, (160, 51, 50) on average over its 1859 cells, is (196, 95, 106) in the
book, the page's bright red, DMC 321. 24 cells of the star, a ring round its black middle and four points inside it,
are drawn darker in the redrawn chart, (109, 56, 52), and as a thinner red X in the book, which reads paler still,
(199, 137, 146); they are dark red, DMC 498, as on page 17, at the user's word. The redrawn chart's black, (42, 45,
32), is the book's black, (61, 44, 48), DMC 310. Its yellow, (215, 195, 26), is a thin black X in each cell in the
book, (101, 86, 87) on average over its 1577 cells, and is made yellow, DMC 743, as on page 18. The book's red plate
stands true to its black and grid on this page. Of the 840 cells that differ, 670 are red whose thin X reads pale,
luminance 135 to 162; 144 are black that the book prints thin, read as grey, 46 to 125; 16 are yellow X's in
red-ringed cells read as red, 76 to 116; 3 are yellow X's read as black where they crowd, 52 to 59; 1 is a mark on the
book's heavier tenth grid line beside the top of 21c's arm, (153, 8), luminance 100, and 1 a pale red tint beside a
red flower of 21c, (132, 54), 184, both left blank; and 5 are taken up below: a black cross of 21a that the book does
not have, the comma's tail and three tints where the И's strokes seem to run on into the cells below them. The odd
places were called out and settled at the user's word, all as proposed; in each pattern's coordinates.

21a is cut at the ink, 123 x 56 cells, an L-shaped corner: an arm along the top, 123 columns long and 33 rows deep,
cut at its end, and one down the left, 56 rows long and 33 columns wide, cut at its foot. Between a black and a red
line outside and a red and a black line inside run black and red rosettes, one in the corner and every 36 cells along
the arm, with smaller black and red flowers between them, over a row of black triangles in red outlines; past the
corner the top arm repeats every 36 columns and is mirrored left to right about each rosette and each flower. The left
arm is the top arm mirrored about the corner's diagonal, but for its cut last row, which lacks the red (25, 55) where
the top arm has (55, 25); the book lacks it too, luminance 231, and it is kept as a cut end. The black (10, 5), which
the book leaves white, luminance 231, and which its mirror image (5, 10) lacks in both charts, is taken out, at the
user's word. 21b, 25 x 25 cells, is the star: a small black cross with four dark red points round it, in a dark red
ring and a black ring, each broken at the middle of each side; out from them, on each side a black V opening outward
round a red and yellow tip, and on each diagonal a red corner with a yellow wedge beyond it. It is its own mirror
image all eight ways, and has no other odd places.

21c is cut at the ink, 156 x 72 cells, a border: a band along the bottom, 35 rows deep, of yellow scrolls and black
curls and leaves round red flowers with yellow middles, two flowers to each repeat of 63 columns, and at its right end
an arm up the right, 35 columns wide and cut at its top, joined to the band by a row of five red 2 x 2 dots. The arm
is the band's first repeat mirrored about a diagonal, its (x, y) the band's (y + 22, x - 84). Of the slips both charts
share, made whole by the majority of the band's repeats and the arm, at the user's word: the second repeat's curl tip,
a row low, is moved up, the yellow (104, 41) put in and (105, 42), (106, 42) and (104, 43) taken out, as the first
repeat has it at (41, 41) and the arm at (125, 19); the gap (84, 51) in the second repeat's curl is filled, as the
first and third have it at (21, 51) and (147, 51), the book white, luminance 224; the first repeat's yellow (53, 61),
(54, 61) and (55, 61), which the second lacks at (116, 61) to (118, 61) and the arm at (145, 31) and (145, 32), are
taken out; the third repeat's six holes in two yellow curls, (127, 63), (128, 63), (127, 64), (128, 64), (135, 63) and
(136, 63), are filled, its black (135, 60) taken out and its yellow (142, 71) made black, as the first two repeats
have them, the book white, 219 to 237, black, 69, and yellow, 101, there; and the arm's black (127, 5) is made yellow
and its yellow (136, 30) black, as the band has them at (27, 43), (90, 43) and (153, 43) and at (52, 52) and (115,
52), the book black, 67, and yellow, 86. The second repeat is given the yellow (118, 51) and (119, 50) that the first
has at (55, 51) and (56, 50), which the book leaves out as the redrawn chart does, so that its curl is whole, at the
user's word. The ends are kept as drawn, as on page 19, at the user's word: the left end, its yellow curl a cell right
of where the repeat puts it; the right end, without the black stroke that the repeat puts at (155, 62), (154, 63),
(153, 64) to (155, 64) and (155, 65), the book white there, 210 to 233, and with a yellow (153, 63) where the first
two repeats are blank, as the arm has at (147, 5); and the arm's top, with a short black stroke edged with yellow
beside its stem, 8 cells from (150, 3) to (152, 8), which the band lacks and the book inks too.

21d, 80 x 23 cells, is the motto in two lines, red letters whose lower rows are black, two words and a comma in the
first line and four words and a full stop in the second. A region for each letter, named after it, those met more than
once numbered in reading order (Т 1 to 5, Ъ 1 to 3, and А, В, Е, И, Н, О and С 1 and 2), one for the comma and one for
the full stop, 29 in all; the cells are given to the regions by their columns. Each И's thin stroke, across the blank
cell between its stems in the third red row, (37, 2) and (23, 18), where the redrawn chart draws it, is a red back
stitch across it, from its top right to its bottom left, (38, 2) to (37, 3) and (24, 18) to (23, 19), as on pages 17
to 20, at the user's word, the cell in its letter's region; in the book each stroke seems to run on into the cell
below, tinted pink, luminance 189 and 163, the second on into the black rows at (23, 20), 148, which cannot be told
from red spread there. The comma after ТОТЪ, a black cross at (75, 6) with a tail across (75, 7) in both charts,
luminance 123 in the book, is a black cross and a black back stitch from (76, 7) to (75, 8), at the user's word, the
tail's cell in the comma's region; the full stop is a black cross, (79, 22). A test checks each pattern's repeats and
mirrors, as above, and the pieces put in and taken out.

The redrawer's centre marks, frame and web address are left out. Routed, 21a takes 102 threads at a cost of 6550 as
the test counts it, red 3060 and black 3490; 21b 22 at 766, red 221, dark red 77, black 268 and yellow 200; 21c 110 at
7405, red 845, black 2946 and yellow 3614; and 21d, region by region, 56 at 1226, red 646 and black 580, each thread
in one region and the thread changing colour 53 times. The router copies the routes of 20 of 21b's blocks to 42 others
across its half turn and diagonals, and copies or mirrors routes within 12 of 21d's letters, both С's, both А's, both
И's, both О's, both Н's, the К and the П; it warns of six seams in 21b, two each in black, yellow and dark red, where
the symmetry fixed the ports and the seam takes 2 or 3 travel steps where one step would do.

Page 22's redrawn chart, 850 x 600 pixels, 5 a cell, holds two corners, two strips and a motto, in red, dark red,
black and yellow. Each is made a pattern, named by the page's number and a letter in chart order, by first row and
then by column: Shaposhnikov 22a, the corner at the top right; 22b, the narrow lattice strip at the left; 22c, the
scroll strip beside it; 22d, the motto in the middle, ЖИЗНЬ ДАНА / НА ДОБРЫЯ ДѢЛА., in today's spelling Жизнь дана на
добрые дела: life is given for good deeds, a proverb; and 22e, the corner at the bottom right. 22b stands one blank
column from 22c's black line and is made a pattern of its own, like the narrow border of page 20, at the user's word.
The cells of both charts were read as on page 21. Leaving out the redrawer's frame and the web address below the
patterns, the redrawn chart leaves 5 cells undecided: 4 are its centre marks, two at the top and two at the left edge,
which the book leaves white, luminance 207 to 220, and which are left out; and 1 is a pale yellow, not its yellow, in
a rose's heart in 22e, (90, 31), which the book leaves white, 205, and which is left out. The redrawn chart draws the
book's 170 x 120 cells where the book does. Of the 6083 cells that either fills, 5471 agree.

The redrawn chart's red, (158, 52, 52) on average over its 2058 cells, is (181, 80, 79) in the book, its thin red X's,
the page's bright red, DMC 321. It fills the scrolls of 22c with a darker red, (117, 54, 47) over its 563 cells, which
the book prints paler and pinker than its red, (188, 104, 100), as it printed the star's dark red on page 21; it is
dark red, DMC 498, as on pages 17 and 21, at the user's word, and is used in 22c only. The redrawn chart's black, (42,
44, 34), is the book's black, (57, 46, 46), DMC 310. Its yellow, (216, 195, 25), is a thin black X in each cell in the
book, (90, 79, 77) on average over its 805 cells, and is made yellow, DMC 743, as on pages 6 to 21. Of the 612 cells
that differ, 386 are dark red that reads, by its luminance alone, as the red, 102 to 135; 187 are black that the book
prints thin, read as grey, 38 to 162, 168 of them the lattice lines of 22e taken up below; 7 are yellow X's in
red-ringed cells read as red, 75 to 100; 4 are yellow X's read as black where they crowd, 22c's (2, 16), (20, 32) and
(2, 86) and 22e's (9, 28), 50 to 60; 4 are red whose thin X reads pale, 22a's (3, 2), 22b's (9, 70), 22d's (51, 13)
and 22e's (88, 24), 136 to 141; 2 are marks on the book's heavier tenth grid lines, 22a's (60, 23) and 22c's (13,
103), 158 and 174, left blank; 1 is a pale red tint in 22c, (23, 85), 180, left blank; and 1 is a pale dark red in
22c, (22, 81), 184, kept as redrawn, as its repeat has it; and 20 are taken up below. The odd places were called out
and settled at the user's word, all as proposed; in each pattern's coordinates.

22a is cut at the ink, 116 x 43 cells, the top right corner of a border. Along the top runs a black line and a strip
of small red and black flowers every 12 columns, which turns down the right side at the corner and repeats there every
12 rows, cut at its foot; inside it, between black lines, a band 27 rows deep of black flowers and red flowers in red
hexagons, every 42 columns, each flower its own mirror image, so that the band is mirrored left to right about columns
11, 32, 53 and 74; and at the corner a black scroll with red flowers, drawn once. The band's left end is cut through a
red flower at columns 0 and 1, in both charts, and is kept as a cut end, as on page 19, at the user's word. The slips
are made whole, at the user's word: the red (19, 8) and (18, 9), which the book has, luminance 122 and 117, as have
the other three copies of the arc, are put in; the black (48, 16) and (48, 17), a scroll's tip that both charts leave
blank where the other three tips, (6, 16), (16, 16) and (58, 16), have it, are put in; the red (22, 24), blank in both
charts where the next copy at (64, 24) and the flower's mirror half at (42, 24) have it, is put in; the red (11, 28),
black in the book, 38, and in the next copy at (53, 28), is made black; and the black (110, 32), which the book does
not have, 222, and which breaks the right strip's 12-row repeat, is taken out.

22b, 10 x 105 cells, is the lattice strip: a red zigzag key with small black diamonds, every 8 rows. The black (4,
85), which the book has, luminance 33, and the red (6, 14) and (8, 16), thin red X's in the book, 165 and 140, all
three in every other copy of the repeat, are put in; the red (1, 11), which the book lacks, 231, but which the redrawn
chart and every copy of the repeat have, is kept as redrawn. 22c, 30 x 106 cells, is the scroll strip: red scrolls
filled with dark red, yellow leaves edged in black and black dots with yellow middles, every 35 rows, between black
lines. Its slips are made whole by the majority of its three copies of the repeat, at the user's word: the leaf cells
(1, 54), (2, 55) and (5, 58), yellow in the redrawn chart, black in the book, 35 to 40, and in the other two copies,
are made black; the red (9, 64), in neither the book, 222, nor the other copies, is taken out; the dark red (17, 0)
and (14, 9), blank in the redrawn chart, a faint pink mark in the book, 173 and 162, and dark red in the other copies,
are put in; and where the two reds break the repeat, 15 times, the majority is taken: red to dark red at (16, 0), (9,
12), (14, 14), (27, 85), (10, 26) to (13, 26), (9, 27), (14, 62), (15, 63) and (14, 64), and dark red to red at (24,
54), (10, 62) and (14, 28). Read from how pale and speckled each cell is, the book's own reading, right for 91% of the
cells where all three copies agree, sides with the majority in 11 of the 15 and with both cells put in.

22d, 76 x 21 cells, is the motto in two lines, red letters whose lower rows are black, two words in the first line and
three words and a full stop in the second. A region for each letter, named after it, those met more than once numbered
in reading order (Н 1 to 3, А 1 to 4 and Д 1 to 3), and one for the full stop, 22 in all; the cells are given to the
regions by their columns, line by line. The letters met more than once are drawn alike. The И's thin stroke runs, in
both charts, from the top of the blank cell (18, 3) in the fourth red row, nearly upright, into the first black row,
where the book prints it black, (18, 4), luminance 145: a row lower than on pages 17 to 21. The cell reading took it
for a red cross at (18, 3), 166 in the book; it is one red back stitch across that cell, from its top right to its
bottom left, (19, 3) to (18, 4), where both charts draw it, at the user's word; otherwise the И is drawn as the Н,
without its bar. The З has a short red bar in both charts on the top edge of (23, 3), against its right stem, 127 on
that grid line against 185 on its neighbours; it is one red back stitch from (23, 3) to (24, 3), at the user's word.
Each back stitch is in its letter's region. The full stop is a black cross, (75, 19).

22e is cut at the ink, 116 x 56 cells, the bottom right corner of a border: along the bottom and up the right, red
roses and small flowers on black stems with yellow leaves, inside red-dotted and black lines, and outside them a black
lattice with red dots. The roses come about every 63 columns, but their leaves and stems differ from rose to rose, 84%
of the cells agreeing at the best shift, so the band is taken as drawn, with no repeat, at the user's word; its lines
and lattice repeat every 4 cells. Along the outer edge the book draws the lattice as black crosses at its corners
joined by thin black diagonal lines, one across each cell between them, luminance 78 to 162 against 32 to 58 at the
corners, where the redrawn chart draws all of them as crosses. Those 168 cells, in rows 52 and 54 along the bottom and
columns 112 and 114 up the right, are each one black back stitch across the cell, the way the book's line runs, at the
user's word: in each of the 164 cells with a corner on both sides, the diagonal joining them, and at the lattice's
four ends as the book draws it; the 125 corners stay crosses. The black (115, 21) and the red (69, 21), which the book
has, 45 and 104, missing from the redrawn chart in the lattice and the dotted red line, which have them every 4 cells,
are put in. A test checks each pattern's repeats and mirrors, as above, and the pieces put in and taken out.

The redrawer's centre marks, frame and web address are left out. Routed, 22a takes 71 threads at a cost of 4947 as the
test counts it, red 1815 and black 3132; 22b 27 at 1310, red 1063 and black 247; 22c 57 at 3915, red 1017, dark red
1274, black 1050 and yellow 574; 22d, region by region, 43 at 1077, red 548 and black 529, each thread in one region
and the thread changing colour 41 times; and 22e 60 at 5521, red 2028, black 2033 and yellow 1460. The router copies
the routes of 10 of 22b's blocks to 121 others down its 8-row repeat and, for the black, across its half turn, and of
71 of 22c's blocks to 137 others down its 35-row repeat; it copies none in 22a or 22e. It copies or mirrors routes
within 11 of 22d's letters, the Ж, the И, the three Н's, the four А's, the О and the Я; it warns of one seam, in the
Ж's black, where the symmetry fixed the ports and the seam takes 5 travel steps where one step would do.

| Pattern | Canvas | Crosses | Mirrored | Notes |
|---|---|---|---|---|
| Shaposhnikov 1 | 162 x 114 | red 3715 | no | an alphabet of 28 capitals in the old spelling, А to Я in four lines: stems two crosses wide with split serifs, small plus-shaped crosses and bars inside the letters, tails below Д, Ц and Щ; a region for each letter, named after it, in chart order; the redrawn chart's slips in the О, К, Т and the Щ's tail put right as the book has them, and the Ж's lower left odd cross white, at the user's word; 186 threads, each in one letter |
| Shaposhnikov 2 | 162 x 110 | red 2458, black 1404 | no | an alphabet of 29 capitals in the old spelling, А to Я in three lines, red with black-striped stems in lines 1 and 3 and black with red-striped stems in line 2, and five crowns below, red with black details; Н, У and Я in old forms; a region for each letter and each crown, in chart order; the С's short curl and the У's open loop kept as the book draws them, at the user's word; 193 threads, each in one region |
| Shaposhnikov 3 | 158 x 113 | red 2916, black 709 | no | an alphabet of 28 Gothic capitals in the old spelling, А to Я in four lines, red with a stepped black shading stripe beside each main stem; the letters placed as the book places them, and the Р, С, Т, Ю, А and Ж as the book has them, the Е, З and П as redrawn, at the user's word; 151 threads, each in one letter |
| Shaposhnikov 4 | 162 x 110 | red 2745 | no | the first half of an alphabet of large Latin capitals, A to G and H to N in two lines, red with black vines in back stitch winding round their stems and ending in curls, 1466 diagonal steps and 826 straight, and between them the start of a small red Cyrillic alphabet, а to і; a region for each letter, the small ones named in lower case; the half-red cells where a stem meets a vine white as redrawn, the D's and the G's stem cells red and a stitch of the G's vine added, as the book has them, the б as redrawn, and three curl tips shorter than a cell made whole stitches, at the user's word; 219 threads, each in one letter |
| Shaposhnikov 5 | 162 x 113 | red 2400 | no | the rest of the alphabet of large Latin capitals, O to U and V to Z in two lines, with no W, red with black vines in back stitch as on page 4, 1227 diagonal steps and 738 straight, and between them the small Cyrillic letters к to т, with у, ф and х, ц beside the bottom line, red; a region for each letter, the small ones named in lower case; the half-red cells white as redrawn, 20 spiral tails made whole diagonals as the book draws them, 37 small curls' hooks and dots made whole strokes to their middles, and three joins that the redrawn chart fills black given one diagonal, at the user's word; 204 threads, each in one letter |
| Shaposhnikov 6 | 161 x 112 | red 2573, black 634, yellow 320 | no | large Cyrillic capitals in three lines, А to З, Ч to Я with Ы, Ъ and Ѣ and a full stop, and И to О, red, those of the first and third lines with yellow flowers on black sprigs, and below them small block capitals, а to м, in red and black; a region for each letter and one for the full stop, the small letters named in lower case; the book's grey hatching yellow, DMC 743, the И's and the І's top curls as the book draws them, and a yellow cross and a black one that the book lacks left out, at the user's word; 213 threads, each in one region |
| Shaposhnikov 7 | 161 x 108 | red 2192, black 815, yellow 288 | no | the rest of page 6's large Cyrillic capitals, П to Х and Ц, Ч, Щ, Э, Ю, Я, red with yellow flowers on black sprigs, the small block capitals н to ш and ѣ, э, ю, я in red and black, and the digits 1 to 5 and 6 to 0, black edged with red; a region for each letter and digit, the small letters named in lower case; the Э's flower and the small я's top bar completed as the book has them, at the user's word; 221 threads, each in one region |
| Shaposhnikov 8 | 162 x 114 | red 3016, black 877, yellow 26 | no | large Cyrillic capitals afresh, А to Д and Е to К, red, each stem crowned with a black flower and girt with a black ring, and three crowns beneath them, the middle one's yellow band with a cross and two end pieces outlined in black back stitch, 32 straight steps; a region for each letter and crown; the Б's bowl and the Д's left foot red where the book has them, and the middle crown moved down two rows from the curl of the З, at the user's word; 111 threads, each in one region |
| Shaposhnikov 9 | 156 x 111 | red 2741, black 891, yellow 71 | no | large Cyrillic capitals Л to П and Р to Ф, red, each stem crowned with a black flower and girt with a black ring, and three crowns beneath them, the first and last with a yellow net; a region for each letter and crown; the М's bar, the С's arm and curl and the У's drop as the book has them, and a ring, a net, a crown's arm and base and the feet of the Л and П made as their mirrors or their like, at the user's word; 115 threads, each in one region |
| Shaposhnikov 10 | 161 x 105 | red 2179, black 858 | no | large Cyrillic capitals Х to Ѣ and Э to Я, red, each stem crowned with a black flower and girt with a black ring, two anchors shaded black and the digits 1 to 0 dotted black; a region for each letter, anchor and digit; the top line's flowers as the book has them, the Ш's rings as the redrawn chart has them, and a flower's arm and the Х's right leg made as their like or their mirror, at the user's word; 90 threads, each in one region |
| Shaposhnikov 11 | 158 x 115 | red 1180, black 192 | no | large Latin capitals A to E, F to K and L to P, with no I, red, their curls red back stitch, 525 diagonal steps and 625 straight, each with a black sprig whose stem is black back stitch, 35 diagonal steps and 47 straight, and the digits 1 to 0 and a full stop, red, their flourishes in back stitch; without the frames they stand in on the page, from the frames' corner; a region for each letter and digit and the full stop; the E's cross where its eye meets the stem left out as the book has it, and the J's crossing curls kept a cross, at the user's word; 108 threads, each in one region |
| Shaposhnikov 11a | 33 x 33 | black 124 | all eight ways | one of page 11's frames, 31 cells inside, each corner turned on a diagonal step as the book's are; 4 threads |
| Shaposhnikov 11b | 65 x 33 | black 217 | both ways | two of page 11's frames side by side, an open repeat across from the middle of one to the middle of the other, for a row of any length, T's where lines meet the edges; saved to stretch to the page's five, 161 x 33, 496 crosses, 10 threads |
| Shaposhnikov 11c | 65 x 65 | black 373 | all eight ways | two by two of page 11's frames, open repeats across and down, for a grid of any size, T's along the edges and rings where lines cross; saved to stretch to the page's five by three, 161 x 97, 1186 crosses, 20 threads |
| Shaposhnikov 12 | 159 x 110 | red 1781, black 751 | no | large Latin capitals Q to U and V to Z, with no W, red, their curls red back stitch, each with a black sprig whose stem is black back stitch, a Gothic K under a crown, and the Cyrillic capitals А to П and Р to Ѳ in a block letter, red above and black below, with a full stop; 254 diagonal steps and 269 straight in red back stitch, 16 and 21 in black; without the frames they stand in on the page, which are Shaposhnikov 11c's, from the frames' corner; a region for each letter, the crown and the full stop; the S's lower curl and the И's thin stroke, drawn off the grid, put on it as proposed, at the user's word; 137 threads, each in one region |
| Shaposhnikov 13 | 154 x 90 | red 1144, black 1127 | no | Cyrillic capitals А to Н in black and О to Ъ in red, the black Ы, Ѣ, Э, Ю, Я and Ѳ, and the Latin capitals A to Z in red and black, 25 letters with I and J one, Y and Z beside the black letters; crosses only; a region for each letter; the С's and the Ф's crosses and the P's empty cell as the book has them, and the ninth Latin letter named I, at the user's word; 148 threads, each in one region |
| Shaposhnikov 14 | 155 x 101 | red 913, black 1042 | no | Cyrillic capitals А to Р in black and С to Ѳ in red with a full stop, the Fraktur Latin capitals A to Y in black and red with the Z among the black digits 1 to 0, and the saying НЕ НАДОБЕНЪ КЛАДЪ КОГДА ВЪ СЕМЬѢ ЛАДЪ in red over black; crosses only; a region for each letter, digit and the full stop and one for each word of the saying; all as the book, at the user's word; 119 threads, each in one region |
| Shaposhnikov 15 | 155 x 100 | red 985, black 929 | no | Cyrillic capitals А to Ѳ without Щ and the digits 1 to 7 in red, the script Latin capitals A to Z with the digits 8, 9 and 10 in black, a red crown and the red Roman numerals I. to IX.; crosses only; a region for each letter, digit and the crown and one for each numeral with its full stop; the A's black cross taken out as the book, the book's three strong red crosses left out as the redrawn chart, at the user's word; 132 threads, each in one region |
| Shaposhnikov 16a | 36 x 106 | red 703, black 472, yellow 48 | no | the corner of a border along the top and down the left, between double frame lines with dotted red: black back-stitched snowflakes with yellow hearts in rings of red and black back-stitched arrows pointing at yellow rings between red blocks, taking turns every 30 rows, cut by the page; 415 black back stitches, 227 straight and 188 diagonal; the book's pale pink yellow, DMC 743; the outer lines along the top moved up a row and their dots a cell along, so that the top band has 2 blank rows like the other sides and the corner is its own mirror image, at the user's word; 65 threads |
| Shaposhnikov 16b | 38 x 38 | red 160, black 269 | no | a corner: a red flower in the top left, black scrolls along the top and down the left and a red sprig between them on the diagonal; crosses only; the book's five black crosses at the end of the top curl put in and its red cross beside the flower's stem left out, at the user's word; 4 threads |
| Shaposhnikov 16c | 37 x 37 | red 171, black 233 | no | a corner: a red flower in the top right with black scrolls along the top and down the right; crosses only; parts mirrored about its diagonal; 11 threads |
| Shaposhnikov 16d | 31 x 105 | red 805, black 432 | no | the corner of a border along the top and down the right: a chain of black diamonds and red petals, every 17 rows, between strips of red and black every 6, cut by the page; crosses only; the six red crosses of a row of petals that the redrawn chart drops put in as the book has them, and a black cross that both charts have, against the corner's mirror and the chain's, taken out, at the user's word; 34 threads |
| Shaposhnikov 16e | 39 x 39 | red 200, black 218 | no | a corner: black scrolls from the top left to the bottom right about red flowers, more red flowers in the bottom left; crosses only; parts mirrored about its diagonal; 11 threads |
| Shaposhnikov 16f | 40 x 40 | red 196, black 198 | no | a corner: a black scroll from the bottom left to the top right with two black rings about red flowers, and red flowers in the bottom right; crosses only; parts mirrored about its diagonal; 8 threads |
| Shaposhnikov 17a | 81 x 42 | red 744, black 667 | no | a band: red flowers between black buds over a black zigzag, every 16 columns, mirrored top to bottom about a strip of red scrolls and black slanting bars every 28 columns, each repeat its own half turn; crosses only; the black cross the redrawn chart drops from a bud put in as the book has it, at the user's word; 38 threads |
| Shaposhnikov 17b | 27 x 41 | dark red (DMC 498) 77, yellow 338 | no | a yellow anchor, its own mirror image left to right, with a rope in dark red winding round its shank; crosses only; the book's pale red dark red, DMC 498, and its grey yellow, DMC 743, at the user's word; 6 threads |
| Shaposhnikov 17c | 44 x 108 | red 435, dark red 700, black 137, yellow 462 | no | a strip down the right of red and dark red scrolls, yellow leaves, black sprigs and a red flower, drawn freely and cut to a rectangle, not repeating; its right-edge scroll drawn again 68 rows down but for three cells, as in the book; crosses only; kept as drawn, at the user's word; 63 threads |
| Shaposhnikov 17d | 103 x 63 | red 438, black 736, yellow 379 | no | a corner: black scrolls up the left with a red flower spray and a black ring round yellow leaves, and along the bottom red flowers, a ring round yellow leaves and black curls every 58 columns, the two units differing in 11 cells as in the book; crosses only; kept as drawn, at the user's word; 41 threads |
| Shaposhnikov 17e | 68 x 23 | red 214, black 165 | no | the motto СЧАСТЬЮ НЕ ВѢРЬ — БѢДЫ НЕ ПУГАЙСЯ. in two lines, red over black, with a dash and a full stop; a region for each letter, those met more than once numbered, and one each for the dash and the full stop; the Й's breve line and its И's thin stroke one red back stitch each, at the user's word; 54 threads, each in one region |
| Shaposhnikov 18a | 32 x 32 | red 188, black 150, yellow 44 | no | a square: a red eight-armed star in a red frame with yellow sprigs at its corners and the middles of its sides, a black and white checker ring, and black blocks round the edge outlined in black back stitch, 188 steps, 100 diagonal and 88 straight; its crosses the same about both diagonals and turned half way round, its back stitch all eight ways; a chevron and a corner diagonal that both charts lack put in, at the user's word; the book's thin X yellow, DMC 743; the router copies 21 blocks' routes across the half turn and diagonals and warns of three seams; 27 threads |
| Shaposhnikov 18b | 67 x 31 | red 424, black 463 | no | a band: red lines along the top and the bottom with white 2 x 2 blocks between red crosses every 3 columns, mirrored top to bottom, about a black scroll with red flowers every 38 columns; each white block one thin black X as the book draws it, four black diagonal back stitches, 44 blocks and 176 steps, and the three black crosses that both charts' second repeat of the scroll lacks put in, at the user's word; the router works the lower red line as the mirror image of the upper; 20 threads |
| Shaposhnikov 18c | 63 x 106 | red 561, black 536, yellow 845 | no | an L-shaped corner between black frame lines, an arm down the right and a foot along the bottom: red interlace, yellow leaves and red-striped yellow flowers with black curls in back stitch, mirrored left to right every 26 rows, yellow sprigs every 12 rows in the side lanes, and the foot the arm mirrored about the corner's diagonal; 82 back stitch steps, 54 diagonal and 28 straight; a yellow cross that the book does not have taken out and one that it has put in, and of the slips both charts share an extra yellow cross taken out, the corner leaf made whole and the inner corner's curl given its mirror image's loop, at the user's word; 79 threads |
| Shaposhnikov 18d | 60 x 23 | red 187, black 154 | no | the motto БЫЛО БЫ СЧАСТІЕ / А ДНИ ВПЕРЕДИ in two lines, red over black; a region for each letter, those met more than once numbered; each И's thin stroke one red back stitch across the blank cell between its stems, at the user's word; 48 threads, each in one region |
| Shaposhnikov 18e | 83 x 53 | red 965, black 1051 | no | an L-shaped corner, an arm down the left and one along the bottom: a black Greek key every 8 cells between red lines along the outer edge, and black eight-pointed stars about rosettes of red diamonds every 22 cells, with red T-sprigs and crosses between them; crosses only; its own mirror image about the corner's diagonal once the corner star's two red crosses that the redrawn chart drops are put in as the book has them, at the user's word; 54 threads |
| Shaposhnikov 19a | 81 x 46 | red 631, black 544 | no | an L-shaped corner, an arm along the top and one down the left: a black Greek key every 8 cells over red crosses and a red line, black eight-petalled flowers with red hearts between red leaf sprigs that slant up and down by turns every 24 cells, and a red saw-tooth edge; its left arm its top arm mirrored about the corner's diagonal; the two crosses that both charts lack under the key's hooks put in, at the user's word; crosses only; 54 threads |
| Shaposhnikov 19b | 43 x 23 | red 128, black 412 | no | a band hung from a black line: red flowers in black squares, black arrows hung with red crosses and black bells, every 12 columns, mirrored about each motif; crosses only; the router copies routes along the repeat; 20 threads |
| Shaposhnikov 19c | 55 x 110 | red 1201, black 608 | no | an L-shaped corner, a strip down the right and a foot along the bottom: a black stepped meander round red three-pronged flowers and herringbone leaves, every 42 rows, inside red lines and a strip of black dots; the foot the strip mirrored about the corner's diagonal; two red prongs that the redrawn chart drops and a black cross put in as the book has them, and two crosses that both charts' foot lacks put in from the strip, at the user's word; crosses only; 48 threads |
| Shaposhnikov 19d | 72 x 30 | red 242, black 192 | no | the motto НА ХОРОШІЙ ЦВѢТОКЪ / ЛЕТИТЪ МОТЫЛЕКЪ. in two lines, red over black, with a full stop, its second line a row higher than the redrawn chart has it, as the book prints it, at the user's word; a region for each letter, those met more than once numbered, and one for the full stop, 31 in all; each И's thin stroke a red back stitch, 2 steps; 62 threads, each in one region |
| Shaposhnikov 19e | 95 x 55 | red 678, black 852 | no | an L-shaped corner, an arm up the left and one along the bottom: a black zigzag with red crosses every 4 cells outside, black-framed rosettes with red diamond hearts inside, and a red lyre between the bottom arm's two; mirrored about the diagonal where the zigzags meet, the arms' rosettes alike but for their leaves and knots; a black cross that the redrawn chart drops put in and a stray one taken out, as the book has them, and the rosettes' and the corner's shared slips made whole, at the user's word; crosses only; 49 threads |
| Shaposhnikov 20a | 74 x 44 | red 538, black 667 | no | an L-shaped corner, an arm along the top and one down the left: between black and red lines, a black running scroll every 7 cells, black-ringed red rosettes and red-ringed black crosses by turns every 20 cells between red lines, and the scroll again, the arm mirrored top to bottom; its left arm its top arm mirrored about the corner's diagonal; the black cross that both charts lack under the scroll's last hook put in, at the user's word; crosses only; 29 threads |
| Shaposhnikov 20b | 30 x 30 | red 143, black 147 | no | the plant: red curled shoots and black stalks rising to a black feathered leaf, drawn freely; crosses only; 8 threads |
| Shaposhnikov 20c | 64 x 94 | red 969, black 662 | no | an L-shaped corner, an arm down the right and a foot along the bottom, each along a red line: red and black flowers, leaves and curls, the arm mirrored left to right and top to bottom, the foot the arm mirrored about the corner's diagonal but where the foot is cut off, kept as drawn; two red crosses that the book does not have taken out, and the slips both charts share made whole, 18 red crosses put in and 4 taken out, at the user's word; crosses only; 65 threads |
| Shaposhnikov 20d | 74 x 104 | red 442, black 329 | no | the narrow border round 20c, down the right and along the bottom: a black key between red lines, broken every 24 cells by a black knot in a red frame, mirrored about the corner's diagonal; a pattern of its own at the user's word; crosses only; 30 threads |
| Shaposhnikov 20e | 83 x 27 | red 230, black 187 | no | the motto ДОБРАЯ СЛАВА — / НАИЛУЧШЕЕ БОГАТСТВО in two lines, red over black, with a dash; a region for each letter, those met more than once numbered, and one for the dash, 30 in all; the И's thin stroke one red back stitch, at the user's word; 61 threads, each in one region |
| Shaposhnikov 20f | 74 x 54 | red 801, black 319, yellow 523 | no | an L-shaped corner, an arm up the left and one along the bottom: an edge strip of black hooks and red blocks with yellow hearts, and red lozenges in a yellow lattice between black and red lines, both every 8 cells; its own mirror image about its diagonal once a yellow cross that the book does not have is taken out, at the user's word; the book's thin X yellow, DMC 743; crosses only; 66 threads |
| Shaposhnikov 21a | 123 x 56 | red 1220, black 1402 | no | an L-shaped corner, an arm along the top and one down the left, between black and red lines: black and red rosettes, one in the corner and every 36 cells along the arm, with smaller flowers between them, over a row of black triangles in red outlines, the arm mirrored left to right about each; its left arm its top arm mirrored about the corner's diagonal but for one cross of its cut last row, kept as drawn; a black cross that the book does not have taken out, at the user's word; crosses only; 102 threads |
| Shaposhnikov 21b | 25 x 25 | red 64, dark red 24, black 89, yellow 56 | no | the star: a small black cross in a dark red and a black ring, black V's round red and yellow tips on its sides and red corners with yellow wedges on its diagonals, its own mirror image all eight ways; its middle ring and points, the book's thinner red X, dark red, DMC 498, at the user's word; crosses only; 22 threads |
| Shaposhnikov 21c | 156 x 72 | red 379, black 1132, yellow 1524 | no | a border: a band along the bottom of yellow scrolls, black curls and red flowers, every 63 columns, and an arm up the right, the band's first repeat mirrored about a diagonal, joined to it by red dots; the slips both charts share made whole by the majority of the repeats, 10 yellow crosses put in, 6 yellow and 1 black taken out and 3 changed between black and yellow, at the user's word; its ends kept as drawn; the book's thin X yellow, DMC 743; crosses only; 110 threads |
| Shaposhnikov 21d | 80 x 23 | red 196, black 151 | no | the motto СЧАСТЛИВЪ ТОТЪ, / КТО ВИНА НЕ ПЬЕТЪ. in two lines, red over black, with a comma and a full stop; a region for each letter, those met more than once numbered, one for the comma and one for the full stop, 29 in all; each И's thin stroke one red back stitch and the comma's tail one black, at the user's word; 56 threads, each in one region |
| Shaposhnikov 22a | 116 x 43 | red 593, black 1202 | no | the top right corner of a border: a black line and a strip of small red and black flowers along the top, every 12 columns, and down the right, every 12 rows; inside, a band of black flowers and red flowers in red hexagons, every 42 columns, mirrored about each flower; a black scroll with red flowers at the corner, drawn once; the band's cut left end kept; 5 crosses put in, 1 made black and 1 that the book does not have taken out, at the user's word; crosses only; 71 threads |
| Shaposhnikov 22b | 10 x 105 | red 329, black 65 | no | the lattice strip: a red zigzag key with small black diamonds, every 8 rows, one blank column from 22c and a pattern of its own, at the user's word; 3 crosses that the book and every copy of the repeat have put in; crosses only; 27 threads |
| Shaposhnikov 22c | 30 x 106 | red 297, dark red 574, black 376, yellow 227 | no | the scroll strip: red scrolls filled with dark red, DMC 498, at the user's word, yellow leaves edged in black and black dots with yellow middles, every 35 rows, between black lines; the slips made whole by the majority of its three copies, 3 yellow made black, 1 red taken out, 2 dark red put in and 15 changed between the two reds, at the user's word; the book's thin X yellow, DMC 743; crosses only; 57 threads |
| Shaposhnikov 22d | 76 x 21 | red 168, black 157 | no | the motto ЖИЗНЬ ДАНА / НА ДОБРЫЯ ДѢЛА. in two lines, red over black, with a full stop; a region for each letter, those met more than once numbered, and one for the full stop, 22 in all; the И's thin stroke, a row lower than on pages 17 to 21, one red back stitch and the З's short bar another, at the user's word; 43 threads, each in one region |
| Shaposhnikov 22e | 116 x 56 | red 665, black 683, yellow 575 | no | the bottom right corner of a border: red roses and small flowers on black stems with yellow leaves, inside red-dotted and black lines, taken as drawn, the roses differing; a black lattice with red dots along the outer edge, its sides 168 black back stitches joining its 125 corner crosses, as the book draws them, at the user's word; 2 crosses that the book has put in; the book's thin X yellow, DMC 743; 60 threads |
