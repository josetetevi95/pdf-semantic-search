// Types of the `POST /search` contract. Field names mirror the JSON of the API.

// Why search is unavailable. Mirrors the HTTP codes of `ErrorCode` in the backend
// (`app/core/domain/exceptions.py`). See `docs/api.md`.
export const SEARCH_ERROR_CODES = [
  'index_not_found',
  'index_corrupted',
  'model_mismatch',
  'embedding_model_error',
  'search_unavailable',
] as const

export type SearchErrorCode = (typeof SEARCH_ERROR_CODES)[number]

export function getSearchErrorCode(code: string | null): SearchErrorCode {
  return SEARCH_ERROR_CODES.find(knownCode => knownCode === code) ?? 'search_unavailable'
}

export interface SearchRequest {
  query: string
  top_k?: number
}

export interface SearchResultItem {
  document_name: string
  page_number: number
  chunk_index: number
  score: number
  text: string
  source_url?: string | null
}

export interface SearchResponse {
  query: string
  results: SearchResultItem[]
}
