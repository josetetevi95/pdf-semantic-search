import { useLanguage } from '@/hooks/useLanguage'
import { LanguageMenu } from '@/layout/LanguageMenu'

export interface AppHeaderProps {
  page: 'search' | 'corpus' | 'error'
}

export function AppHeader({ page }: AppHeaderProps) {
  const { messages: { app } } = useLanguage()

  return (
    <header className="app-header">
      <div className="app-header-inner">
        <div className="brand-home">
          <a className="brand" href="/">
            <img className="brand-icon" src="/datapolitics.svg" alt="" width="28" height="28" />
            <span>Datapolitics</span>
          </a>
        </div>
        <nav className="app-nav" aria-label={app.navigation}>
          <a href="/" aria-current={page === 'search' ? 'page' : undefined}>
            {app.searchLink}
          </a>
          <a href="/corpus" aria-current={page === 'corpus' ? 'page' : undefined}>
            {app.corpusLink}
          </a>
        </nav>
        <LanguageMenu />
      </div>
    </header>
  )
}
