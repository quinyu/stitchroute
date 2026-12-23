"""Read GIF, PNG and BMP pictures into RGBA pixels, with the standard library alone (SPEC amendment 23).

A chart drawn one pixel a cross is small and has few colours, so these readers aim at being right and saying
plainly what they cannot read, not at speed:

- PNG: every colour type (grey, RGB, palette, grey with alpha, RGBA), every bit depth (1, 2, 4, 8, 16), Adam7
  interlacing and ``tRNS`` transparency; check sums are checked and the image data is inflated no further than
  the picture needs. 16-bit samples keep their high byte.
- GIF: the first picture of the file (87a or 89a), with its local or the global colour table, interlacing and the
  transparent colour of a graphic control extension; the logical screen outside that picture is transparent.
- BMP: uncompressed, 1, 4 and 8 bits with a palette, 16, 24 and 32 bits, bit fields (masks) included; rows bottom
  up or top down. A 32-bit picture without an alpha mask is opaque, and so is one whose alpha is 0 everywhere
  (writers that leave the byte unset). Run-length compressed BMP is refused.

:func:`read_picture` tells the format from the file's first bytes; anything else raises :class:`PictureError`.
"""

from __future__ import annotations

import os
import struct
import zlib
from dataclasses import dataclass

from stitchroute.core.errors import StitchrouteError

#: The largest side of a picture read, in pixels: a chart pixel is a cell, and no grid is larger
#: (:data:`stitchroute.core.model.MAX_GRID_SIZE`).
MAX_SIDE = 2000

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
GIF_SIGNATURES = (b"GIF87a", b"GIF89a")
BMP_SIGNATURE = b"BM"


class PictureError(StitchrouteError, ValueError):
    """A file that is not a picture this module can read, or a damaged one."""


@dataclass(frozen=True)
class Picture:
    """``width`` x ``height`` pixels as RGBA bytes, row by row from the top left (4 bytes a pixel)."""

    width: int
    height: int
    rgba: bytes

    def __post_init__(self) -> None:
        if len(self.rgba) != self.width * self.height * 4:
            raise ValueError(f"{self.width} x {self.height} pixels need {self.width * self.height * 4} bytes")

    def pixel(self, x: int, y: int) -> tuple[int, int, int, int]:
        """The ``(r, g, b, a)`` of pixel ``(x, y)``."""
        i = (y * self.width + x) * 4
        r, g, b, a = self.rgba[i : i + 4]
        return (r, g, b, a)


def read_picture(data: bytes) -> Picture:
    """The picture in ``data``, a whole GIF, PNG or BMP file."""
    if data.startswith(PNG_SIGNATURE):
        return read_png(data)
    if data[:6] in GIF_SIGNATURES:
        return read_gif(data)
    if data.startswith(BMP_SIGNATURE):
        return read_bmp(data)
    raise PictureError("not a GIF, PNG or BMP picture (the file does not start like one)")


def load_picture(path: str | os.PathLike[str]) -> Picture:
    """The picture in the file at ``path``; raises :class:`OSError` if it cannot be read."""
    with open(path, "rb") as handle:
        return read_picture(handle.read())


def _check_size(width: int, height: int, what: str) -> None:
    if not (1 <= width <= MAX_SIDE and 1 <= height <= MAX_SIDE):
        raise PictureError(f"the {what} is {width} x {height} pixels; a chart can be 1 to {MAX_SIDE} on each side")


# -- PNG -------------------------------------------------------------------

#: Allowed bit depths for each PNG colour type, and its channels.
_PNG_DEPTHS = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
_PNG_CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
#: The seven Adam7 passes: first column and row, column and row steps.
_ADAM7 = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))


