import { useEffect, useState } from 'react'
import { readIndexHealth } from '@/features/index-status/services/indexService'
import { getSearchErrorCode, type SearchErrorCode } from '@/features/search/types/searchTypes'
import { classifyRequestError, type RequestFailure } from '@/lib/httpClient'

type IndexState =
  | { status: 'loading' }
  | { status: 'ready'; chunkCount: number }
  | { status: 'unavailable'; cause: SearchErrorCode }
  | { status: 'unknown'; cause: RequestFailure }

export function useIndexStatus() {
  const [state, setState] = useState<IndexState>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const request = new AbortController()

    async function loadIndexStatus() {
      try {
        const health = await readIndexHealth(request.signal)
        if (request.signal.aborted) return

        if (health.status === 'ok') {
          setState({ status: 'ready', chunkCount: health.chunk_count })
        } else {
          setState({ status: 'unavailable', cause: getSearchErrorCode(health.error_code) })
        }
      } catch (error) {
        if (!request.signal.aborted) setState({ status: 'unknown', cause: classifyRequestError(error) })
      }
    }

    void loadIndexStatus()
    return () => request.abort()
  }, [attempt])

  function retry() {
    setState({ status: 'loading' })
    setAttempt(current => current + 1)
  }

  return { state, retry }
}
