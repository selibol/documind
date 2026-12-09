import { apiClient } from './api'

export interface ExtractedPage {
  page_number: number
  text: string
}

export interface DocumentExtractionResponse {
  filename: string
  page_count: number
  pages: ExtractedPage[]
}

export interface ApiErrorResponse {
  detail?: string
}

export async function extractDocument(
  file: File,
  onProgress?: (percentage: number) => void,
): Promise<DocumentExtractionResponse> {
  const formData = new FormData()
  formData.append('file', file)

  const response = await apiClient.post<DocumentExtractionResponse>(
    '/api/v1/documents/extract',
    formData,
    {
      onUploadProgress: (event) => {
        if (event.total) {
          onProgress?.(Math.round((event.loaded / event.total) * 100))
        }
      },
    },
  )

  return response.data
}
