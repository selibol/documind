import pytest
from pydantic import ValidationError

from backend.app.schemas.common_document import (
    CommonDocument,
    DocumentElement,
    DocumentMetadata,
    ElementSource,
    ElementType,
)


def make_metadata(**overrides):
    values = {"filename": "notes.txt", "format": "txt"}
    values.update(overrides)
    return DocumentMetadata(**values)


def test_required_document_and_element_fields_are_validated():
    with pytest.raises(ValidationError):
        DocumentMetadata(format="pdf")
    with pytest.raises(ValidationError):
        DocumentMetadata(filename="notes.pdf")
    with pytest.raises(ValidationError):
        DocumentElement(element_index=0)
    with pytest.raises(ValidationError):
        CommonDocument(elements=[])


def test_optional_fields_have_safe_defaults():
    element = DocumentElement(element_index=0, content="Body text")
    document = CommonDocument(metadata=make_metadata(), elements=[element])

    assert document.metadata.media_type is None
    assert document.metadata.size_bytes is None
    assert document.metadata.title is None
    assert document.metadata.properties == {}
    assert element.element_type is ElementType.UNKNOWN
    assert element.source == ElementSource()
    assert element.section_path == []
    assert element.metadata == {}


def test_page_number_can_be_absent_for_page_less_documents():
    element = DocumentElement(
        element_index=0,
        content="Text from a page-less source",
        source=ElementSource(page_number=None),
    )
    document = CommonDocument(metadata=make_metadata(), elements=[element])

    assert document.elements[0].source.page_number is None


def test_multiple_elements_keep_document_order_and_sequential_indexes():
    document = CommonDocument(
        metadata=make_metadata(),
        elements=[
            DocumentElement(element_index=0, element_type=ElementType.HEADING, content="Title"),
            DocumentElement(element_index=1, element_type=ElementType.PARAGRAPH, content="Body"),
            DocumentElement(element_index=2, element_type=ElementType.LIST_ITEM, content="Item"),
        ],
    )

    assert [element.element_index for element in document.elements] == [0, 1, 2]
    assert [element.content for element in document.elements] == ["Title", "Body", "Item"]


@pytest.mark.parametrize("indexes", [[1, 0], [0, 2]])
def test_element_indexes_must_be_contiguous_and_match_list_order(indexes: list[int]):
    elements = [
        DocumentElement(element_index=index, content=f"Element {position}")
        for position, index in enumerate(indexes)
    ]

    with pytest.raises(ValidationError, match="element_index values must be sequential"):
        CommonDocument(metadata=make_metadata(), elements=elements)


def test_section_path_and_source_metadata_are_preserved():
    element = DocumentElement(
        element_index=0,
        element_type=ElementType.PARAGRAPH,
        content="Section body",
        source=ElementSource(
            page_number=3,
            locator={"block_index": 4, "bounding_box": [12.0, 24.0, 180.0, 96.0]},
        ),
        section_path=["Chapter 1", "Background"],
        metadata={"font_size": 11.5, "bold": False},
    )
    document = CommonDocument(
        metadata=make_metadata(
            media_type="text/plain",
            size_bytes=128,
            title="Research notes",
            properties={"author": "DocuMind learner"},
        ),
        elements=[element],
    )

    dumped = document.model_dump()
    assert dumped["metadata"]["properties"]["author"] == "DocuMind learner"
    assert dumped["elements"][0]["section_path"] == ["Chapter 1", "Background"]
    assert dumped["elements"][0]["source"]["page_number"] == 3
    assert dumped["elements"][0]["source"]["locator"]["block_index"] == 4
    assert dumped["elements"][0]["metadata"]["font_size"] == 11.5


def test_invalid_element_type_is_rejected():
    with pytest.raises(ValidationError):
        DocumentElement(element_index=0, element_type="subtitle", content="Title")


def test_turkish_text_round_trips_without_character_changes():
    text = "İstanbul'da ığdır, şeker, ÇÖĞÜŞ ve Türkçe karakterler korunur."
    document = CommonDocument(
        metadata=make_metadata(filename="Türkçe notlar.txt"),
        elements=[DocumentElement(element_index=0, content=text)],
    )

    assert document.elements[0].content == text
    assert document.model_dump()["metadata"]["filename"] == "Türkçe notlar.txt"
