"""Format-independent analysis of trusted document structure signals.

Extractors may put an explicit signal in element.metadata["structure"]:
{"element_type": "heading", "level": 1, "verified": true}.
The analyzer deliberately does not infer structure from the text itself.
"""

from collections.abc import Mapping
from typing import Protocol

from backend.app.schemas.common_document import CommonDocument, DocumentElement, ElementType


class StructureAnalyzer(Protocol):
    """Contract for an analyzer that returns an analyzed document."""

    def analyze(self, document: CommonDocument) -> CommonDocument:
        """Return a structure-enriched copy without modifying the input."""


def _structure_signal(element: DocumentElement) -> Mapping[str, object] | None:
    candidate = element.metadata.get("structure")
    if not isinstance(candidate, Mapping) or candidate.get("verified") is not True:
        return None
    return candidate


def _heading_level(signal: Mapping[str, object] | None) -> int | None:
    if signal is None or signal.get("element_type") != ElementType.HEADING.value:
        return None
    level = signal.get("level")
    if isinstance(level, bool) or not isinstance(level, int) or level < 1:
        return None
    return level


class DefaultStructureAnalyzer:
    """Apply only extractor-provided, explicitly verified structure metadata."""

    def analyze(self, document: CommonDocument) -> CommonDocument:
        section_stack: list[str] = []
        analyzed: list[DocumentElement] = []

        for element in document.elements:
            signal = _structure_signal(element)
            level = _heading_level(signal)
            element_type = element.element_type
            if element_type == ElementType.UNKNOWN and signal is not None:
                # Heading classification needs its explicit level as well as a
                # verified signal; without it, the hierarchy is ambiguous.
                if (
                    signal.get("element_type") != ElementType.HEADING.value
                    or level is not None
                ):
                    try:
                        element_type = ElementType(signal.get("element_type"))
                    except (TypeError, ValueError):
                        pass

            section_path = list(element.section_path)
            if element_type == ElementType.HEADING:
                heading_text = element.content.strip() if isinstance(element.content, str) else ""
                if level is not None and heading_text:
                    del section_stack[level - 1 :]
                    section_stack.extend([""] * (level - len(section_stack)))
                    section_stack[level - 1] = heading_text
                if not section_path and section_stack:
                    section_path = [part for part in section_stack if part]
            elif not section_path and section_stack:
                section_path = [part for part in section_stack if part]

            analyzed.append(
                element.model_copy(
                    update={"element_type": element_type, "section_path": section_path}
                )
            )

        # Revalidate the document-level ordering invariant on the copied elements.
        return CommonDocument.model_validate(
            {"metadata": document.metadata, "elements": analyzed}
        )


def analyze_document(
    document: CommonDocument, analyzer: StructureAnalyzer | None = None
) -> CommonDocument:
    """Analyze a document, allowing a focused strategy to be supplied by callers."""

    return (analyzer or DefaultStructureAnalyzer()).analyze(document)
