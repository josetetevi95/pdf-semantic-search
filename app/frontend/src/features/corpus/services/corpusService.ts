import type { DocumentsResponse, IndexedDocument } from '@/features/corpus/types/corpusTypes'
import { getJson, isJsonObject } from '@/lib/httpClient'

export function listDocuments(signal: AbortSignal): Promise<DocumentsResponse> {
  return getJson('/documents', isDocumentsResponse, { signal })
}

function isDocumentsResponse(body: unknown): body is DocumentsResponse {
  return isJsonObject(body) && Array.isArray(body.documents) && body.documents.every(isDocument)
}

function isDocument(value: unknown): value is IndexedDocument {
  return isJsonObject(value)
    && typeof value.document_name === 'string'
    && typeof value.chunk_count === 'number' && Number.isSafeInteger(value.chunk_count) && value.chunk_count >= 0
    && (value.source_url === null
      || (typeof value.source_url === 'string' && value.source_url.startsWith('/documents/pdf?')))
}
