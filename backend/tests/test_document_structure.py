from backend.app.schemas.common_document import (
    CommonDocument,
    DocumentElement,
    DocumentMetadata,
    ElementSource,
    ElementType,
)
from backend.app.services.document_structure import DefaultStructureAnalyzer, analyze_document


def make_document(elements: list[DocumentElement]) -> CommonDocument:
    return CommonDocument(
        metadata=DocumentMetadata(filename="notes.pdf", format="pdf"), elements=elements
    )


def element(
    index: int,
    content: str,
    *,
    element_type: ElementType = ElementType.UNKNOWN,
    section_path: list[str] | None = None,
    metadata: dict | None = None,
    source: ElementSource | None = None,
) -> DocumentElement:
    return DocumentElement(
        element_index=index,
        element_type=element_type,
        content=content,
        section_path=section_path or [],
        metadata=metadata or {},
        source=source or ElementSource(),
    )


def test_empty_document_is_returned_unchanged() -> None:
    document = make_document([])

    result = analyze_document(document)

    assert result == document
    assert result is not document


def test_unknown_elements_are_not_guessed_from_text() -> None:
    document = make_document(
        [
            element(0, "AN IMPORTANT TITLE"),
            element(1, "Short."),
            element(2, "Another very long line " * 20),
        ]
    )

    result = analyze_document(document)

    assert [item.element_type for item in result.elements] == [ElementType.UNKNOWN] * 3
    assert [item.section_path for item in result.elements] == [[], [], []]


def test_existing_heading_and_section_paths_are_preserved() -> None:
    document = make_document(
        [
            element(0, "Chapter", element_type=ElementType.HEADING, section_path=["Existing"]),
            element(1, "Text", section_path=["Existing", "Subsection"]),
        ]
    )

    result = analyze_document(document)

    assert [item.element_type for item in result.elements] == [ElementType.HEADING, ElementType.UNKNOWN]
    assert [item.section_path for item in result.elements] == [
        ["Existing"],
        ["Existing", "Subsection"],
    ]


def test_verified_heading_metadata_classifies_and_sets_section_path() -> None:
    document = make_document(
        [
            element(
                0,
                "Overview",
                metadata={"structure": {"element_type": "heading", "level": 1, "verified": True}},
            ),
            element(
                1,
                "Details",
                metadata={"structure": {"element_type": "heading", "level": 2, "verified": True}},
            ),
            element(2, "Body"),
        ]
    )

    result = DefaultStructureAnalyzer().analyze(document)

    assert [item.element_type for item in result.elements] == [
        ElementType.HEADING,
        ElementType.HEADING,
        ElementType.UNKNOWN,
    ]
    assert [item.section_path for item in result.elements] == [
        ["Overview"],
        ["Overview", "Details"],
        ["Overview", "Details"],
    ]


def test_order_content_sources_and_metadata_are_preserved() -> None:
    document = make_document(
        [
            element(
                0,
                "Başlık",
                metadata={"structure": {"element_type": "heading", "level": 1, "verified": True}, "x": 1},
                source=ElementSource(page_number=2, locator={"block": 4, "line": 1}),
            ),
            element(
                1,
                "Türkçe içerik\nikinci satır",
                source=ElementSource(page_number=3, locator={"block": 0}),
            ),
        ]
    )

    result = analyze_document(document)

    assert [item.element_index for item in result.elements] == [0, 1]
    assert [item.content for item in result.elements] == ["Başlık", "Türkçe içerik\nikinci satır"]
    assert [item.source for item in result.elements] == [item.source for item in document.elements]
    assert result.elements[0].metadata == document.elements[0].metadata
    assert document.elements[0].element_type == ElementType.UNKNOWN


def test_unverified_or_incomplete_heading_signal_is_ignored() -> None:
    document = make_document(
        [
            element(0, "HEADING", metadata={"structure": {"element_type": "heading", "level": 1}}),
            element(1, "Another", metadata={"structure": {"element_type": "heading", "verified": True}}),
            element(2, "Bad level", metadata={"structure": {"element_type": "heading", "level": 0, "verified": True}}),
        ]
    )

    result = analyze_document(document)

    assert [item.element_type for item in result.elements] == [ElementType.UNKNOWN] * 3


def test_analysis_is_idempotent() -> None:
    document = make_document(
        [
            element(0, "Bölüm", metadata={"structure": {"element_type": "heading", "level": 1, "verified": True}}),
            element(1, "Metin"),
        ]
    )
    analyzer = DefaultStructureAnalyzer()

    once = analyzer.analyze(document)
    twice = analyzer.analyze(once)

    assert twice == once
