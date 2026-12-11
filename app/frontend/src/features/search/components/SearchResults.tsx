import { LayoutPanelLeft, List } from 'lucide-react'
import type { RefObject } from 'react'
import { ResultList } from '@/features/search/components/ResultList'
import { SearchWorkspace } from '@/features/search/components/SearchWorkspace'
import type { SearchResultItem } from '@/features/search/types/searchTypes'
import { useLanguage } from '@/hooks/useLanguage'

export interface SearchResultsProps {
  results: SearchResultItem[]
  submittedQuery: string
  showReader: boolean
  onSwitchView: () => void
  headingRef: RefObject<HTMLHeadingElement | null>
}

export function SearchResults({
  results, submittedQuery, showReader, onSwitchView, headingRef,
}: SearchResultsProps) {
  const { messages } = useLanguage()
  const t = messages.search
  const Icon = showReader ? List : LayoutPanelLeft

  return (
    <section className="search-results" aria-label={t.resultsLabel}>
      <div className="results-toolbar">
        {!showReader && (
          <div className="results-heading">
            <h2>{t.count(results.length)}</h2>
            <p>{t.submittedQuery(submittedQuery)}</p>
          </div>
        )}
        <button type="button" className="button button-outline" onClick={onSwitchView}>
          <Icon aria-hidden="true" className="size-4" />
          {showReader ? t.quickView : t.openReader}
        </button>
      </div>
      {showReader ? <SearchWorkspace results={results} resultsHeading={headingRef} /> : <ResultList results={results} />}
    </section>
  )
}
