import { ExternalLink } from 'lucide-react'
import type { SearchResultItem } from '@/features/search/types/searchTypes'
import { useLanguage } from '@/hooks/useLanguage'

export interface SourcePdfLinkProps {
  result: SearchResultItem
}

export function SourcePdfLink({ result }: SourcePdfLinkProps) {
  const { messages } = useLanguage()
  const { source_url: sourceUrl, page_number: pageNumber, text } = result
  if (!sourceUrl?.startsWith('/documents/pdf?')) return null

  return (
    <a className="text-button mt-3 inline-flex items-center gap-2 text-sm" href={linkToPassage(sourceUrl, pageNumber, text)} target="_blank" rel="noopener">
      {messages.search.openPdf}
      <ExternalLink aria-hidden="true" className="size-4" />
    </a>
  )
}

function linkToPassage(sourceUrl: string, pageNumber: number, text: string): string {
  const [path, fragment] = sourceUrl.split('#', 2)
  const pageUrl = `${path}#${fragment || `page=${pageNumber}`}`
  const words = text.match(/\S+/g)
  if (!words) return pageUrl

  // Matching the boundaries tolerates line and paragraph breaks within long passages.
  const anchorWords = 8
  const anchors = words.length > 2 * anchorWords
    ? [words.slice(0, anchorWords), words.slice(-anchorWords)]
    : [words]
  const range = anchors.map(anchor => encodeURIComponent(anchor.join(' ')).replaceAll('-', '%2D')).join(',')
  return `${pageUrl}:~:text=${range}`
}
