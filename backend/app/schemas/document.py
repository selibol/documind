from pydantic import BaseModel, Field


class ExtractedPage(BaseModel):
    page_number: int
    text: str


class DocumentExtractionResponse(BaseModel):
    filename: str
    page_count: int
    pages: list[ExtractedPage]


class DocumentChunk(BaseModel):
    chunk_index: int
    page_number: int | None = None
    text: str
    source_element_indices: list[int] = Field(default_factory=list)
    section_path: list[str] = Field(default_factory=list)
