#!/usr/bin/env python3
"""Render text to a single A4 / 600 dpi grayscale JPEG with a pure image builder.

Memory design
-------------
The page raster is the dominant allocation: A4 at 600 dpi is 4961 x 7016 px.
Rendering it as 8-bit luminance (mode ``L``) needs ~35 MB, a third of the ~104 MB
an RGB canvas needs, and JPEG output halves in size too. Black text on white
paper carries no chroma, so the grayscale raster is visually identical.

Fonts are handed to FreeType by path, and variable axes are applied through
FreeType's own variation support (``FreeTypeFont.set_variation_by_axes``) instead
of instantiating a static font with fontTools and passing it via ``BytesIO``;
that removes a second full copy of the font. ``TTFont(lazy=True)`` reads only
the table directory, so the static-font sanity check decompiles just OS/2/head.
Pass ``instantiate=True`` to opt back into fontTools instancing when the legacy
glyph data must be reproduced exactly.
"""

from __future__ import annotations

import argparse
import io
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont

DPI = 600
A4_WIDTH_MM = 210.0
A4_HEIGHT_MM = 297.0
MARGIN_MM = 25.0
JPEG_QUALITY = 85
IMAGE_MODE = "L"
SUPPORTED_SUFFIXES = ("jpg", "jpeg")


def mm_to_px(mm: float) -> int:
    return round(mm * DPI / 25.4)


def bp_to_px(size_bp: float) -> int:
    """72 bp = 1 inch, so 72 bp at 600 dpi is 600 pixels."""
    if size_bp <= 0:
        raise ValueError(f"font size must be positive, got {size_bp!r}")
    return max(1, round(size_bp * DPI / 72))


def utc_stamp() -> str:
    """ISO 8601 basic-format UTC timestamp, safe as a file name."""
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def normalize_suffix(suffix: str) -> str:
    value = suffix.lower().lstrip(".")
    if value not in SUPPORTED_SUFFIXES:
        raise ValueError(f"unsupported suffix {suffix!r}; only 'jpg' and 'jpeg' are allowed")
    return value


def read_text(text: str | Path) -> str:
    if isinstance(text, Path):
        if not text.is_file():
            raise FileNotFoundError(f"text file not found: {text}")
        return text.read_text(encoding="utf-8")
    return str(text)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _read_font_metadata(font_path: Path):
    """Return (axes, weight, italic) using lazy table loading.

    ``axes`` is ``None`` for static fonts, otherwise a list of
    ``(tag, min, max, default)`` in fvar order, i.e. the order FreeType uses.
    Only the table directory, fvar, OS/2 and head are decompiled.
    """
    font = TTFont(str(font_path), lazy=True)
    try:
        if "fvar" not in font:
            os2 = font.get("OS/2")
            weight = int(os2.usWeightClass) if os2 is not None else 400
            italic = bool(font["head"].macStyle & 0x02)
            if os2 is not None:
                italic = italic or bool(os2.fsSelection & 0x01)
            return None, weight, italic
        axes = [
            (axis.axisTag, float(axis.minValue), float(axis.maxValue), float(axis.defaultValue))
            for axis in font["fvar"].axes
        ]
        return axes, None, None
    finally:
        font.close()


