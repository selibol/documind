import pytest

from backend.app.schemas.common_document import (
    CommonDocument,
    DocumentElement,
    DocumentMetadata,
    ElementSource,
    ElementType,
)
from backend.app.schemas.document import ExtractedPage
from backend.app.services.text_chunker import (
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    ChunkingConfig,
    chunk_document,
    chunk_pages,
)


def make_page(text: str, page_number: int = 1) -> ExtractedPage:
    return ExtractedPage(page_number=page_number, text=text)


def make_document(*elements: DocumentElement) -> CommonDocument:
    return CommonDocument(
        metadata=DocumentMetadata(filename="doc.pdf", format="pdf"),
        elements=list(elements),
    )


def make_element(
    index: int,
    text: str,
    *,
    page: int | None = 1,
    section: list[str] | None = None,
    element_type: ElementType = ElementType.UNKNOWN,
) -> DocumentElement:
    return DocumentElement(
        element_index=index,
        element_type=element_type,
        content=text,
        source=ElementSource(page_number=page),
        section_path=section or [],
    )


def test_empty_and_whitespace_pages_do_not_produce_chunks():
    chunks = chunk_pages([make_page(""), make_page(" \n\t ", page_number=2)])

    assert chunks == []


def test_short_page_is_returned_as_one_chunk():
    text = "Merhaba DocuMind.\nİkinci satır."

    chunks = chunk_pages([make_page(text)])

    assert len(chunks) == 1
    assert chunks[0].chunk_index == 0
    assert chunks[0].page_number == 1
    assert chunks[0].text == text


def test_windows_line_endings_are_normalized_and_turkish_text_is_preserved():
    text = "İstanbul, Iğdır, Şanlıurfa, Çorum, Ödemiş, Üsküdar.\r\nİkinci satır."

    chunks = chunk_pages([make_page(text)])

    assert chunks[0].text == text.replace("\r\n", "\n")
    assert "İstanbul, Iğdır, Şanlıurfa, Çorum, Ödemiş, Üsküdar." in chunks[0].text
    assert "\nİkinci satır." in chunks[0].text


def test_paragraph_boundary_is_preferred_when_chunking():
    first_paragraph = "A" * 1400
    second_paragraph = "B" * 1400
    text = f"{first_paragraph}\n\n{second_paragraph}"

    chunks = chunk_pages([make_page(text)])

    assert len(chunks) == 2
    assert chunks[0].text.endswith("\n\n")
    assert chunks[1].text.startswith(chunks[0].text[-CHUNK_OVERLAP:])


def test_sentence_boundary_is_preferred_before_word_or_character_fallback():
    sentence = "Türkçe cümle. "
    text = sentence * 220

    chunks = chunk_pages([make_page(text)])

    assert len(chunks) > 1
    first_new_chunk_boundary = chunks[0].text[-1]
    assert first_new_chunk_boundary == "."
    assert chunks[1].text.startswith(chunks[0].text[-CHUNK_OVERLAP:])


@pytest.mark.parametrize("text", ["kelime" * 500, "x" * 5200])
def test_every_chunk_respects_maximum_and_exact_overlap(text: str):
    chunks = chunk_pages([make_page(text)])

    assert len(chunks) > 1
    assert all(len(chunk.text) <= CHUNK_SIZE for chunk in chunks)
    for previous, current in zip(chunks, chunks[1:]):
        assert len(previous.text[-CHUNK_OVERLAP:]) == CHUNK_OVERLAP
        assert current.text[:CHUNK_OVERLAP] == previous.text[-CHUNK_OVERLAP:]


def test_chunks_cover_source_without_gaps_or_cross_page_text():
    first_text = "İlk sayfanın Türkçe metni. " * 180
    second_text = "İkinci sayfanın içeriği. " * 150

    chunks = chunk_pages([make_page(first_text, 1), make_page(second_text, 2)])

    first_page_chunks = [chunk for chunk in chunks if chunk.page_number == 1]
    second_page_chunks = [chunk for chunk in chunks if chunk.page_number == 2]
    assert first_page_chunks and second_page_chunks
    assert all(chunk.page_number == 1 for chunk in first_page_chunks)
    assert all(chunk.page_number == 2 for chunk in second_page_chunks)

    rebuilt_first = first_page_chunks[0].text + "".join(
        chunk.text[CHUNK_OVERLAP:] for chunk in first_page_chunks[1:]
    )
    rebuilt_second = second_page_chunks[0].text + "".join(
        chunk.text[CHUNK_OVERLAP:] for chunk in second_page_chunks[1:]
    )
    assert rebuilt_first == first_text
    assert rebuilt_second == second_text


