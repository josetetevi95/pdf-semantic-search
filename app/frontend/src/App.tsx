import { useLayoutEffect } from 'react'
import { CorpusPage } from '@/features/corpus/pages/CorpusPage'
import { ErrorPage } from '@/features/errors/pages/ErrorPage'
import type { ErrorPageKind } from '@/features/errors/types/errorPageKind'
import { IndexStatus } from '@/features/index-status/components/IndexStatus'
import { AppHeader } from '@/layout/AppHeader'
import { SearchPage } from '@/features/search/pages/SearchPage'
import { useLanguage } from '@/hooks/useLanguage'

export default function App() {
  const { language, messages } = useLanguage()
  const path = window.location.pathname.replace(/\/+$/, '') || '/'
  const status = document.querySelector<HTMLMetaElement>('meta[name="pdf-search-error"]')?.content
  const errorPage = findErrorPage(path, status)
  const page = errorPage ? 'error' : path === '/corpus' ? 'corpus' : 'search'
  const title = page === 'search' ? messages.app.title : messages.corpus.title

  useLayoutEffect(() => {
    if (errorPage) return
    document.documentElement.lang = language
    document.title = `${title} · Datapolitics`
  }, [errorPage, language, title])

  return (
    <>
      <AppHeader page={page} />
      {page === 'search' && <SearchPage indexStatus={<IndexStatus />} />}
      {page === 'corpus' && <CorpusPage />}
      {errorPage && <ErrorPage kind={errorPage} />}
    </>
  )
}

function findErrorPage(path: string, status: string | undefined): ErrorPageKind | null {
  if (status === '500') return 'unexpected'
  if (path === '/documents/pdf') {
    if (status === '422') return 'pdfInvalid'
    if (status === '503') return 'pdfUnavailable'
    if (status === '404') return 'pdfNotFound'
  }
  if (status === '404') return 'notFound'
  return path === '/' || path === '/corpus' ? null : 'notFound'
}
