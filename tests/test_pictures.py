"""The GIF, PNG and BMP readers (amendment 23): files built byte by byte here, and, when Pillow is installed,
pictures it writes in every mode it can, read the same as Pillow reads them."""

import io
import random
import struct
import zlib

import pytest

from stitchroute.pictures import MAX_SIDE, Picture, PictureError, load_picture, read_picture

BLACK, WHITE, RED, CLEAR = (0, 0, 0, 255), (255, 255, 255, 255), (189, 17, 54, 255), (0, 0, 0, 0)


def pixels(picture: Picture) -> list[list[tuple[int, int, int, int]]]:
    return [[picture.pixel(x, y) for x in range(picture.width)] for y in range(picture.height)]


# -- PNG built by hand ------------------------------------------------------------------


def chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else b if pb <= pc else c


def filtered(kind: int, line: bytes, previous: bytes, bpp: int) -> bytes:
    """A scanline as PNG filter ``kind`` stores it."""
    out = bytearray([kind])
    for i, value in enumerate(line):
        a = line[i - bpp] if i >= bpp else 0
        b = previous[i]
        c = previous[i - bpp] if i >= bpp else 0
        out.append((value - (0, a, b, (a + b) // 2, paeth(a, b, c))[kind]) & 0xFF)
    return bytes(out)


def png(width, height, colour_type, depth, lines, *, filters=None, extra=(), bpp=1, interlace=0) -> bytes:
    """A PNG of these packed scanlines (each filtered as ``filters`` says, else not at all)."""
    data = b""
    previous = bytes(len(lines[0]))
    for row, line in enumerate(lines):
        data += filtered(filters[row % len(filters)] if filters else 0, line, previous, bpp)
        previous = line
    header = struct.pack(">IIBBBBB", width, height, depth, colour_type, 0, 0, interlace)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + b"".join(chunk(k, b) for k, b in extra)
        + chunk(b"IDAT", zlib.compress(data))
        + chunk(b"IEND", b"")
    )


def test_a_png_in_rgb_with_every_row_filter():
    rows = [[(10 * x + y, 200 - x, 7 * y) for x in range(5)] for y in range(10)]
    lines = [bytes(v for px in row for v in px) for row in rows]
    for filters in ([0], [1], [2], [3], [4], [0, 1, 2, 3, 4]):
        picture = read_picture(png(5, 10, 2, 8, lines, filters=filters, bpp=3))
        assert pixels(picture) == [[(*px, 255) for px in row] for row in rows], filters


def test_a_png_at_16_bits_keeps_the_high_byte_and_its_transparent_colour_exactly():
    rows = [[(0x1234, 0xFF00, 0x00FF), (0x1235, 0xFF00, 0x00FF)]]
    line = b"".join(struct.pack(">3H", *px) for px in rows[0])
    key = (b"tRNS", struct.pack(">3H", 0x1234, 0xFF00, 0x00FF))
    picture = read_picture(png(2, 1, 2, 16, [line], extra=[key], bpp=6, filters=[4]))
    assert pixels(picture) == [[(0x12, 0xFF, 0x00, 0), (0x12, 0xFF, 0x00, 255)]]


def test_a_png_in_grey_below_8_bits_spreads_its_levels_over_0_to_255():
    # 2 bits a pixel: levels 0, 1, 2, 3 packed big-end first, then 3 alone; level 1 is transparent
    picture = read_picture(png(5, 1, 0, 2, [bytes([0b00011011, 0b11000000])], extra=[(b"tRNS", b"\x00\x01")]))
    assert pixels(picture) == [[(0, 0, 0, 255), (85, 85, 85, 0), (170, 170, 170, 255), WHITE, WHITE]]


def test_a_png_in_palette_colours_with_transparency_and_grey_with_alpha():
    palette = (b"PLTE", bytes([0, 0, 0, 255, 255, 255, 189, 17, 54]))
    picture = read_picture(png(4, 1, 3, 4, [bytes([0x01, 0x20])], extra=[palette, (b"tRNS", b"\x00")]))
    assert pixels(picture) == [[CLEAR, WHITE, RED, CLEAR]]
    picture = read_picture(png(2, 1, 4, 8, [bytes([40, 255, 90, 0])], bpp=2))
    assert pixels(picture) == [[(40, 40, 40, 255), (90, 90, 90, 0)]]


def test_an_interlaced_png_puts_each_pass_where_it_belongs():
    width, height = 9, 9
    rows = [[(x, y, x * y) for x in range(width)] for y in range(height)]
    data = b""
    adam7 = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))
    for x0, y0, dx, dy in adam7:
        for y in range(y0, height, dy):
            line = bytes(v for x in range(x0, width, dx) for v in rows[y][x])
            if line:
                data += b"\x00" + line
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 1)
    file = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(data)) + chunk(b"IEND", b"")
    assert pixels(read_picture(file)) == [[(*px, 255) for px in row] for row in rows]


