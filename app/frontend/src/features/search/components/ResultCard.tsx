import { FileText } from 'lucide-react'
import { SourcePdfLink } from '@/features/search/components/SourcePdfLink'
import type { SearchResultItem } from '@/features/search/types/searchTypes'
import { useLanguage } from '@/hooks/useLanguage'

export interface ResultCardProps {
  result: SearchResultItem
}

export function ResultCard({ result }: ResultCardProps) {
  const { messages } = useLanguage()
  const t = messages.search

  return (
    <article className="quick-passage">
      <FileText aria-hidden="true" className="file-icon size-5" />
      <div className="min-w-0">
        <h3>{result.document_name}</h3>
        <p className="citation">
          <strong>{t.page(result.page_number)}</strong>
          <span>{t.passage(result.chunk_index + 1)}</span>
        </p>
        <p className="excerpt" lang="fr">{result.text}</p>
        <SourcePdfLink result={result} />
      </div>
    </article>
  )
}
