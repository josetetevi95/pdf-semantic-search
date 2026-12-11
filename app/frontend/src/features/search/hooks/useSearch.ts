import { useEffect, useRef, useState } from 'react'
import { searchPassages } from '@/features/search/services/searchService'
import type { SearchFailure, SearchState } from '@/features/search/types/searchState'
import { getSearchErrorCode, type SearchRequest } from '@/features/search/types/searchTypes'
import { classifyRequestError, HttpError } from '@/lib/httpClient'

export interface UseSearchResult {
  state: SearchState
  search: (request: SearchRequest) => Promise<void>
}

export function useSearch(): UseSearchResult {
  const [state, setState] = useState<SearchState>({ status: 'idle' })
  const pending = useRef<AbortController | null>(null)

  useEffect(() => () => pending.current?.abort(), [])

  async function search(request: SearchRequest) {
    if (pending.current) return

    const active = new AbortController()
    pending.current = active
    setState({ status: 'loading', request })
    try {
      const response = await searchPassages(request, active.signal)
      if (!active.signal.aborted) {
        setState({ status: 'success', request, results: response.results })
      }
    } catch (error) {
      if (!active.signal.aborted) {
        setState({ status: 'error', request, failure: describeFailure(error) })
      }
    } finally {
      pending.current = null
    }
  }

  return { state, search }
}

function describeFailure(error: unknown): SearchFailure {
  if (error instanceof HttpError && error.status === 503) {
    return { kind: 'unavailable', code: getSearchErrorCode(error.errorCode) }
  }
  return { kind: classifyRequestError(error) }
}
