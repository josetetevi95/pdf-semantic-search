import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { SearchFeedback } from '@/features/search/components/SearchFeedback'
import { SearchForm } from '@/features/search/components/SearchForm'
import { SearchResults } from '@/features/search/components/SearchResults'
import { isDesktopReader } from '@/features/search/hooks/usePassageNavigation'
import { useSearch } from '@/features/search/hooks/useSearch'
import type { SearchRequest } from '@/features/search/types/searchTypes'
import { useLanguage } from '@/hooks/useLanguage'

export interface SearchPageProps {
  indexStatus: ReactNode
}

export function SearchPage({ indexStatus }: SearchPageProps) {
  const { messages } = useLanguage()
  const { state, search } = useSearch()
  const [query, setQuery] = useState('')
  const [view, setView] = useState<'quick' | 'reader'>('quick')
  const [editing, setEditing] = useState(true)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const resultsHeading = useRef<HTMLHeadingElement>(null)
  const focusQuery = useRef(false)
  const focusResults = useRef(false)
  const hasResults = state.status === 'success' && state.results.length > 0
  const showReader = hasResults && view === 'reader'
  const collapseForm = showReader && !editing
  const idle = state.status === 'idle'

  useLayoutEffect(() => {
    if (editing && focusQuery.current) {
      focusQuery.current = false
      inputRef.current?.focus()
    }
    if (collapseForm && focusResults.current) {
      focusResults.current = false
      const active = document.activeElement
      const focusInForm = inputRef.current?.form?.contains(active)
      if (!isDesktopReader() && (focusInForm || active === document.body)) resultsHeading.current?.focus()
    }
  }, [editing, collapseForm])

  function submit(request: SearchRequest) {
    focusResults.current = view === 'reader'
    setEditing(false)
    void search(request)
  }

  function retry() {
    if (state.status !== 'error') return
    inputRef.current?.focus()
    submit(state.request)
  }

  function editQuery() {
    if (editing) {
      inputRef.current?.focus()
      return
    }
    focusQuery.current = true
    setEditing(true)
  }

  function toggleReader() {
    setView(showReader ? 'quick' : 'reader')
    setEditing(showReader)
  }

  return (
    <main className={`search-page${showReader ? ' search-page-wide' : ''}`}>
      <div className={idle ? 'search-welcome' : undefined}>
        <div className="search-intro">
          <h1>{showReader ? messages.app.readerTitle : messages.app.title}</h1>
          {idle && <p>{messages.search.description}</p>}
          {idle && indexStatus}
        </div>
        <div className={`search-form-area${collapseForm ? ' search-form-collapsed' : ''}`}>
          <SearchForm
            query={query}
            inputRef={inputRef}
            isLoading={state.status === 'loading'}
            showExample={idle}
            onQueryChange={setQuery}
            onSearch={submit}
          />
        </div>
      </div>

      {collapseForm && state.status === 'success' && (
        <div className="query-summary">
          <div>
            <p>{messages.search.label}</p>
            <button type="button" className="text-button" onClick={editQuery}>{messages.search.editQuery}</button>
          </div>
          <p>{state.request.query}</p>
        </div>
      )}

      <SearchFeedback state={state} onRetry={retry} onEdit={editQuery} />
      {hasResults && (
        <SearchResults
          results={state.results}
          submittedQuery={state.request.query}
          showReader={showReader}
          onSwitchView={toggleReader}
          headingRef={resultsHeading}
        />
      )}
    </main>
  )
}