def test_long_single_paragraph_respects_size_overlap_and_metadata():
    text = "Bu uzun paragrafta cümleler aynı paragraf içinde ilerlemeye devam ediyor. " * 100
    page_number = 7

    chunks = chunk_pages([make_page(text, page_number=page_number)])

    assert len(text) > CHUNK_SIZE
    assert "\n\n" not in text
    assert len(chunks) > 1
    assert all(len(chunk.text) <= CHUNK_SIZE for chunk in chunks)
    assert all(chunk.page_number == page_number for chunk in chunks)
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))
    assert all(
        current.text[:CHUNK_OVERLAP] == previous.text[-CHUNK_OVERLAP:]
        for previous, current in zip(chunks, chunks[1:])
    )

    rebuilt_text = chunks[0].text + "".join(
        chunk.text[CHUNK_OVERLAP:] for chunk in chunks[1:]
    )
    assert rebuilt_text == text


def test_long_unpunctuated_sentence_respects_size_overlap_and_metadata():
    text = "İstanbul öğrencileri Türkçe kaynaklardan yeni bilgiler öğreniyor " * 100
    page_number = 12

    chunks = chunk_pages([make_page(text, page_number=page_number)])

    assert len(text) > CHUNK_SIZE
    assert not any(mark in text for mark in ".!?")
    assert len(chunks) > 1
    assert all(len(chunk.text) <= CHUNK_SIZE for chunk in chunks)
    assert all(chunk.page_number == page_number for chunk in chunks)
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))
    assert all(
        current.text[:CHUNK_OVERLAP] == previous.text[-CHUNK_OVERLAP:]
        for previous, current in zip(chunks, chunks[1:])
    )

    rebuilt_text = chunks[0].text + "".join(
        chunk.text[CHUNK_OVERLAP:] for chunk in chunks[1:]
    )
    assert rebuilt_text == text


def test_chunk_indexes_are_global_and_page_numbers_are_preserved():
    chunks = chunk_pages(
        [make_page("A" * 3000, page_number=4), make_page("B" * 3000, page_number=9)]
    )

    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))
    assert {chunk.page_number for chunk in chunks[:2]} == {4}
    assert {chunk.page_number for chunk in chunks[2:]} == {9}


@pytest.mark.parametrize(
    ("chunk_size", "overlap"),
    [(0, 0), (10, 10), (10, -1)],
)
def test_invalid_chunk_configuration_is_rejected(chunk_size: int, overlap: int):
    with pytest.raises(ValueError):
        chunk_pages([make_page("text")], chunk_size=chunk_size, overlap=overlap)


def test_chunk_document_combines_elements_and_tracks_sources():
    document = make_document(
        make_element(0, "First paragraph."),
        make_element(1, "Second paragraph."),
    )

    chunks = chunk_document(document)

    assert len(chunks) == 1
    assert chunks[0].text == "First paragraph.\n\nSecond paragraph."
    assert chunks[0].source_element_indices == [0, 1]
    assert chunks[0].page_number == 1


def test_combined_elements_keep_overlap_and_reconstruct_context_text():
    first = "A" * 1600
    second = "B" * 1600
    source_text = first + "\n\n" + second
    document = make_document(make_element(0, first), make_element(1, second))

    chunks = chunk_document(document)

    assert len(chunks) > 1
    assert all(len(chunk.text) <= CHUNK_SIZE for chunk in chunks)
    assert all(
        current.text[:CHUNK_OVERLAP] == previous.text[-CHUNK_OVERLAP:]
        for previous, current in zip(chunks, chunks[1:])
    )
    assert chunks[0].text + "".join(
        chunk.text[CHUNK_OVERLAP:] for chunk in chunks[1:]
    ) == source_text
    assert set(index for chunk in chunks for index in chunk.source_element_indices) == {0, 1}


