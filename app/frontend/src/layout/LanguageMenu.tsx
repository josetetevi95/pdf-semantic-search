import { Check, ChevronDown } from 'lucide-react'
import { useId, useLayoutEffect, useRef, useState, type KeyboardEvent } from 'react'
import { useLanguage } from '@/hooks/useLanguage'
import type { Language } from '@/lang/catalogs'

const languages = [
  { code: 'fr', flag: '🇫🇷' },
  { code: 'en', flag: '🇬🇧' },
] as const satisfies readonly { code: Language; flag: string }[]

export function LanguageMenu() {
  const { language, messages, setLanguage } = useLanguage()
  const [isOpen, setIsOpen] = useState(false)
  const control = useRef<HTMLDivElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const menu = useRef<HTMLDivElement>(null)
  const openingIndex = useRef(0)
  const id = useId()
  const labelId = `${id}-label`
  const valueId = `${id}-value`
  const menuId = `${id}-menu`
  const selected = languages.find(option => option.code === language)

  useLayoutEffect(() => {
    if (!isOpen) return

    menu.current?.querySelectorAll('button')[openingIndex.current]?.focus()

    function dismissOutside(event: PointerEvent) {
      if (event.target instanceof Node && !control.current?.contains(event.target)) {
        setIsOpen(false)
      }
    }

    document.addEventListener('pointerdown', dismissOutside)
    return () => document.removeEventListener('pointerdown', dismissOutside)
  }, [isOpen])

  function closeAndRestoreFocus() {
    setIsOpen(false)
    trigger.current?.focus()
  }

  function focusFromTrigger(event: KeyboardEvent<HTMLButtonElement>) {
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return

    event.preventDefault()
    openingIndex.current = event.key === 'ArrowDown' ? 0 : languages.length - 1
    if (isOpen) {
      menu.current?.querySelectorAll('button')[openingIndex.current]?.focus()
    } else {
      setIsOpen(true)
    }
  }

  function navigateMenu(event: KeyboardEvent<HTMLDivElement>) {
    const options = Array.from(event.currentTarget.querySelectorAll('button'))
    const active = options.findIndex(option => option === document.activeElement)
    const last = options.length - 1
    let next: number

    switch (event.key) {
      case 'Tab':
        if (!event.shiftKey) return
        event.preventDefault()
        closeAndRestoreFocus()
        return
      case 'Escape':
        event.preventDefault()
        closeAndRestoreFocus()
        return
      case 'ArrowDown':
        next = active === last ? 0 : active + 1
        break
      case 'ArrowUp':
        next = active <= 0 ? last : active - 1
        break
      case 'Home':
        next = 0
        break
      case 'End':
        next = last
        break
      default:
        return
    }

    event.preventDefault()
    options[next]?.focus()
  }

  return (
    <div
      className="language-control"
      ref={control}
      onBlur={event => {
        if (!event.currentTarget.contains(event.relatedTarget)) setIsOpen(false)
      }}
    >
      <span className="sr-only" id={labelId}>{messages.app.language}</span>
      <button
        type="button"
        className="language-trigger"
        ref={trigger}
        aria-labelledby={`${labelId} ${valueId}`}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        aria-controls={isOpen ? menuId : undefined}
        onKeyDown={focusFromTrigger}
        onClick={() => {
          openingIndex.current = 0
          setIsOpen(!isOpen)
        }}
      >
        <span className="language-flag" aria-hidden="true">{selected?.flag}</span>
        <span id={valueId} lang={language}>{messages.app.languages[language]}</span>
        <ChevronDown className="language-chevron" aria-hidden="true" />
      </button>

      {isOpen && (
        <div
          className="language-menu"
          id={menuId}
          role="menu"
          aria-labelledby={labelId}
          ref={menu}
          onKeyDown={navigateMenu}
        >
          {languages.map(({ code, flag }) => (
            <button
              key={code}
              type="button"
              role="menuitemradio"
              aria-checked={language === code}
              tabIndex={-1}
              className="language-option"
              onClick={() => {
                setLanguage(code)
                closeAndRestoreFocus()
              }}
            >
              <span className="language-flag" aria-hidden="true">{flag}</span>
              <span lang={code}>{messages.app.languages[code]}</span>
              {language === code && <Check className="language-check" aria-hidden="true" />}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
