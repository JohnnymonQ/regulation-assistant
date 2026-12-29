import re
from dataclasses import dataclass

from app.ingestion.parser import PageText

MAX_CHARS = 4000
SECTION_HEADING = re.compile(r"§ (\d+\.\d+)")
OUTSIDE_HEADING = re.compile(r"(PART \d+|Subpart [A-Z](—| \[)|APPENDIX [A-Z] TO )")
PARAGRAPH_START = re.compile(r"\((?:[a-z]|[A-Z]|\d{1,2}|[ivx]+)\)")
SENTENCE_END = (".", ";", ":", "—", "]", "; or", "; and")


@dataclass(frozen=True)
class SectionChunk:
    section: str | None
    text: str
    page: int


@dataclass(frozen=True)
class Line:
    page: int
    text: str


def split_by_section(
    pages: list[PageText], max_chars: int = MAX_CHARS
) -> list[SectionChunk]:
    return [
        chunk
        for section, lines in group_by_section(to_lines(pages))
        for chunk in split_group(section, lines, max_chars)
    ]


def to_lines(pages: list[PageText]) -> list[Line]:
    return [
        Line(page.page_number, text)
        for page in pages
        for text in page.text.splitlines(keepends=True)
        if text.strip()
    ]


def group_by_section(lines: list[Line]) -> list[tuple[str | None, list[Line]]]:
    groups: list[tuple[str | None, list[Line]]] = []
    for index, line in enumerate(lines):
        heading = match_section_heading(lines, index)
        leaves_section = (
            bool(groups)
            and groups[-1][0] is not None
            and OUTSIDE_HEADING.match(line.text) is not None
        )
        if heading or leaves_section or not groups:
            groups.append((heading, []))
        groups[-1][1].append(line)
    return groups


def match_section_heading(lines: list[Line], index: int) -> str | None:
    match = SECTION_HEADING.fullmatch(lines[index].text.strip())
    has_title = index + 1 < len(lines) and lines[index + 1].text[0].isupper()
    return match.group(1) if match and has_title else None


def split_group(
    section: str | None, lines: list[Line], max_chars: int
) -> list[SectionChunk]:
    if len(join(lines)) <= max_chars:
        return [SectionChunk(section, join(lines), lines[0].page)]

    heading = heading_lines(lines) if section else []
    prefix = "".join(line.text for line in heading)
    body = lines[len(heading) :]
    parts = pack(paragraphs(body), max_chars - len(prefix))
    return [
        SectionChunk(section, (prefix + join(part)).strip(), part[0].page)
        for part in parts
    ]


def join(lines: list[Line]) -> str:
    return "".join(line.text for line in lines).strip()


def heading_lines(lines: list[Line]) -> list[Line]:
    for index, line in enumerate(lines[1:], start=1):
        if line.text.rstrip().endswith("."):
            return lines[: index + 1]
    return lines[:1]


def paragraphs(lines: list[Line]) -> list[list[Line]]:
    result: list[list[Line]] = []
    for line in lines:
        starts_paragraph = not result or (
            PARAGRAPH_START.match(line.text) is not None
            and result[-1][-1].text.rstrip().endswith(SENTENCE_END)
        )
        if starts_paragraph:
            result.append([])
        result[-1].append(line)
    return result


def pack(units: list[list[Line]], limit: int) -> list[list[Line]]:
    parts: list[list[Line]] = []
    size = 0
    for unit in units:
        length = sum(len(line.text) for line in unit)
        pieces = [unit] if length <= limit else [[line] for line in unit]
        for piece in pieces:
            piece_length = sum(len(line.text) for line in piece)
            if not parts or size + piece_length > limit:
                parts.append([])
                size = 0
            parts[-1].extend(piece)
            size += piece_length
    return parts
