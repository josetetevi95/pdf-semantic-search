// Calls the search endpoint of the API.

import type { SearchRequest, SearchResponse, SearchResultItem } from '@/features/search/types/searchTypes'
import { isJsonObject, postJson } from '@/lib/httpClient'

export function searchPassages(request: SearchRequest, signal: AbortSignal): Promise<SearchResponse> {
  return postJson('/search', request, isSearchResponse, signal)
}

function isSearchResponse(body: unknown): body is SearchResponse {
  return isJsonObject(body) && typeof body.query === 'string'
    && Array.isArray(body.results) && body.results.every(isPassage)
}

function isPassage(value: unknown): value is SearchResultItem {
  return isJsonObject(value)
    && typeof value.document_name === 'string'
    && typeof value.page_number === 'number' && Number.isSafeInteger(value.page_number) && value.page_number > 0
    && typeof value.chunk_index === 'number' && Number.isSafeInteger(value.chunk_index) && value.chunk_index >= 0
    && typeof value.score === 'number' && Number.isFinite(value.score)
    && typeof value.text === 'string'
    && (value.source_url == null || typeof value.source_url === 'string')
}