def _instantiated_source(path: Path, axes, weight: int, italic: bool) -> io.BytesIO:
    """Legacy path: bake the requested instance with fontTools, hand over bytes.

    Reproduces the pre-optimisation glyph data bit for bit, at the cost of
    holding the variable font, the instance and its serialised copy at once.
    ``fontTools.varLib`` is imported here so the default path does not pay
    for it at start-up.
    """
    from fontTools.varLib.instancer import instantiateVariableFont

    font = TTFont(str(path))
    try:
        ranges = {tag: (low, high) for tag, low, high, _ in axes}
        location = {tag: default for tag, _, _, default in axes}
        if "wght" in ranges:
            location["wght"] = _clamp(float(weight), *ranges["wght"])
        elif weight != 400:
            raise ValueError("font has no wght axis; cannot apply the requested weight")
        if "ital" in ranges:
            location["ital"] = _clamp(1.0 if italic else 0.0, *ranges["ital"])
        elif "slnt" in ranges:
            location["slnt"] = _clamp(-12.0 if italic else 0.0, *ranges["slnt"])
        elif italic:
            raise ValueError("font has no ital or slnt axis; cannot apply italic")
        static = instantiateVariableFont(font, location, inplace=False)
        try:
            buffer = io.BytesIO()
            static.save(buffer)
        finally:
            static.close()
        buffer.seek(0)
        return buffer
    finally:
        font.close()


def load_font(
    font_path: str | Path,
    size_px: int,
    weight: int,
    italic: bool,
    instantiate: bool = False,
) -> ImageFont.FreeTypeFont:
    """Open the font at ``size_px`` and apply weight/italic.

    Variable fonts are positioned along their axes inside FreeType. Static fonts
    must already match the request; no synthetic styling is applied, so the
    rendered image is reproducible from the given font.

    ``instantiate=True`` falls back to baking a static instance with fontTools,
    which matches the legacy glyph data exactly but uses more memory.
    """
    path = Path(font_path)
    if not path.is_file():
        raise FileNotFoundError(f"font file not found: {path}")
    if not isinstance(weight, int) or not 1 <= weight <= 1000:
        raise ValueError(f"weight must be an integer in 1..1000, got {weight!r}")

    axes, actual_weight, actual_italic = _read_font_metadata(path)
    if axes is None:
        if abs(actual_weight - weight) > 50:
            raise ValueError(
                f"static font weight is {actual_weight}, requested {weight}; "
                "use a variable font or a matching font file"
            )
        if actual_italic != italic:
            raise ValueError(
                f"static font italic={actual_italic}, requested {italic}; "
                "use a variable font or a matching font file"
            )
        return ImageFont.truetype(str(path), size_px)

    if instantiate:
        return ImageFont.truetype(_instantiated_source(path, axes, weight, italic), size_px)

    tags = [tag for tag, _, _, _ in axes]
    ranges = {tag: (low, high) for tag, low, high, _ in axes}
    values = [default for _, _, _, default in axes]

    if "wght" in ranges:
        values[tags.index("wght")] = _clamp(float(weight), *ranges["wght"])
    elif weight != 400:
        raise ValueError("font has no wght axis; cannot apply the requested weight")

    if "ital" in ranges:
        values[tags.index("ital")] = _clamp(1.0 if italic else 0.0, *ranges["ital"])
    elif "slnt" in ranges:
        values[tags.index("slnt")] = _clamp(-12.0 if italic else 0.0, *ranges["slnt"])
    elif italic:
        raise ValueError("font has no ital or slnt axis; cannot apply italic")

    font = ImageFont.truetype(str(path), size_px)
    available = font.get_variation_axes()
    if len(available) != len(values):
        raise ValueError(
            f"FreeType exposes {len(available)} variation axes but fvar declares {len(values)}"
        )
    font.set_variation_by_axes(values)
    return font


def wrap_lines(text: str, font: ImageFont.FreeTypeFont, draw: ImageDraw.ImageDraw, max_width: int) -> list[str]:
    """Wrap on words when possible, falling back to characters for CJK/long words."""
    lines: list[str] = []
    for paragraph in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        paragraph = paragraph.expandtabs(4)
        if not paragraph:
            lines.append("")
            continue
        current = ""
        for word in paragraph.split(" "):
            trial = f"{current} {word}" if current else word
            if draw.textlength(trial, font=font) <= max_width:
                current = trial
                continue
            if current:
                lines.append(current)
                current = ""
            if draw.textlength(word, font=font) <= max_width:
                current = word
                continue
            fragment = ""
            for char in word:
                if fragment and draw.textlength(fragment + char, font=font) > max_width:
                    lines.append(fragment)
                    fragment = char
                else:
                    fragment += char
            current = fragment
        lines.append(current)
    return lines