def test_damaged_or_unreadable_pngs_say_what_is_wrong():
    good = png(2, 1, 0, 8, [bytes([0, 255])])
    assert pixels(read_picture(good)) == [[BLACK, WHITE]]
    damaged = bytearray(good)
    damaged[-20] ^= 1  # inside the IDAT chunk
    with pytest.raises(PictureError, match="check sum"):
        read_picture(bytes(damaged))
    with pytest.raises(PictureError, match="cut short"):
        read_picture(good[:-15])
    with pytest.raises(PictureError, match="does not know"):
        read_picture(png(2, 1, 0, 8, [bytes([0, 255])], extra=[(b"ZZZZ", b"")]))
    assert read_picture(png(2, 1, 0, 8, [bytes([0, 255])], extra=[(b"tEXt", b"a\x00b")])).width == 2
    with pytest.raises(PictureError, match="palette colour 3 of 1"):
        read_picture(png(1, 1, 3, 8, [b"\x03"], extra=[(b"PLTE", b"\x00\x00\x00")]))
    with pytest.raises(PictureError, match="does not allow"):
        read_picture(png(1, 1, 2, 4, [b"\x00\x00"]))
    with pytest.raises(PictureError, match=f"1 to {MAX_SIDE}"):
        read_picture(png(MAX_SIDE + 1, 1, 0, 1, [bytes(251)]))
    two_rows = png(4, 2, 0, 8, [bytes(4)] * 2)
    header = chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 2, 8, 0, 0, 0, 0))
    four_high = two_rows.replace(header, chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 0, 0, 0, 0)))
    with pytest.raises(PictureError, match="shorter than its picture"):
        read_picture(four_high)
    with pytest.raises(PictureError, match="not a GIF, PNG or BMP"):
        read_picture(b"%PDF-1.7")


# -- GIF built by hand ------------------------------------------------------------------


def lzw_literals(indices: list[int], minimum: int) -> bytes:
    """GIF picture data that clears the table before each index, so every code is a literal (a valid stream)."""
    clear, end, size = 1 << minimum, (1 << minimum) + 1, minimum + 1
    codes = [c for i in indices for c in (clear, i)] + [end]
    value = bits = 0
    out = bytearray()
    for code in codes:
        value |= code << bits
        bits += size
        while bits >= 8:
            out.append(value & 0xFF)
            value >>= 8
            bits -= 8
    if bits:
        out.append(value)
    return bytes(out)


def gif(screen, frame, table, indices, *, transparent=None, interlaced=False, minimum=2) -> bytes:
    (sw, sh), (left, top, w, h) = screen, frame
    entries = len(table) // 3
    size_bits = max(1, (entries - 1).bit_length()) - 1
    table = table + bytes(3 * (2 << size_bits) - len(table))
    out = b"GIF89a" + struct.pack("<HHBBB", sw, sh, 0x80 | size_bits, 0, 0) + table
    if transparent is not None:
        out += b"\x21\xf9\x04" + struct.pack("<BHB", 1, 0, transparent) + b"\x00"
    out += b"\x2c" + struct.pack("<HHHHB", left, top, w, h, 0x40 if interlaced else 0)
    data = lzw_literals(indices, minimum)
    blocks = b"".join(bytes([len(data[i : i + 255])]) + data[i : i + 255] for i in range(0, len(data), 255))
    return out + bytes([minimum]) + blocks + b"\x00\x3b"


TABLE = bytes([0, 0, 0, 255, 255, 255, 189, 17, 54])


def test_a_gif_with_a_transparent_colour_on_a_larger_screen():
    picture = read_picture(gif((4, 3), (1, 1, 2, 2), TABLE, [0, 1, 2, 0], transparent=1))
    assert pixels(picture) == [[CLEAR] * 4, [CLEAR, BLACK, CLEAR, CLEAR], [CLEAR, RED, BLACK, CLEAR]]


