import { useEffect, useId, useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react'

const desktopQuery = '(width >= 64rem)'

interface ReaderHistory {
  workspace: string
  index: number
}

export function isDesktopReader() {
  return window.matchMedia(desktopQuery).matches
}

function watchDesktopReader(onChange: () => void) {
  const media = window.matchMedia(desktopQuery)
  media.addEventListener('change', onChange)
  return () => media.removeEventListener('change', onChange)
}

export function usePassageNavigation(resultCount: number) {
  const workspace = useId()
  const desktopReader = useSyncExternalStore(watchDesktopReader, isDesktopReader)
  const [selectedIndex, setSelectedIndex] = useState(0)
  const [mobileReader, setMobileReader] = useState(false)
  const buttons = useRef<Array<HTMLButtonElement | null>>([])
  const heading = useRef<HTMLHeadingElement>(null)
  const returnPosition = useRef<{ index: number; top: number } | null>(null)
  const wasMobileReader = useRef(false)

  useEffect(() => {
    function restoreView(event: PopStateEvent) {
      const reader = event.state?.searchReader as ReaderHistory | undefined
      if (reader?.workspace === workspace && reader.index >= 0 && reader.index < resultCount) {
        setSelectedIndex(reader.index)
        setMobileReader(true)
      } else {
        setMobileReader(false)
      }
    }

    window.addEventListener('popstate', restoreView)
    return () => {
      window.removeEventListener('popstate', restoreView)
      if (window.history.state?.searchReader?.workspace === workspace) {
        window.history.replaceState({ ...window.history.state, searchReader: null }, '')
      }
    }
  }, [resultCount, workspace])

  useLayoutEffect(() => {
    const justOpened = mobileReader && !wasMobileReader.current
    const justClosed = !mobileReader && wasMobileReader.current
    wasMobileReader.current = mobileReader
    if (desktopReader) return

    if (mobileReader) {
      const active = document.activeElement
      const focusedResult = active instanceof HTMLButtonElement && buttons.current.includes(active)
      if (justOpened || focusedResult || active === document.body) {
        heading.current?.focus({ preventScroll: justOpened })
        if (justOpened) window.scrollTo(0, 0)
      }
    } else if (justClosed && returnPosition.current) {
      const { index, top } = returnPosition.current
      const button = buttons.current[index]
      button?.focus({ preventScroll: true })
      // Apply the list position after the browser restores the history entry's scroll.
      const frame = window.requestAnimationFrame(() => {
        window.scrollTo(0, top)
        if (button) {
          const bounds = button.getBoundingClientRect()
          if (bounds.bottom <= 0 || bounds.top >= window.innerHeight) {
            button.scrollIntoView({ block: 'nearest' })
          }
        }
      })
      return () => window.cancelAnimationFrame(frame)
    }
  }, [desktopReader, mobileReader])

  function selectPassage(index: number) {
    setSelectedIndex(index)
    const state = window.history.state
    const searchReader: ReaderHistory = { workspace, index }
    if (isDesktopReader()) {
      if (state?.searchReader?.workspace === workspace) {
        window.history.replaceState({ ...state, searchReader }, '')
        if (returnPosition.current) returnPosition.current.index = index
      }
      return
    }

    returnPosition.current = { index, top: window.scrollY }
    window.history.pushState({ ...state, searchReader }, '')
    setMobileReader(true)
  }

  function registerResult(index: number, element: HTMLButtonElement | null) {
    buttons.current[index] = element
  }

  function focusPassage() {
    heading.current?.focus()
  }

  function returnToResults() {
    window.history.back()
  }

  return { selectedIndex, desktopReader, mobileReader, heading, selectPassage, registerResult, focusPassage, returnToResults }
}
