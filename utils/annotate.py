"""Marks an issue on a screenshot: red boxes on the problem area and a caption strip below the picture."""
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

RED = "#D00000"


def _font(size, bold=False):
    try:
        return ImageFont.truetype("arialbd.ttf" if bold else "arial.ttf", size)
    except OSError:
        return ImageFont.load_default(size)


def _wrap(text, font, width):
    lines = []
    for paragraph in str(text).splitlines():
        line = ""
        for word in paragraph.split():
            while font.getlength(word) > width:  # one long word, e.g. a URL
                cut = next(i for i in range(len(word), 0, -1) if font.getlength(word[:i]) <= width)
                lines += [line] if line else []
                lines.append(word[:cut])
                line, word = "", word[cut:]
            joined = f"{line} {word}".strip()
            if font.getlength(joined) > width:
                lines.append(line)
                joined = word
            line = joined
        lines.append(line)
    return lines[:4] or ["-"]


def mark_issue(png, boxes, title, details):
    """PNG bytes in, marked PNG bytes out. boxes: (left, top, right, bottom) in pixels.

    details: {"Expected": "...", "Actual": "..."}. The strip is added below, so it hides nothing.
    """
    shot = Image.open(BytesIO(png)).convert("RGB")
    big, bold, normal = _font(19, True), _font(15, True), _font(15)
    pad, label_width = 16, 90
    rows = [(k, _wrap(v, normal, shot.width - 2 * pad - label_width)) for k, v in details.items()]
    title_lines = _wrap(title, big, shot.width - 2 * pad)
    height = 2 * pad + 26 * len(title_lines) + sum(20 * len(lines) + 6 for _, lines in rows)

    image = Image.new("RGB", (shot.width, shot.height + height), "#FFF1F1")
    image.paste(shot, (0, 0))
    draw = ImageDraw.Draw(image)
    for left, top, right, bottom in boxes:
        left, top = max(left - 5, 1), max(top - 5, 1)
        right, bottom = min(right + 5, shot.width - 2), min(bottom + 5, shot.height - 2)
        if right > left and bottom > top:
            draw.rectangle((left, top, right, bottom), outline=RED, width=4)
    draw.rectangle((0, shot.height, shot.width, shot.height + 4), fill=RED)
    y = shot.height + pad
    for line in title_lines:
        draw.text((pad, y), line, font=big, fill=RED)
        y += 26
    for label, lines in rows:
        draw.text((pad, y), label, font=bold, fill="#222222")
        for line in lines:
            draw.text((pad + label_width, y), line, font=normal, fill="#222222")
            y += 20
        y += 6
    out = BytesIO()
    image.save(out, "PNG", optimize=True)
    return out.getvalue()
