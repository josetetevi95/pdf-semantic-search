import { ArrowLeft, CircleAlert, FileSearch, RotateCw } from 'lucide-react'
import { useLayoutEffect } from 'react'
import type { ErrorPageKind } from '@/features/errors/types/errorPageKind'
import { useLanguage } from '@/hooks/useLanguage'

export interface ErrorPageProps {
  kind: ErrorPageKind
}

export function ErrorPage({ kind }: ErrorPageProps) {
  const { language, messages: { errorPages } } = useLanguage()
  const { title, description } = errorPages[kind]
  const pdf = kind.startsWith('pdf')
  const canReload = kind === 'pdfUnavailable' || kind === 'unexpected'
  const Icon = canReload ? CircleAlert : FileSearch

  useLayoutEffect(() => {
    document.documentElement.lang = language
    document.title = `${title} · Datapolitics`
  }, [language, title])

  return (
    <main className="mx-auto max-w-[1264px] px-4 pt-12 pb-16 sm:px-8 sm:pt-16">
      <div className="max-w-2xl rounded-2xl border border-rule bg-white p-5 sm:p-8">
        <Icon aria-hidden="true" className="mb-4 size-8 text-accent" />
        <h1 className="text-3xl leading-tight font-bold tracking-tight wrap-anywhere sm:text-4xl">
          {title}
        </h1>
        <p className="mt-3 leading-relaxed text-muted">{description}</p>
        <div className="mt-6 flex flex-wrap gap-3">
          <a className="button button-primary" href={pdf ? '/corpus' : '/'}>
            <ArrowLeft aria-hidden="true" className="size-4 shrink-0" />
            {pdf ? errorPages.backToCorpus : errorPages.backToSearch}
          </a>
          {canReload && (
            <button type="button" className="button button-outline" onClick={() => window.location.reload()}>
              <RotateCw aria-hidden="true" className="size-4 shrink-0" />
              {errorPages.reload}
            </button>
          )}
        </div>
      </div>
    </main>
  )
}
