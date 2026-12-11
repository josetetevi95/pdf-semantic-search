import { Search } from 'lucide-react'
import { useState, type FormEvent, type RefObject } from 'react'
import { Spinner } from '@/components/Spinner'
import type { SearchRequest } from '@/features/search/types/searchTypes'
import { useLanguage } from '@/hooks/useLanguage'

export interface SearchFormProps {
  inputRef: RefObject<HTMLTextAreaElement | null>
  query: string
  isLoading: boolean
  showExample: boolean
  onQueryChange: (query: string) => void
  onSearch: (request: SearchRequest) => void
}

export function SearchForm({
  inputRef, query, isLoading, showExample, onQueryChange, onSearch,
}: SearchFormProps) {
  const { messages } = useLanguage()
  const t = messages.search
  const [invalid, setInvalid] = useState(false)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (isLoading) return
    const question = query.trim()
    if (!question) {
      setInvalid(true)
      inputRef.current?.focus()
      return
    }
    onSearch({ query: question })
  }

  function updateQuestion(value: string) {
    setInvalid(false)
    onQueryChange(value)
  }

  return (
    <form className="search-form" onSubmit={submit} role="search">
      <label htmlFor="question">{t.label}</label>
      <div className="search-controls">
        <div className="search-field">
          <Search aria-hidden="true" className="size-5" />
          <textarea
            id="question"
            rows={1}
            enterKeyHint="search"
            ref={inputRef}
            value={query}
            placeholder={t.placeholder}
            aria-invalid={invalid || undefined}
            aria-describedby={invalid ? 'question-error' : undefined}
            onChange={event => updateQuestion(event.target.value)}
            onKeyDown={event => {
              if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing) return
              event.preventDefault()
              event.currentTarget.form?.requestSubmit()
            }}
          />
        </div>
        <button className="button button-primary" type="submit" aria-disabled={isLoading}>
          {isLoading && <Spinner />}
          {isLoading ? t.loading : t.submit}
        </button>
      </div>
      {invalid && <p id="question-error" className="question-error" role="alert">{t.required}</p>}
      {showExample && (
        <div className="search-example">
          <span>{t.exampleLabel}</span>
          <button type="button" className="text-button" onClick={() => {
            updateQuestion(t.example)
            inputRef.current?.focus()
          }}>{t.example}</button>
        </div>
      )}
    </form>
  )
}
