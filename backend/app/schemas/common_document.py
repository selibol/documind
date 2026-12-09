from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, model_validator


class ElementType(str, Enum):
    UNKNOWN = "unknown"
    PARAGRAPH = "paragraph"
    HEADING = "heading"
    LIST_ITEM = "list_item"
    TABLE = "table"
    IMAGE = "image"


class DocumentMetadata(BaseModel):
    filename: str = Field(min_length=1)
    format: str = Field(min_length=1)
    media_type: str | None = None
    size_bytes: int | None = Field(default=None, ge=0)
    title: str | None = None
    properties: dict[str, Any] = Field(default_factory=dict)


class ElementSource(BaseModel):
    page_number: int | None = Field(default=None, ge=1)
    locator: dict[str, Any] = Field(default_factory=dict)


class DocumentElement(BaseModel):
    element_index: int = Field(ge=0)
    element_type: ElementType = ElementType.UNKNOWN
    content: str | list[list[str]] | None
    source: ElementSource = Field(default_factory=ElementSource)
    section_path: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CommonDocument(BaseModel):
    metadata: DocumentMetadata
    elements: list[DocumentElement]

    @model_validator(mode="after")
    def validate_element_order(self) -> "CommonDocument":
        expected_indexes = list(range(len(self.elements)))
        actual_indexes = [element.element_index for element in self.elements]
        if actual_indexes != expected_indexes:
            raise ValueError("element_index values must be sequential and match element order")
        return self
