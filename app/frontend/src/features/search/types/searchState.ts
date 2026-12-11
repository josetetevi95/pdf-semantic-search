import type { SearchErrorCode, SearchRequest, SearchResultItem } from '@/features/search/types/searchTypes'
import type { RequestFailure } from '@/lib/httpClient'

export type SearchFailure = { kind: 'unavailable'; code: SearchErrorCode } | { kind: RequestFailure }

export type SearchState =
  | { status: 'idle' }
  | { status: 'loading'; request: SearchRequest }
  | { status: 'error'; request: SearchRequest; failure: SearchFailure }
  | { status: 'success'; request: SearchRequest; results: SearchResultItem[] }
