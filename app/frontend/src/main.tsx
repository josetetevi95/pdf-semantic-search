import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '@/index.css'
import App from '@/App.tsx'
import { AppErrorBoundary } from '@/layout/AppErrorBoundary'

// The licensed trial files are optional and excluded from Docker builds.
const trialFonts = import.meta.glob<string>('./assets/fonts/fors-trial/*.ttf', {
  eager: true,
  import: 'default',
  query: '?url',
})
const trialFontWeights = { regular: '400', medium: '500', demibold: '600', bold: '700' }
for (const [fileName, weight] of Object.entries(trialFontWeights)) {
  const source = trialFonts[`./assets/fonts/fors-trial/${fileName}.ttf`]
  if (source) {
    document.fonts.add(new FontFace('TT Fors Trial', `url("${source}") format("truetype")`, {
      display: 'swap',
      weight,
    }))
  }
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AppErrorBoundary>
      <App />
    </AppErrorBoundary>
  </StrictMode>,
)
