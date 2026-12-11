import { RotateCw } from 'lucide-react'
import { StatusMessage } from '@/components/StatusMessage'
import type { SearchState } from '@/features/search/types/searchState'
import { useLanguage } from '@/hooks/useLanguage'

export interface SearchFeedbackProps {
  state: SearchState
  onRetry: () => void
  onEdit: () => void
}

export function SearchFeedback({ state, onRetry, onEdit }: SearchFeedbackProps) {
  const { messages } = useLanguage()
  const t = messages.search
  let announcement = ''
  if (state.status === 'loading') announcement = t.loading
  if (state.status === 'success') {
    announcement = state.results.length ? t.count(state.results.length) : t.emptyTitle
  }
  const failure = state.status === 'error' ? state.failure : null
  const rejected = failure?.kind === 'rejected'
  const unavailable = failure?.kind === 'unavailable'
  const description = failure && (
    failure.kind === 'unavailable'
      ? t.unavailableCauses[failure.code]
      : rejected
        ? t.rejectedDescription
        : messages.requestErrors[failure.kind]
  )

  return (
    <>
      <div role="status" className="sr-only">{announcement}</div>
      {state.status === 'loading' && (
        <div className="pending-state" aria-hidden="true">
          <p>{t.loadingDescription}</p>
          <div className="loading-lines"><span /><span /><span /></div>
        </div>
      )}
      {state.status === 'success' && state.results.length === 0 && (
        <StatusMessage variant="empty" title={t.emptyTitle} message={t.emptyDescription} />
      )}
      {description && (
        <StatusMessage
          variant="error"
          title={unavailable ? t.unavailableTitle : t.errorTitle}
          message={`${description} ${t.errorDescription}`}
          action={
            <button type="button" className="button button-outline" onClick={rejected ? onEdit : onRetry}>
              {!rejected && <RotateCw aria-hidden="true" className="size-4" />}
              {rejected ? t.editQuery : t.retry}
            </button>
          }
        />
      )}
    </>
  )
}
