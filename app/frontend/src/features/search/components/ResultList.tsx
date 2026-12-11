import { ResultCard } from '@/features/search/components/ResultCard'
import type { SearchResultItem } from '@/features/search/types/searchTypes'

export interface ResultListProps {
  results: SearchResultItem[]
}

export function ResultList({ results }: ResultListProps) {
  return (
    <ol className="passages">
      {results.map(result => (
        <li key={JSON.stringify([result.document_name, result.page_number, result.chunk_index])}>
          <ResultCard result={result} />
        </li>
      ))}
    </ol>
  )
}
