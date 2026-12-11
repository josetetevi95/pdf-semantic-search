import { FileText } from 'lucide-react'
import { useCallback, useRef, type RefObject } from 'react'
import { SourcePdfLink } from '@/features/search/components/SourcePdfLink'
import type { SearchResultItem } from '@/features/search/types/searchTypes'
import { useLanguage } from '@/hooks/useLanguage'

export interface PassageReaderProps {
  result: SearchResultItem
  headingRef: RefObject<HTMLHeadingElement | null>
  headingLevel: 1 | 2
}

export function PassageReader({ result, headingRef, headingLevel }: PassageReaderProps) {
  const { messages } = useLanguage()
  const t = messages.search
  const Heading = headingLevel === 1 ? 'h1' : 'h2'
  const headingWasFocused = useRef(false)
  const registerHeading = useCallback((element: HTMLHeadingElement | null) => {
    if (element === null) {
      headingWasFocused.current = document.activeElement === headingRef.current
    } else if (headingWasFocused.current) {
      element.focus({ preventScroll: true })
    }
    headingRef.current = element
  }, [headingRef])

  return (
    <section className="passage-reader" aria-label={t.passageLabel}>
      <div className="passage-heading">
        <span className="file-tile"><FileText aria-hidden="true" className="size-6" /></span>
        <Heading ref={registerHeading} tabIndex={-1}>{result.document_name}</Heading>
      </div>
      <div className="citation">
        <strong>{t.page(result.page_number)}</strong>
        <span>{t.passage(result.chunk_index + 1)}</span>
      </div>
      <p className="excerpt" lang="fr">{result.text}</p>
      <SourcePdfLink result={result} />
    </section>
  )
}
