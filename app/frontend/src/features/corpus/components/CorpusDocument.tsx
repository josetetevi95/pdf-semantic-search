import { ExternalLink, FileText } from 'lucide-react'
import type { IndexedDocument } from '@/features/corpus/types/corpusTypes'
import { useLanguage } from '@/hooks/useLanguage'

export interface CorpusDocumentProps {
  document: IndexedDocument
}

export function CorpusDocument({ document }: CorpusDocumentProps) {
  const { messages: { corpus } } = useLanguage()

  return (
    <li className="grid grid-cols-[auto_minmax(0,1fr)] items-start gap-x-3 gap-y-2 py-4 sm:grid-cols-[auto_minmax(0,1fr)_auto]">
      <FileText aria-hidden="true" className="mt-0.5 size-5 text-accent" />
      <div>
        <h2 className="font-semibold wrap-anywhere">{document.document_name}</h2>
        <p className="mt-1 text-sm text-muted">{corpus.passages(document.chunk_count)}</p>
      </div>
      {document.source_url && (
        <a
          href={document.source_url}
          aria-label={corpus.openPdfLabel(document.document_name)}
          className="button button-outline col-start-2 justify-self-start sm:col-start-3 sm:row-start-1 sm:self-center"
        >
          {corpus.openPdf}
          <ExternalLink aria-hidden="true" className="size-4 shrink-0" />
        </a>
      )}
    </li>
  )
}
