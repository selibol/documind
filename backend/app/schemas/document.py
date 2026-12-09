from pydantic import BaseModel


class ExtractedPage(BaseModel):
    page_number: int
    text: str


class DocumentExtractionResponse(BaseModel):
    filename: str
    page_count: int
    pages: list[ExtractedPage]
