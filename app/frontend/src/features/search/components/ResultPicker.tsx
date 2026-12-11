import { ChevronRight, FileText } from 'lucide-react'
import type { RefObject } from 'react'
import type { SearchResultItem } from '@/features/search/types/searchTypes'
import { useLanguage } from '@/hooks/useLanguage'

export interface ResultPickerProps {
  results: SearchResultItem[]
  selectedIndex: number
  headingRef: RefObject<HTMLHeadingElement | null>
  onSelect: (index: number) => void
  onRegisterResult: (index: number, element: HTMLButtonElement | null) => void
  onSkipToPassage: () => void
}

export function ResultPicker({
  results, selectedIndex, headingRef, onSelect, onRegisterResult, onSkipToPassage,
}: ResultPickerProps) {
  const { messages } = useLanguage()
  const t = messages.search

  return (
    <div className="workspace-list">
      <div className="workspace-list-heading">
        <h2 ref={headingRef} tabIndex={-1}>{t.count(results.length)}</h2>
        <p>{t.relevance}</p>
        <button type="button" className="reader-skip" onClick={onSkipToPassage}>{t.skipToPassage}</button>
      </div>
      <ol>
        {results.map((result, index) => (
          <li key={JSON.stringify([result.document_name, result.page_number, result.chunk_index])}>
            <button
              type="button"
              ref={node => { onRegisterResult(index, node) }}
              className="result-row"
              aria-current={index === selectedIndex ? true : undefined}
              onClick={() => onSelect(index)}
            >
              <FileText aria-hidden="true" className="row-icon size-5" />
              <span className="row-copy">
                <strong>{result.document_name}</strong>
                <span className="row-meta">{t.page(result.page_number)} · {t.passage(result.chunk_index + 1)}</span>
                <span className="row-preview line-clamp-2" aria-hidden="true">{result.text}</span>
              </span>
              <ChevronRight aria-hidden="true" className="row-arrow size-5" />
            </button>
          </li>
        ))}
      </ol>
    </div>
  )
}
