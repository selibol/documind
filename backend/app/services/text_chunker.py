import re
from collections.abc import Sequence
from dataclasses import dataclass

from backend.app.schemas.common_document import CommonDocument, DocumentElement
from backend.app.schemas.document import DocumentChunk, ExtractedPage

CHUNK_SIZE = 2500
CHUNK_OVERLAP = 300

_PARAGRAPH_BOUNDARY = re.compile(r"\n[ \t]*\n")
_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])(?=\s|$)")
_WORD_BOUNDARY = re.compile(r"\s+")


@dataclass(frozen=True)
class ChunkingConfig:
    """Character-based chunk limits; these are not tokenizer token counts."""

    max_chunk_size: int = CHUNK_SIZE
    overlap: int = CHUNK_OVERLAP

    def __post_init__(self) -> None:
        _validate_limits(self.max_chunk_size, self.overlap)


@dataclass(frozen=True)
class _ElementSpan:
    element_index: int
    start: int
    end: int


def _last_boundary(
    pattern: re.Pattern[str],
    text: str,
    start: int,
    minimum_end: int,
    maximum_end: int,
) -> int | None:
    candidates = [
        match.end()
        for match in pattern.finditer(text, start, maximum_end)
        if minimum_end <= match.end() <= maximum_end
    ]
    return candidates[-1] if candidates else None


def _choose_chunk_end(text: str, start: int, chunk_size: int, overlap: int) -> int:
    maximum_end = min(start + chunk_size, len(text))
    if maximum_end == len(text):
        return maximum_end

    # Prefer natural boundaries in the latter half of the chunk. If none exist,
    # widen the search while keeping enough new text to move past the overlap.
    preferred_minimum = start + max(overlap + 1, chunk_size // 2)
    minimum_progress_end = start + overlap + 1
    for minimum_end in (preferred_minimum, minimum_progress_end):
        for boundary in (_PARAGRAPH_BOUNDARY, _SENTENCE_BOUNDARY, _WORD_BOUNDARY):
            end = _last_boundary(boundary, text, start, minimum_end, maximum_end)
            if end is not None:
                return end

    return maximum_end


def _validate_limits(chunk_size: int, overlap: int) -> None:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size")


def _split_text(text: str, chunk_size: int, overlap: int) -> list[tuple[int, int]]:
    """Return ranges using the legacy paragraph/sentence/word boundary policy."""
    _validate_limits(chunk_size, overlap)
    if not text.strip():
        return []

    ranges: list[tuple[int, int]] = []
    start = 0
    while start < len(text):
        end = _choose_chunk_end(text, start, chunk_size, overlap)
        if text[start:end].strip():
            ranges.append((start, end))
        if end == len(text):
            break
        start = end - overlap
    return ranges


def chunk_pages(
    pages: Sequence[ExtractedPage],
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[DocumentChunk]:
    """Split each page independently, preserving exactly ``overlap`` chars."""
    _validate_limits(chunk_size, overlap)

    chunks: list[DocumentChunk] = []
    for page in pages:
        # Normalize line-ending representation while retaining each line break
        # and all Unicode text, including Turkish characters.
        text = page.text.replace("\r\n", "\n").replace("\r", "\n")
        if not text.strip():
            continue

        for start, end in _split_text(text, chunk_size, overlap):
            chunks.append(
                DocumentChunk(
                    chunk_index=len(chunks),
                    page_number=page.page_number,
                    text=text[start:end],
                )
            )

    return chunks


def _element_text(element: DocumentElement) -> str:
    content = element.content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        # Tables use a stable readable representation; cell contents and row
        # order remain intact. Non-text elements such as images are skipped.
        return "\n".join("\t".join(row) for row in content)
    return ""


def _element_context(element: DocumentElement) -> tuple[int | None, tuple[str, ...]]:
    return element.source.page_number, tuple(element.section_path)


def chunk_document(
    document: CommonDocument,
    config: ChunkingConfig | None = None,
) -> list[DocumentChunk]:
    """Chunk a CommonDocument without crossing page or section boundaries."""
    settings = config or ChunkingConfig()
    _validate_limits(settings.max_chunk_size, settings.overlap)

    chunks: list[DocumentChunk] = []
    run: list[tuple[DocumentElement, str]] = []
    run_context: tuple[int | None, tuple[str, ...]] | None = None

    def flush_run() -> None:
        if not run:
            return

        pieces: list[str] = []
        spans: list[_ElementSpan] = []
        position = 0
        for item, content in run:
            if pieces:
                pieces.append("\n\n")
                position += 2
            start = position
            pieces.append(content)
            position += len(content)
            spans.append(_ElementSpan(item.element_index, start, position))

        flattened_text = "".join(pieces)
        for start, end in _split_text(
            flattened_text, settings.max_chunk_size, settings.overlap
        ):
            source_indices = [
                span.element_index
                for span in spans
                if span.start < end and span.end > start
            ]
            chunks.append(
                DocumentChunk(
                    chunk_index=len(chunks),
                    page_number=run_context[0] if run_context is not None else None,
                    text=flattened_text[start:end],
                    source_element_indices=source_indices,
                    section_path=list(run_context[1]) if run_context is not None else [],
                )
            )
        run.clear()

    for element in document.elements:
        content = _element_text(element)
        if not content.strip():
            continue
        context = _element_context(element)
        if run and context != run_context:
            flush_run()
        if not run:
            run_context = context
        run.append((element, content))

    flush_run()
    return chunks
