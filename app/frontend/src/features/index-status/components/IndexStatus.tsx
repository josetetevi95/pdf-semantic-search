import { CircleAlert, CircleCheck, LoaderCircle } from 'lucide-react'
import { useRef } from 'react'
import { useIndexStatus } from '@/features/index-status/hooks/useIndexStatus'
import { useLanguage } from '@/hooks/useLanguage'

export function IndexStatus() {
  const { state, retry } = useIndexStatus()
  const { messages } = useLanguage()
  const status = useRef<HTMLDivElement>(null)
  const t = messages.indexStatus

  const Icon = state.status === 'ready' ? CircleCheck : state.status === 'loading' ? LoaderCircle : CircleAlert
  const iconClass = state.status === 'loading' ? 'motion-safe:animate-spin' : ''
  const failed = state.status === 'unavailable' || state.status === 'unknown'

  function retryStatus() {
    status.current?.focus()
    retry()
  }

  return (
    <div className="mt-4 max-w-[58ch] text-sm text-muted">
      <div ref={status} role="status" tabIndex={-1}>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <span className="inline-flex items-center gap-2 font-semibold text-ink">
            <Icon aria-hidden="true" className={`size-4 shrink-0 text-accent ${iconClass}`} />
            {t[state.status]}
          </span>
          {state.status === 'ready' && <span>{t.passages(state.chunkCount)}</span>}
        </div>
        {state.status === 'unavailable' && (
          <div className="mt-1 leading-relaxed">{messages.search.unavailableCauses[state.cause]}</div>
        )}
        {state.status === 'unknown' && (
          <div className="mt-1 leading-relaxed">{messages.requestErrors[state.cause]}</div>
        )}
      </div>
      {failed && (
        <button type="button" className="button button-outline mt-3" onClick={retryStatus}>
          {t.retry}
        </button>
      )}
    </div>
  )
}
