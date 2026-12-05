from ..engine import assets


def wrap_text(string: str, size: int, width: int, font=None) -> list[str]:
    """Zawija tekst do podanej szerokości w pikselach."""
    font = font or assets.font(size)
    lines: list[str] = []
    for paragraph in string.split("\n"):
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}".strip()
            if line and assets.text_width(candidate, font) > width:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
    return lines
