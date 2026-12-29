from app.ingestion.chunker import SectionChunk, split_by_section
from app.ingestion.parser import PageText

APPLICABILITY = (
    "§ 164.104\n"
    "Applicability. \n"
    "(a) Except as otherwise provided, the \n"
    "standards, requirements, and implementation specifications adopted under \n"
    "this part apply to the following entities: \n"
    "(1) A health plan. \n"
    "(2) A health care clearinghouse. \n"
)

ORGANIZATIONAL = (
    "§ 164.105\n"
    "Organizational requirements. \n"
    "(a)(1) Standard: Health care component. \n"
    "If a covered entity is a hybrid entity, \n"
    "the requirements of this part, other \n"
    "than the requirements of this section, \n"
    "§§ 164.314, and 164.504, apply only to the \n"
    "health care component(s) of the entity. \n"
)


def test_each_section_becomes_one_chunk() -> None:
    chunks = split_by_section([PageText(2, APPLICABILITY + ORGANIZATIONAL)])

    assert chunks == [
        SectionChunk("164.104", APPLICABILITY.strip(), 2),
        SectionChunk("164.105", ORGANIZATIONAL.strip(), 2),
    ]


def test_mention_at_the_start_of_a_line_is_not_a_heading() -> None:
    text = (
        "§ 164.306\n"
        "Security standards: General rules. \n"
        "(c) Standards. A covered entity must comply with the standards in \n"
        "§ 164.308, § 164.310, § 164.312, § 164.314, or \n"
        "§ 164.316. \n"
        "§ 164.105(a)(2)(iii)(D). \n"
    )

    chunks = split_by_section([PageText(5, text)])

    assert [chunk.section for chunk in chunks] == ["164.306"]


def test_text_outside_sections_has_no_section() -> None:
    preamble = (
        "PART 164—SECURITY AND PRIVACY \n"
        "Subpart A—General Provisions \n"
        "Sec. \n"
        "164.102\n"
        "Statutory basis. \n"
    )

    chunks = split_by_section([PageText(1, preamble + APPLICABILITY)])

    assert chunks[0] == SectionChunk(None, preamble.strip(), 1)
    assert chunks[1].section == "164.104"


def test_subpart_heading_ends_the_current_section() -> None:
    subpart = (
        "Subpart C—Security Standards for the Protection of Electronic Protected \n"
        "AUTHORITY: 42 U.S.C. 1320d–2 and 1320d–4; \n"
    )

    chunks = split_by_section([PageText(5, APPLICABILITY + subpart)])

    assert [chunk.section for chunk in chunks] == ["164.104", None]
    assert chunks[1].text == subpart.strip()


def test_section_spanning_pages_is_cited_at_its_first_page() -> None:
    pages = [
        PageText(3, "§ 164.104\nApplicability. \n(a) Except as otherwise provided, \n"),
        PageText(4, "this part applies. \n"),
    ]

    chunks = split_by_section(pages)

    assert len(chunks) == 1
    assert chunks[0].page == 3
    assert chunks[0].text.endswith("this part applies.")


def test_long_section_is_split_between_paragraphs_and_keeps_its_heading() -> None:
    first = "(a) Except as otherwise provided, the standards apply to: \n"
    second = "(b) Where provided, the standards apply to a business associate. \n"
    pages = [
        PageText(3, "§ 164.104\nApplicability. \n" + first),
        PageText(4, second),
    ]

    chunks = split_by_section(pages, max_chars=110)

    assert chunks == [
        SectionChunk("164.104", f"§ 164.104\nApplicability. \n{first}".strip(), 3),
        SectionChunk("164.104", f"§ 164.104\nApplicability. \n{second}".strip(), 4),
    ]


def test_paragraph_longer_than_the_limit_is_split_between_lines() -> None:
    lines = [f"line {number} of a very long paragraph \n" for number in range(10)]
    text = "§ 164.104\nApplicability. \n" + "".join(lines)

    chunks = split_by_section([PageText(1, text)], max_chars=120)

    assert len(chunks) > 1
    assert all(len(chunk.text) <= 120 for chunk in chunks)
    assert all(chunk.section == "164.104" for chunk in chunks)
    assert all(line.strip() in "".join(c.text for c in chunks) for line in lines)


def test_no_pages_produce_no_chunks() -> None:
    assert split_by_section([]) == []
