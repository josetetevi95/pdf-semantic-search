import { ArrowLeft } from 'lucide-react'
import type { RefObject } from 'react'
import { PassageReader } from '@/features/search/components/PassageReader'
import { ResultPicker } from '@/features/search/components/ResultPicker'
import { usePassageNavigation } from '@/features/search/hooks/usePassageNavigation'
import type { SearchResultItem } from '@/features/search/types/searchTypes'
import { useLanguage } from '@/hooks/useLanguage'

export interface SearchWorkspaceProps {
  results: SearchResultItem[]
  resultsHeading: RefObject<HTMLHeadingElement | null>
}

export function SearchWorkspace({ results, resultsHeading }: SearchWorkspaceProps) {
  const { messages } = useLanguage()
  const t = messages.search
  const reader = usePassageNavigation(results.length)

  return (
    <section className="workspace" aria-label={t.readerLabel} data-mobile-reader={reader.mobileReader}>
      <ResultPicker
        results={results}
        selectedIndex={reader.selectedIndex}
        headingRef={resultsHeading}
        onSelect={reader.selectPassage}
        onRegisterResult={reader.registerResult}
        onSkipToPassage={reader.focusPassage}
      />
      <div className="workspace-detail">
        <button type="button" className="button button-return" onClick={reader.returnToResults}>
          <ArrowLeft aria-hidden="true" className="size-4" />
          {t.backToResults(results.length)}
        </button>
        <PassageReader
          result={results[reader.selectedIndex]}
          headingRef={reader.heading}
          headingLevel={reader.desktopReader ? 2 : 1}
        />
      </div>
    </section>
  )
}