def test_chunk_document_keeps_long_single_element_within_limit_and_reconstructable():
    text = "Uzun paragrafta Türkçe karakterler bulunur. " * 100
    chunks = chunk_document(make_document(make_element(0, text)))

    assert len(chunks) > 1
    assert all(len(chunk.text) <= CHUNK_SIZE for chunk in chunks)
    assert all(chunk.source_element_indices == [0] for chunk in chunks)
    assert all(
        current.text[:CHUNK_OVERLAP] == previous.text[-CHUNK_OVERLAP:]
        for previous, current in zip(chunks, chunks[1:])
    )
    rebuilt = chunks[0].text + "".join(chunk.text[CHUNK_OVERLAP:] for chunk in chunks[1:])
    assert rebuilt == text


def test_chunk_document_unpunctuated_text_preserves_exact_overlap_and_content():
    text = "Türkçe kelimeler noktalama olmadan devam ediyor " * 100
    chunks = chunk_document(make_document(make_element(0, text)))

    assert len(chunks) > 1
    assert all(len(chunk.text) <= CHUNK_SIZE for chunk in chunks)
    assert all(
        current.text[:CHUNK_OVERLAP] == previous.text[-CHUNK_OVERLAP:]
        for previous, current in zip(chunks, chunks[1:])
    )
    assert chunks[0].text + "".join(
        chunk.text[CHUNK_OVERLAP:] for chunk in chunks[1:]
    ) == text


def test_document_chunking_does_not_cross_page_or_section_boundaries():
    document = make_document(
        make_element(0, "A" * 1700, page=1, section=["One"]),
        make_element(1, "B" * 1700, page=2, section=["One"]),
        make_element(2, "C" * 1700, page=2, section=["Two"]),
    )

    chunks = chunk_document(document)

    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))
    assert {chunk.page_number for chunk in chunks if 0 in chunk.source_element_indices} == {1}
    assert {chunk.page_number for chunk in chunks if 1 in chunk.source_element_indices} == {2}
    assert {tuple(chunk.section_path) for chunk in chunks if 1 in chunk.source_element_indices} == {("One",)}
    assert {tuple(chunk.section_path) for chunk in chunks if 2 in chunk.source_element_indices} == {("Two",)}
    assert all(chunk.source_element_indices for chunk in chunks)


def test_document_chunking_supports_missing_page_and_section_metadata():
    document = make_document(make_element(0, "Sayfasız Türkçe metin", page=None, section=None))

    chunks = chunk_document(document)

    assert len(chunks) == 1
    assert chunks[0].page_number is None
    assert chunks[0].section_path == []
    assert chunks[0].source_element_indices == [0]


def test_empty_document_and_empty_elements_produce_no_chunks():
    document = make_document(
        make_element(0, ""),
        make_element(1, " \n\t ", page=1),
        make_element(2, "Useful text", page=2),
    )
    empty = make_document()

    assert chunk_document(empty) == []
    chunks = chunk_document(document)
    assert [chunk.text for chunk in chunks] == ["Useful text"]
    assert chunks[0].source_element_indices == [2]


def test_chunk_document_retains_turkish_text_and_element_sequence():
    first = "İstanbul, Iğdır, Şanlıurfa, Çorum, Ödemiş, Üsküdar."
    second = "İkinci satır Türkçe içerik."
    chunks = chunk_document(
        make_document(
            make_element(0, first, element_type=ElementType.PARAGRAPH),
            make_element(1, second, element_type=ElementType.UNKNOWN),
        )
    )

    assert chunks[0].text == first + "\n\n" + second
    assert chunks[0].source_element_indices == [0, 1]


def test_chunking_config_is_customizable_and_validated():
    config = ChunkingConfig(max_chunk_size=20, overlap=5)
    chunks = chunk_document(make_document(make_element(0, "abc def ghi jkl mno pqr stu")), config)

    assert all(len(chunk.text) <= 20 for chunk in chunks)
    with pytest.raises(ValueError):
        ChunkingConfig(max_chunk_size=10, overlap=10)