def test_an_interlaced_gif_puts_each_stored_row_where_it_belongs():
    height = 10
    stored = [0, 8, 4, 2, 6, 1, 3, 5, 7, 9]  # rows in the order an interlaced GIF stores them
    indices = [stored[i] % 3 for i in range(height) for _ in range(2)]
    picture = read_picture(gif((2, height), (0, 0, 2, height), TABLE, indices, interlaced=True))
    colours = [BLACK, WHITE, RED]
    assert pixels(picture) == [[colours[y % 3]] * 2 for y in range(height)]


def test_damaged_or_unreadable_gifs_say_what_is_wrong():
    good = gif((2, 1), (0, 0, 2, 1), TABLE, [2, 1])
    assert pixels(read_picture(good)) == [[RED, WHITE]]
    with pytest.raises(PictureError, match="ends after 2 of its 3 pixels"):
        read_picture(gif((3, 1), (0, 0, 3, 1), TABLE, [2, 1]))
    with pytest.raises(PictureError, match="colour 5 of a table of 4"):  # three colours, padded to four
        read_picture(gif((1, 1), (0, 0, 1, 1), TABLE, [5], minimum=3))
    with pytest.raises(PictureError, match="no picture"):
        read_picture(good[: good.index(b"\x2c")] + b"\x3b")
    with pytest.raises(PictureError):
        read_picture(good[:-6])


# -- BMP built by hand ------------------------------------------------------------------


def bmp(width, height, bits, rows, *, palette=b"", compression=0, masks=b"", header=40, top_down=False) -> bytes:
    """A BMP of these packed rows, given top row first, each padded to 4 bytes here."""
    stride = (width * bits + 31) // 32 * 4
    body = b"".join(r.ljust(stride, b"\x00") for r in (rows if top_down else rows[::-1]))
    if header == 12:
        info = struct.pack("<IHHHH", 12, width, height, 1, bits)
    else:
        info = struct.pack("<IiiHHIIiiII", header, width, -height if top_down else height, 1, bits, compression,
                           len(body), 2835, 2835, 0, 0)
        if header > 40:  # the masks are inside a longer header, right after its first 40 bytes
            info, masks = (info + masks).ljust(header, b"\x00"), b""
    offset = 14 + len(info) + len(masks) + len(palette)
    return b"BM" + struct.pack("<IHHI", offset + len(body), 0, 0, offset) + info + masks + palette + body


def test_bmps_of_every_depth_bottom_up_and_top_down():
    bgr = lambda px: bytes((px[2], px[1], px[0]))  # noqa: E731
    rows = [[BLACK, RED, WHITE], [RED, WHITE, BLACK]]
    for top_down in (False, True):
        picture = read_picture(bmp(3, 2, 24, [b"".join(bgr(p) for p in r) for r in rows], top_down=top_down))
        assert pixels(picture) == rows
    palette = b"".join(bgr(p) + b"\x00" for p in (BLACK, WHITE, RED))
    assert pixels(read_picture(bmp(3, 1, 8, [bytes([0, 2, 1])], palette=palette))) == [[BLACK, RED, WHITE]]
    assert pixels(read_picture(bmp(3, 1, 4, [bytes([0x02, 0x10])], palette=palette))) == [[BLACK, RED, WHITE]]
    assert pixels(read_picture(bmp(3, 1, 1, [bytes([0b01000000])], palette=palette[:8]))) == [[BLACK, WHITE, BLACK]]
    old = b"".join(bgr(p) for p in (BLACK, WHITE))  # the OS/2 header has 3-byte palette entries
    assert pixels(read_picture(bmp(2, 1, 1, [bytes([0b10000000])], palette=old, header=12))) == [[WHITE, BLACK]]