def read_png(data: bytes) -> Picture:
    """The picture in a PNG file."""
    if not data.startswith(PNG_SIGNATURE):
        raise PictureError("not a PNG file")
    pos = len(PNG_SIGNATURE)
    header = palette = transparency = None
    idat: list[bytes] = []
    while True:
        if pos + 8 > len(data):
            raise PictureError("the PNG ends before its last chunk (IEND): the file is cut short")
        length, kind = struct.unpack(">I4s", data[pos : pos + 8])
        end = pos + 12 + length
        if end > len(data):
            raise PictureError(f"the PNG's {kind.decode('latin-1')} chunk is cut short")
        body = data[pos + 8 : pos + 8 + length]
        if zlib.crc32(kind + body) != struct.unpack(">I", data[end - 4 : end])[0]:
            raise PictureError(f"the PNG's {kind.decode('latin-1')} chunk is damaged (its check sum does not match)")
        pos = end
        if header is None and kind != b"IHDR":
            raise PictureError("the PNG does not start with its header chunk (IHDR)")
        if kind == b"IHDR":
            if length != 13:
                raise PictureError("the PNG's header chunk (IHDR) has the wrong length")
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = body
        elif kind == b"tRNS":
            transparency = body
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
        elif not kind[0] & 0x20:  # an upper-case first letter: a chunk a reader must understand
            raise PictureError(f"the PNG has a {kind.decode('latin-1')} chunk, which this reader does not know")
    width, height, depth, colour_type, compression, filtering, interlace = header
    _check_size(width, height, "PNG")
    if colour_type not in _PNG_DEPTHS or depth not in _PNG_DEPTHS[colour_type]:
        raise PictureError(f"the PNG has colour type {colour_type} at bit depth {depth}, which PNG does not allow")
    if compression != 0 or filtering != 0 or interlace not in (0, 1):
        raise PictureError("the PNG uses a compression, filter or interlace method PNG does not define")
    if colour_type == 3 and palette is None:
        raise PictureError("the PNG is drawn in palette colours but has no palette (PLTE)")
    channels = _PNG_CHANNELS[colour_type]
    passes = [(0, 0, 1, 1)] if interlace == 0 else _ADAM7
    sizes = [((width - x0 + dx - 1) // dx, (height - y0 + dy - 1) // dy) for x0, y0, dx, dy in passes]
    stride = [(w * channels * depth + 7) // 8 for w, _ in sizes]
    expected = sum(h * (1 + s) for (w, h), s in zip(sizes, stride) if w and h)
    inflater = zlib.decompressobj()
    try:
        raw = inflater.decompress(b"".join(idat), expected)
    except zlib.error as exc:
        raise PictureError(f"the PNG's image data is damaged ({exc})") from None
    if len(raw) < expected:
        raise PictureError("the PNG's image data is shorter than its picture")
    out = bytearray(width * height * 4)
    to_rgba = _png_converter(colour_type, depth, palette, transparency)
    offset = 0
    bpp = max(1, channels * depth // 8)
    for (x0, y0, dx, dy), (w, h), s in zip(passes, sizes, stride):
        if not (w and h):
            continue
        previous = bytearray(s)
        for row in range(h):
            kind = raw[offset]
            line = bytearray(raw[offset + 1 : offset + 1 + s])
            offset += 1 + s
            _unfilter(kind, line, previous, bpp)
            previous = line
            y = y0 + row * dy
            for column, rgba in enumerate(to_rgba(line, w)):
                i = (y * width + x0 + column * dx) * 4
                out[i : i + 4] = rgba
    return Picture(width, height, bytes(out))


def _unfilter(kind: int, line: bytearray, previous: bytearray, bpp: int) -> None:
    """Undo one PNG scanline filter in place."""
    n = len(line)
    if kind == 0:
        return
    if kind == 1:
        for i in range(bpp, n):
            line[i] = (line[i] + line[i - bpp]) & 0xFF
    elif kind == 2:
        for i in range(n):
            line[i] = (line[i] + previous[i]) & 0xFF
    elif kind == 3:
        for i in range(n):
            left = line[i - bpp] if i >= bpp else 0
            line[i] = (line[i] + ((left + previous[i]) >> 1)) & 0xFF
    elif kind == 4:
        for i in range(n):
            a = line[i - bpp] if i >= bpp else 0
            b = previous[i]
            c = previous[i - bpp] if i >= bpp else 0
            p = a + b - c
            pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
            line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 0xFF
    else:
        raise PictureError(f"the PNG's image data has an unknown row filter ({kind})")


def _samples(line: bytearray, count: int, depth: int) -> list[int]:
    """The first ``count`` samples of a scanline, at ``depth`` bits each (big-endian)."""
    if depth == 8:
        return list(line[:count])
    if depth == 16:
        return [(line[2 * i] << 8) | line[2 * i + 1] for i in range(count)]
    per_byte = 8 // depth
    mask = (1 << depth) - 1
    return [(line[i // per_byte] >> (8 - depth * (i % per_byte + 1))) & mask for i in range(count)]


def _png_converter(colour_type: int, depth: int, palette: bytes | None, transparency: bytes | None):
    """A function from a scanline and its width to that row's RGBA pixels."""
    channels = _PNG_CHANNELS[colour_type]
    top = (1 << depth) - 1

    def to8(value: int) -> int:
        return value >> 8 if depth == 16 else value * 255 // top

    if colour_type == 3:
        entries = len(palette) // 3
        alphas = transparency or b""

        def convert(line: bytearray, w: int):
            result = []
            for index in _samples(line, w, depth):
                if index >= entries:
                    raise PictureError(f"a PNG pixel uses palette colour {index} of {entries}")
                alpha = alphas[index] if index < len(alphas) else 255
                result.append(bytes((*palette[3 * index : 3 * index + 3], alpha)))
            return result

        return convert
    key = None
    if transparency is not None and colour_type in (0, 2):
        values = struct.unpack(f">{len(transparency) // 2}H", transparency[: len(transparency) // 2 * 2])
        key = values[:1] if colour_type == 0 else values[:3]

    def convert(line: bytearray, w: int):
        samples = _samples(line, w * channels, depth)
        result = []
        for i in range(w):
            pixel = samples[i * channels : (i + 1) * channels]
            if colour_type in (0, 4):
                grey = to8(pixel[0])
                rgb = (grey, grey, grey)
            else:
                rgb = tuple(to8(v) for v in pixel[:3])
            if colour_type in (4, 6):
                alpha = to8(pixel[-1])
            else:
                alpha = 0 if key is not None and tuple(pixel) == key else 255
            result.append(bytes((*rgb, alpha)))
        return result

    return convert


# -- GIF -------------------------------------------------------------------


def read_gif(data: bytes) -> Picture:
    """The first picture of a GIF file, on its logical screen (transparent outside the picture)."""
    if data[:6] not in GIF_SIGNATURES:
        raise PictureError("not a GIF file")
    if len(data) < 13:
        raise PictureError("the GIF is cut short")
    screen_width, screen_height, flags = struct.unpack("<HHB", data[6:11])
    pos = 13
    global_table = None
    if flags & 0x80:
        size = 3 * (2 << (flags & 7))
        global_table = data[pos : pos + size]
        pos += size
    transparent = None
    while pos < len(data):
        block = data[pos]
        pos += 1
        if block == 0x21:  # an extension: only the graphic control extension matters here
            if pos >= len(data):
                break
            label = data[pos]
            body, pos = _sub_blocks(data, pos + 1)
            if label == 0xF9 and len(body) >= 4:
                transparent = body[3] if body[0] & 1 else None
        elif block == 0x2C:
            if pos + 9 > len(data):
                break
            left, top, w, h, image_flags = struct.unpack("<HHHHB", data[pos : pos + 9])
            pos += 9
            table = global_table
            if image_flags & 0x80:
                size = 3 * (2 << (image_flags & 7))
                table = data[pos : pos + size]
                pos += size
            if not table:
                raise PictureError("the GIF has no colour table for its picture")
            if pos >= len(data):
                break
            minimum = data[pos]
            stream, pos = _sub_blocks(data, pos + 1)
            width, height = max(screen_width, left + w), max(screen_height, top + h)
            _check_size(width, height, "GIF")
            if w == 0 or h == 0:
                return Picture(width, height, bytes(width * height * 4))
            indices = _lzw_decode(stream, minimum, w * h)
            rows = _gif_rows(h) if image_flags & 0x40 else range(h)
            entries = len(table) // 3
            out = bytearray(width * height * 4)
            colours = [bytes((*table[3 * i : 3 * i + 3], 255)) for i in range(entries)]
            if transparent is not None and transparent < entries:
                colours[transparent] = bytes(4)
            for source, y in enumerate(rows):
                for x in range(w):
                    index = indices[source * w + x]
                    if index >= entries:
                        raise PictureError(f"a GIF pixel uses colour {index} of a table of {entries}")
                    i = ((top + y) * width + left + x) * 4
                    out[i : i + 4] = colours[index]
            return Picture(width, height, bytes(out))
        elif block == 0x3B:
            break
        else:
            raise PictureError(f"the GIF has a block of unknown kind (0x{block:02x}): the file is damaged")
    raise PictureError("the GIF has no picture in it, or is cut short before its picture")


def _sub_blocks(data: bytes, pos: int) -> tuple[bytes, int]:
    """The data of the sub-blocks starting at ``pos`` (each a length byte and that many bytes, ending with an
    empty one), and the position after them."""
    parts = []
    while pos < len(data):
        size = data[pos]
        pos += 1
        if size == 0:
            return b"".join(parts), pos
        parts.append(data[pos : pos + size])
        pos += size
    raise PictureError("the GIF is cut short inside a block")


def _gif_rows(height: int) -> list[int]:
    """The row each stored row of an interlaced GIF picture belongs on, in stored order."""
    return [y for start, step in ((0, 8), (4, 8), (2, 4), (1, 2)) for y in range(start, height, step)]


def _lzw_decode(stream: bytes, minimum: int, count: int) -> bytes:
    """The first ``count`` colour indices in a GIF picture's LZW data (variable-length codes, low bits first)."""
    if not 1 <= minimum <= 11:
        raise PictureError(f"the GIF's picture data starts with a code size of {minimum}, which GIF does not allow")
    clear, end = 1 << minimum, (1 << minimum) + 1
    base = [bytes((i,)) for i in range(clear)] + [b"", b""]
    table = list(base)
    size = minimum + 1
    previous = None
    out = bytearray()
    bits = buffer = 0
    for byte in stream:
        buffer |= byte << bits
        bits += 8
        while bits >= size:
            code = buffer & ((1 << size) - 1)
            buffer >>= size
            bits -= size
            if code == clear:
                table = list(base)
                size = minimum + 1
                previous = None
                continue
            if code == end:
                return _enough(out, count)
            if previous is None:
                if code >= clear:
                    raise PictureError("the GIF's picture data is damaged (it starts with an unknown code)")
                entry = table[code]
            else:
                if code < len(table):
                    entry = table[code]
                    new = previous + entry[:1]
                elif code == len(table):
                    entry = new = previous + previous[:1]
                else:
                    raise PictureError("the GIF's picture data is damaged (a code it has not defined)")
                if len(table) < 4096:
                    table.append(new)
                    if len(table) == 1 << size and size < 12:
                        size += 1
            out += entry
            previous = entry
            if len(out) >= count:
                return bytes(out[:count])
    return _enough(out, count)


def _enough(out: bytearray, count: int) -> bytes:
    if len(out) < count:
        raise PictureError(f"the GIF's picture data ends after {len(out)} of its {count} pixels")
    return bytes(out[:count])


# -- BMP -------------------------------------------------------------------


def read_bmp(data: bytes) -> Picture:
    """The picture in an uncompressed BMP file."""
    if not data.startswith(BMP_SIGNATURE) or len(data) < 26:
        raise PictureError("not a BMP file, or one cut short")
    offset, header_size = struct.unpack("<II", data[10:18])
    if header_size == 12:  # the old OS/2 header
        width, height, _planes, bits = struct.unpack("<HHHH", data[18:26])
        compression = used = 0
        entry = 3
    elif header_size >= 40 and len(data) >= 14 + header_size:
        width, height, _planes, bits, compression, _size, _x, _y, used, _important = struct.unpack(
            "<iiHHIIiiII", data[18:54]
        )
        entry = 4
    else:
        raise PictureError(f"the BMP has a header of {header_size} bytes, which this reader does not know")
    top_down = height < 0
    height = abs(height)
    _check_size(width, height, "BMP")
    if compression in (1, 2):
        raise PictureError("the BMP is run-length compressed; save it uncompressed, or as PNG or GIF")
    if compression not in (0, 3, 6):
        raise PictureError(f"the BMP uses compression {compression} (an embedded JPEG or PNG?), which is not read")
    if bits not in (1, 4, 8, 16, 24, 32):
        raise PictureError(f"the BMP has {bits} bits a pixel, which this reader does not know")
    masks = None
    if compression in (3, 6):
        count = 4 if compression == 6 or header_size >= 56 else 3
        masks = list(struct.unpack(f"<{count}I", data[54 : 54 + 4 * count]))  # in the header, or just after it
        if len(masks) == 3:
            masks.append(0)
    elif bits == 16:
        masks = [0x7C00, 0x03E0, 0x001F, 0]
    elif bits == 32:
        masks = [0x00FF0000, 0x0000FF00, 0x000000FF, 0]
    palette = None
    if bits <= 8:
        start = 14 + header_size
        entries = used or 1 << bits
        table = data[start : start + entry * entries]
        starts = range(0, len(table) - entry + 1, entry)
        palette = [bytes((table[i + 2], table[i + 1], table[i], 255)) for i in starts]
    stride = (width * bits + 31) // 32 * 4
    if offset + stride * height > len(data):
        raise PictureError("the BMP's pixels are cut short")
    out = bytearray(width * height * 4)
    alpha_seen = False
    for row in range(height):
        y = row if top_down else height - 1 - row
        line = data[offset + row * stride : offset + (row + 1) * stride]
        for x in range(width):
            if palette is not None:
                per_byte = 8 // bits
                index = (line[x // per_byte] >> (8 - bits * (x % per_byte + 1))) & ((1 << bits) - 1)
                if index >= len(palette):
                    raise PictureError(f"a BMP pixel uses palette colour {index} of {len(palette)}")
                rgba = palette[index]
            elif bits == 24:
                b, g, r = line[3 * x : 3 * x + 3]
                rgba = bytes((r, g, b, 255))
            else:
                size = bits // 8
                value = int.from_bytes(line[size * x : size * (x + 1)], "little")
                r, g, b, a = (_masked(value, mask) for mask in masks)
                if masks[3]:
                    alpha_seen = alpha_seen or a > 0
                else:
                    a = 255
                rgba = bytes((r, g, b, a))
            i = (y * width + x) * 4
            out[i : i + 4] = rgba
    if masks is not None and masks[3] and not alpha_seen:  # alpha left at 0 by the writer: an opaque picture
        out[3::4] = b"\xff" * (width * height)
    return Picture(width, height, bytes(out))


def _masked(value: int, mask: int) -> int:
    """The channel ``mask`` picks out of ``value``, scaled to 0-255."""
    if not mask:
        return 0
    shift = (mask & -mask).bit_length() - 1
    top = mask >> shift
    return ((value & mask) >> shift) * 255 // top
