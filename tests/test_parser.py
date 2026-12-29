from pathlib import Path

import pymupdf
import pytest

from app.ingestion.parser import PageText, extract_pages

Placement = tuple[float, float, str]


def make_pdf(path: Path, pages: list[list[Placement]]) -> Path:
    with pymupdf.open() as document:
        for placements in pages:
            page = document.new_page(width=612, height=792)
            for x, y, text in placements:
                page.insert_text((x, y), text)
        document.save(path)
    return path


def extract_single_page(tmp_path: Path, placements: list[Placement]) -> str:
    path = make_pdf(tmp_path / "sample.pdf", [placements])
    return extract_pages(path)[0].text


def test_pages_are_numbered_from_one_in_document_order(tmp_path: Path) -> None:
    path = make_pdf(
        tmp_path / "sample.pdf",
        [[(140, 300, "first page")], [(140, 300, "second page")]],
    )

    assert extract_pages(path) == [
        PageText(page_number=1, text="first page\n"),
        PageText(page_number=2, text="second page\n"),
    ]


def test_empty_page_is_kept_so_numbering_stays_correct(tmp_path: Path) -> None:
    path = make_pdf(tmp_path / "sample.pdf", [[], [(140, 300, "after a blank")]])

    pages = extract_pages(path)

    assert [page.page_number for page in pages] == [1, 2]
    assert pages[0].text == ""


def test_header_footer_and_margin_text_are_removed(tmp_path: Path) -> None:
    text = extract_single_page(
        tmp_path,
        [
            (140, 166, "running header"),
            (140, 300, "body"),
            (300, 727, "673"),
            (30, 772, "VerDate footer"),
            (18, 500, "margin"),
        ],
    )

    assert text == "body\n"


def test_left_column_is_read_before_right_column(tmp_path: Path) -> None:
    text = extract_single_page(
        tmp_path,
        [
            (320, 200, "right top"),
            (140, 400, "left bottom"),
            (140, 200, "left top"),
            (320, 400, "right bottom"),
        ],
    )

    assert text == "left top\nleft bottom\nright top\nright bottom\n"


def test_full_width_block_separates_column_sections(tmp_path: Path) -> None:
    heading = "A full width table heading that crosses both columns of this page"
    text = extract_single_page(
        tmp_path,
        [
            (320, 200, "right above"),
            (140, 250, "left above"),
            (140, 350, heading),
            (320, 450, "right below"),
            (140, 500, "left below"),
        ],
    )

    assert text == f"left above\nright above\n{heading}\nleft below\nright below\n"


def test_word_split_at_line_end_is_rejoined(tmp_path: Path) -> None:
    text = extract_single_page(tmp_path, [(140, 300, "are adopt-\ned here")])

    assert text == "are adopted here\n"


def test_hyphen_before_uppercase_or_digit_is_kept(tmp_path: Path) -> None:
    text = extract_single_page(tmp_path, [(140, 300, "non-\nFederal and sub-\n2")])

    assert text == "non-\nFederal and sub-\n2\n"


def test_file_that_is_not_a_pdf_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "notes.txt"
    path.write_text("plain text")

    with pytest.raises(ValueError, match="not a PDF"):
        extract_pages(path)