def render_image(
    text: str | Path,
    font_path: str | Path,
    font_size_bp: float,
    weight: int = 400,
    italic: bool = False,
    instantiate: bool = False,
) -> Image.Image:
    """Pure image builder: inputs in, A4 grayscale image out, no filesystem writes."""
    content = read_text(text)
    size_px = bp_to_px(font_size_bp)
    font = load_font(font_path, size_px, weight, italic, instantiate)

    page_width, page_height = mm_to_px(A4_WIDTH_MM), mm_to_px(A4_HEIGHT_MM)
    margin = mm_to_px(MARGIN_MM)
    content_width = page_width - 2 * margin
    content_height = page_height - 2 * margin

    image = Image.new(IMAGE_MODE, (page_width, page_height), "white")
    try:
        draw = ImageDraw.Draw(image)
        lines = wrap_lines(content, font, draw, content_width)

        ascent, descent = font.getmetrics()
        line_height = max(1, ascent + descent)
        if len(lines) * line_height > content_height:
            raise ValueError(
                f"text needs {len(lines)} lines but only {content_height // line_height} "
                "fit inside the 25 mm margins"
            )
        for index, line in enumerate(lines):
            draw.text(
                (margin, margin + index * line_height),
                line,
                font=font,
                fill="black",
                anchor="lt",
            )
    except BaseException:
        image.close()
        raise
    return image


def render(
    text: str | Path,
    font_path: str | Path,
    font_size_bp: float,
    output_dir: str | Path,
    weight: int = 400,
    italic: bool = False,
    output_name: str | None = None,
    suffix: str = "jpg",
    instantiate: bool = False,
) -> Path:
    """Render text and write exactly one JPEG; return its path."""
    suffix = normalize_suffix(suffix)  # validate before any rendering work

    name = utc_stamp() if output_name is None else Path(output_name).name
    if not name or name in (".", ".."):
        raise ValueError(f"invalid output name: {output_name!r}")
    for extension in SUPPORTED_SUFFIXES:
        old = "." + extension
        if name.lower().endswith(old):
            name = name[: -len(old)]
            break

    target = Path(output_dir) / f"{name}.{suffix}"
    image = render_image(text, font_path, font_size_bp, weight, italic, instantiate)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        # Pillow supports 4:4:4 / 4:2:2 / 4:2:0 sampling, not 4:2:1, so no
        # subsampling argument is passed; libjpeg's default is used.
        image.save(target, format="JPEG", quality=JPEG_QUALITY, dpi=(DPI, DPI))
    finally:
        image.close()
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--text", help="literal text to render")
    source.add_argument("--text-file", type=Path, help="UTF-8 text file to render")
    parser.add_argument("--font", required=True, type=Path, help="font file path")
    parser.add_argument("--font-size", required=True, type=float, help="size in bp; 72 bp = 1 inch")
    parser.add_argument("--weight", type=int, default=400, help="font weight (variable fonts only unless it matches)")
    parser.add_argument("--italic", action="store_true", help="use italic/oblique instance")
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--name", help="output file name without suffix; defaults to UTC timestamp")
    parser.add_argument("--suffix", default="jpg", choices=SUPPORTED_SUFFIXES)
    parser.add_argument(
        "--instantiate",
        action="store_true",
        help="bake variable axes with fontTools instead of FreeType's native variations; "
        "reproduces the legacy glyph data exactly but uses more memory",
    )
    args = parser.parse_args(argv)

    try:
        target = render(
            args.text if args.text is not None else args.text_file,
            args.font,
            args.font_size,
            args.output_dir,
            args.weight,
            args.italic,
            args.name,
            args.suffix,
            args.instantiate,
        )
    except (ValueError, FileNotFoundError) as error:
        parser.error(str(error))
    print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
