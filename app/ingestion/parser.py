import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf

BODY_TOP = 170
BODY_BOTTOM = 712
BODY_LEFT = 60
FULL_WIDTH_OVERLAP = 10
SPLIT_WORD = re.compile(r"(?<=[a-z])-\n(?=[a-z])")

Block = tuple[float, float, float, float, str, int, int]


@dataclass(frozen=True)
class PageText:
    page_number: int
    text: str


def extract_pages(path: Path) -> list[PageText]:
    try:
        document = pymupdf.open(path, filetype="pdf")
    except pymupdf.FileDataError as error:
        raise ValueError(f"{path.name} is not a PDF") from error
    with document:
        if not document.is_pdf:
            raise ValueError(f"{path.name} is not a PDF")
        return [
            PageText(page_number=page.number + 1, text=extract_body_text(page))
            for page in document
        ]


def extract_body_text(page: pymupdf.Page) -> str:
    blocks = [block for block in page.get_text("blocks") if is_body(block)]
    ordered = order_by_columns(blocks, page.rect.width / 2)
    return SPLIT_WORD.sub("", "".join(block[4] for block in ordered))


def is_body(block: Block) -> bool:
    x0, y0, _, y1 = block[:4]
    return x0 >= BODY_LEFT and y0 >= BODY_TOP and y1 <= BODY_BOTTOM


def order_by_columns(blocks: list[Block], center: float) -> list[Block]:
    def is_full_width(block: Block) -> bool:
        return block[0] < center and block[2] > center + FULL_WIDTH_OVERLAP

    dividers = [block[1] for block in blocks if is_full_width(block)]

    def reading_position(block: Block) -> tuple[int, int, float, float]:
        x0, y0 = block[:2]
        section = sum(divider <= y0 for divider in dividers)
        column = 0 if is_full_width(block) else 1 if x0 < center else 2
        return section, column, y0, x0

    return sorted(blocks, key=reading_position)
