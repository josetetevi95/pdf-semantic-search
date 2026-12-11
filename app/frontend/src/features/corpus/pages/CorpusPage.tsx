import { RotateCw } from 'lucide-react'
import { useRef } from 'react'
import { StatusMessage } from '@/components/StatusMessage'
import { CorpusDocument } from '@/features/corpus/components/CorpusDocument'
import { useCorpus } from '@/features/corpus/hooks/useCorpus'
import { useLanguage } from '@/hooks/useLanguage'

export function CorpusPage() {
  const { messages: { corpus, requestErrors, search } } = useLanguage()
  const { state, retry } = useCorpus()
  const heading = useRef<HTMLHeadingElement>(null)
  const documents = state.status === 'success' ? state.documents : []
  let summary = ''
  if (state.status === 'loading') summary = corpus.loading
  if (state.status === 'success') {
    summary = documents.length > 0 ? corpus.count(documents.length) : corpus.empty
  }

  function retryLoading() {
    heading.current?.focus()
    retry()
  }

  return (
    <main className="mx-auto max-w-[1264px] px-4 pt-12 pb-16 sm:px-8 sm:pt-16">
      <div className="max-w-[860px]">
        <h1 ref={heading} tabIndex={-1} className="text-4xl leading-tight font-bold tracking-tight wrap-anywhere sm:text-5xl">
          {corpus.title}
        </h1>
        <p role="status" className={summary ? 'mt-3 text-muted' : 'sr-only'}>{summary}</p>
        {documents.length > 0 && (
          <ul role="list" className="mt-6 divide-y divide-rule rounded-xl border border-rule bg-white px-4 sm:px-6">
            {documents.map(document => <CorpusDocument key={document.document_name} document={document} />)}
          </ul>
        )}
        {(state.status === 'error' || state.status === 'unavailable') && (
          <StatusMessage
            variant="error"
            title={state.status === 'unavailable' ? corpus.unavailableTitle : corpus.errorTitle}
            message={state.status === 'unavailable' ? search.unavailableCauses[state.cause] : requestErrors[state.cause]}
            action={(
              <button type="button" className="button button-outline" onClick={retryLoading}>
                <RotateCw aria-hidden="true" className="size-4 shrink-0" />{corpus.retry}
              </button>
            )}
          />
        )}
      </div>
    </main>
  )
}
