import { useEffect, useState } from 'react'
import { listDocuments } from '@/features/corpus/services/corpusService'
import type { IndexedDocument } from '@/features/corpus/types/corpusTypes'
import { getSearchErrorCode, type SearchErrorCode } from '@/features/search/types/searchTypes'
import { classifyRequestError, HttpError, type RequestFailure } from '@/lib/httpClient'

type CorpusState =
  | { status: 'loading' }
  | { status: 'success'; documents: IndexedDocument[] }
  | { status: 'unavailable'; cause: SearchErrorCode }
  | { status: 'error'; cause: RequestFailure }

export function useCorpus() {
  const [state, setState] = useState<CorpusState>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const request = new AbortController()

    async function loadDocuments() {
      try {
        const response = await listDocuments(request.signal)
        if (!request.signal.aborted) {
          setState({ status: 'success', documents: response.documents })
        }
      } catch (error) {
        if (!request.signal.aborted) {
          setState(error instanceof HttpError && error.status === 503
            ? { status: 'unavailable', cause: getSearchErrorCode(error.errorCode) }
            : { status: 'error', cause: classifyRequestError(error) })
        }
      }
    }

    void loadDocuments()
    return () => request.abort()
  }, [attempt])

  function retry() {
    setState({ status: 'loading' })
    setAttempt(current => current + 1)
  }

  return { state, retry }
}