def test_bmps_of_16_and_32_bits_with_and_without_bit_fields():
    five = struct.pack("<H", (31 << 10) | (0 << 5) | 31)  # 5-5-5: magenta
    assert pixels(read_picture(bmp(1, 1, 16, [five]))) == [[(255, 0, 255, 255)]]
    six = struct.pack("<H", (0 << 11) | (63 << 5) | 0)  # 5-6-5 by bit fields: green
    masks = struct.pack("<3I", 0xF800, 0x07E0, 0x001F)
    assert pixels(read_picture(bmp(1, 1, 16, [six], compression=3, masks=masks))) == [[(0, 255, 0, 255)]]
    garbage_alpha = bytes((54, 17, 189, 7))  # BGRX: the fourth byte means nothing
    assert pixels(read_picture(bmp(1, 1, 32, [garbage_alpha]))) == [[RED]]
    argb = struct.pack("<4I", 0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000)
    half = bytes((54, 17, 189, 128)) + bytes((0, 0, 0, 0))
    v4 = bmp(2, 1, 32, [half], compression=3, masks=argb, header=108)
    assert pixels(read_picture(v4)) == [[(189, 17, 54, 128), (0, 0, 0, 0)]]
    unset = bytes((54, 17, 189, 0)) * 2  # alpha 0 everywhere: a writer that left it unset, so opaque
    assert pixels(read_picture(bmp(2, 1, 32, [unset], compression=3, masks=argb, header=108))) == [[RED, RED]]


def test_unreadable_bmps_say_what_is_wrong():
    with pytest.raises(PictureError, match="run-length"):
        read_picture(bmp(1, 1, 8, [b"\x00"], palette=bytes(4), compression=1))
    with pytest.raises(PictureError, match="cut short"):
        read_picture(bmp(4, 4, 24, [bytes(12)] * 4)[:-10])
    with pytest.raises(PictureError, match="header of 20 bytes"):
        read_picture(b"BM" + struct.pack("<IHHII", 60, 0, 0, 54, 20) + bytes(40))


def test_a_picture_file_is_read_from_disk(tmp_path):
    path = tmp_path / "chart.gif"
    path.write_bytes(gif((2, 1), (0, 0, 2, 1), TABLE, [0, 2]))
    assert pixels(load_picture(path)) == [[BLACK, RED]]


# -- the same as Pillow -----------------------------------------------------------------


def pillow_pictures():
    Image = pytest.importorskip("PIL.Image")
    rng = random.Random(23)
    out = {}
    for w, h in ((1, 1), (7, 5), (40, 33)):
        palette = [tuple(rng.randrange(256) for _ in range(3)) + (rng.choice((0, 128, 255)),) for _ in range(6)]
        base = Image.new("RGBA", (w, h))
        base.putdata([rng.choice(palette) for _ in range(w * h)])
        for mode in ("1", "L", "LA", "RGB", "RGBA", "P"):
            im = base.convert("RGB").quantize(colors=5) if mode == "P" else base.convert(mode)
            for options in ({}, {"interlace": 1}, {"optimize": True}):
                buffer = io.BytesIO()
                im.save(buffer, "PNG", **options)
                out[f"png {mode} {options} {w}x{h}"] = buffer.getvalue()
        for colours in (2, 16, 256):
            q = Image.new("RGB", (w, h))
            q.putdata([tuple(rng.randrange(256) for _ in range(3)) for _ in range(w * h)])
            q = q.quantize(colors=colours)
            for options in ({}, {"interlace": 1}, {"transparency": 0}):
                buffer = io.BytesIO()
                q.save(buffer, "GIF", **options)
                out[f"gif {colours} {options} {w}x{h}"] = buffer.getvalue()
        for mode in ("1", "L", "P", "RGB", "RGBA"):
            im = base.convert("RGB").quantize(colors=7) if mode == "P" else base.convert(mode)
            buffer = io.BytesIO()
            im.save(buffer, "BMP")
            out[f"bmp {mode} {w}x{h}"] = buffer.getvalue()
    big = Image.new("RGB", (120, 90))
    big.putdata([tuple(rng.randrange(256) for _ in range(3)) for _ in range(120 * 90)])
    buffer = io.BytesIO()
    big.quantize(colors=256).save(buffer, "GIF")  # long enough for 12-bit codes and table resets
    out["gif 256 colours 120x90"] = buffer.getvalue()
    return Image, out


def test_pictures_pillow_writes_read_as_pillow_reads_them():
    Image, files = pillow_pictures()
    for name, data in files.items():
        mine = read_picture(data)
        theirs = Image.open(io.BytesIO(data)).convert("RGBA")
        assert (mine.width, mine.height) == theirs.size, name
        expected = theirs.tobytes()
        for i in range(0, len(expected), 4):
            if mine.rgba[i + 3] == 0 and expected[i + 3] == 0:
                continue  # a transparent pixel's colour does not matter
            assert mine.rgba[i : i + 4] == expected[i : i + 4], (name, i // 4)
