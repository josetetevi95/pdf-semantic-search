import { expect, test } from '@playwright/test'

test.use({ locale: 'fr-FR' })

const pdfUrl = '/documents/pdf?document_name=transport.pdf'
const searchResults = [
  {
    document_name: 'transport.pdf', page_number: 2, chunk_index: 1,
    score: 0.9, text: 'Une piste cyclable relie la gare au centre-ville.',
    source_url: `${pdfUrl}#page=2`,
  },
  {
    document_name: 'transport.pdf', page_number: 1, chunk_index: 0,
    score: 0.7, text: 'La commune finance les travaux de la gare.',
    source_url: `${pdfUrl}#page=1`,
  },
]

test.beforeEach(async ({ page }) => {
  await page.route('**/health', route => route.fulfill({ json: {
    status: 'ok', index_loaded: true, chunk_count: 2, error_code: null,
  } }))
})

test.describe('when the browser prefers English', () => {
  test.use({ locale: 'en-GB' })

  test('uses the browser language and remembers a manual selection after reload', async ({ page }) => {
    await page.goto('/')
    const languageButton = page.getByRole('button', { name: 'Language English' })
    await expect(languageButton).toBeVisible()
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')

    await languageButton.click()
    await page.getByRole('menuitemradio', { name: 'Français' }).click()
    await expect(page.getByRole('button', { name: 'Langue Français' })).toBeVisible()
    await page.reload()
    await expect(page.locator('html')).toHaveAttribute('lang', 'fr')
    await expect(page.getByRole('button', { name: 'Langue Français' })).toBeVisible()
  })
})

for (const { languages, expected } of [
  { languages: ['de-DE', 'en-GB', 'fr-FR'], expected: 'en' },
  { languages: ['de-DE'], expected: 'fr' },
]) {
  test(`uses ${expected} for browser language preferences ${languages.join(', ')}`, async ({ page }) => {
    await page.addInitScript(preferences => {
      Object.defineProperty(navigator, 'languages', { value: preferences })
    }, languages)

    await page.goto('/')
    await expect(page.locator('html')).toHaveAttribute('lang', expected)
    await expect(page.getByRole('button', { name: expected === 'en' ? 'Language English' : 'Langue Français' })).toBeVisible()
  })
}

test('shows readiness and links indexed sources from the corpus', async ({ page }) => {
  await page.route('**/documents', route => route.fulfill({ json: { documents: [
    { document_name: 'transport.pdf', chunk_count: 2, source_url: pdfUrl },
    { document_name: 'unavailable.pdf', chunk_count: 1, source_url: null },
  ] } }))

  await page.goto('/')
  await expect(page.getByText('Index prêt')).toBeVisible()
  await page.getByRole('navigation').getByRole('link', { name: 'Corpus' }).click()
  await expect(page.getByRole('heading', { name: 'Corpus documentaire' })).toBeVisible()
  const document = page.getByRole('listitem').filter({ hasText: 'transport.pdf' })
  await expect(document.getByRole('link', { name: /Ouvrir le PDF/ })).toHaveAttribute('href', pdfUrl)
  await expect(page.getByRole('listitem').filter({ hasText: 'unavailable.pdf' }).getByRole('link')).toHaveCount(0)
})

test('links the cited passage in the PDF and preserves selection across viewport changes', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.route('**/search', route => route.fulfill({ json: {
    query: 'piste cyclable', results: searchResults,
  } }))

  await page.goto('/')
  await page.getByRole('textbox', { name: 'Votre question' }).fill('piste cyclable')
  const request = page.waitForRequest(request => request.url().endsWith('/search'))
  await page.getByRole('button', { name: 'Rechercher' }).click()
  expect((await request).postDataJSON()).toEqual({ query: 'piste cyclable' })
  const firstPdf = page.getByRole('link', { name: 'Ouvrir le PDF' }).first()
  await expect(firstPdf).toHaveAttribute('href', /#page=2:~:text=/)
  expect(decodeURIComponent((await firstPdf.getAttribute('href')) ?? '')).toBe(
    `${pdfUrl}#page=2:~:text=${searchResults[0].text}`,
  )

  await page.getByRole('button', { name: 'Ouvrir le lecteur' }).click()
  await page.getByRole('button', { name: /transport\.pdf Page 2/ }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'transport.pdf' })).toBeFocused()
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.getByRole('button', { name: /transport\.pdf Page 1/ }).click()
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(page.getByRole('heading', { level: 1, name: 'transport.pdf' })).toBeFocused()
  await page.goBack()
  await expect(page.getByRole('button', { name: /transport\.pdf Page 1/ })).toBeFocused()
  await page.goForward()
  await expect(page.getByRole('region', { name: 'Passage sélectionné' }).getByText('Page 1')).toBeVisible()
  const selectedPdf = page.getByRole('link', { name: 'Ouvrir le PDF' })
  expect(decodeURIComponent((await selectedPdf.getAttribute('href')) ?? '')).toBe(
    `${pdfUrl}#page=1:~:text=${searchResults[1].text}`,
  )
})

test('keeps the header inside the viewport with enlarged text', async ({ page }) => {
  await page.setViewportSize({ width: 640, height: 900 })
  const missingFonts: string[] = []
  page.on('response', response => {
    if (response.status() >= 400 && new URL(response.url()).pathname.endsWith('.ttf')) {
      missingFonts.push(response.url())
    }
  })

  await page.goto('/')
  await page.addStyleTag({ content: 'html { font-size: 200% !important }' })
  await page.evaluate(() => document.fonts.ready)
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(640)
  await expect(page.getByRole('button', { name: /Langue Français/ })).toBeInViewport()
  await expect(page.getByRole('link', { name: 'Corpus' })).toBeInViewport()
  expect(missingFonts).toEqual([])
})

test('offers a link back to search for unknown pages', async ({ page }) => {
  await page.goto('/missing-page')
  await expect(page.getByRole('heading', { name: 'Page introuvable' })).toBeVisible()
  await page.getByRole('link', { name: 'Retour à la recherche' }).click()
  await expect(page.getByRole('heading', { name: 'Recherche rapide' })).toBeVisible()
})

test('preserves the question and retries after a connection failure', async ({ page }) => {
  await page.route('**/search', route => route.fulfill({
    json: { query: 'piste cyclable', results: searchResults },
  }))
  await page.route('**/search', route => route.abort('failed'), { times: 1 })

  await page.goto('/')
  const question = page.getByRole('textbox', { name: 'Votre question' })
  await question.fill('piste cyclable')
  await page.getByRole('button', { name: 'Rechercher' }).click()
  await expect(page.getByRole('alert')).toContainText('Impossible de joindre le serveur.')
  await expect(question).toHaveValue('piste cyclable')
  await page.getByRole('button', { name: 'Réessayer' }).click()
  await expect(page.getByRole('heading', { name: '2 passages trouvés' })).toBeVisible()
})

test('shows an error when a search payload contains malformed passages', async ({ page }) => {
  await page.route('**/search', route => route.fulfill({
    json: { query: 'budget', results: [{ ...searchResults[0], text: { content: 'invalid' } }] },
  }))

  await page.goto('/')
  await page.getByRole('textbox', { name: 'Votre question' }).fill('budget')
  await page.getByRole('button', { name: 'Rechercher' }).click()
  await expect(page.getByRole('alert')).toContainText('La réponse du serveur est illisible ou incomplète.')
  await expect(page.getByRole('article')).toHaveCount(0)
})

test('shows the PDF error page when the server sends the page status', async ({ page }) => {
  await page.route('**/documents/pdf?**', async route => {
    const shell = await route.fetch({ url: new URL('/', route.request().url()).href })
    await route.fulfill({
      response: shell,
      status: 404,
      body: (await shell.text()).replace('</head>', '<meta name="pdf-search-error" content="404"></head>'),
    })
  })

  const response = await page.goto('/documents/pdf?document_name=missing.pdf')
  expect(response?.status()).toBe(404)
  await expect(page.getByRole('heading', { name: 'PDF introuvable' })).toBeVisible()
  await page.getByRole('main').getByRole('link', { name: 'Ouvrir le corpus' }).click()
  await expect(page.getByRole('heading', { name: 'Corpus documentaire' })).toBeVisible()
})

test('stops waiting for an unresponsive request', async ({ page }) => {
  await page.clock.install()
  let releaseRequest: () => void = () => {}
  const pendingRequest = new Promise<void>(resolve => { releaseRequest = resolve })
  await page.route('**/search', async route => {
    await pendingRequest
    await route.abort().catch(() => {})
  })

  try {
    await page.goto('/')
    await page.getByRole('textbox', { name: 'Votre question' }).fill('budget')
    const request = page.waitForRequest(response => response.url().endsWith('/search'))
    await page.getByRole('button', { name: 'Rechercher' }).click()
    await request
    await page.clock.fastForward(15_001)
    await expect(page.getByRole('alert')).toContainText('Le serveur a mis trop de temps à répondre.')
    await expect(page.getByRole('button', { name: 'Rechercher' })).toBeEnabled()
    await expect(page.getByRole('button', { name: 'Réessayer' })).toBeVisible()
  } finally {
    releaseRequest()
  }
})

test('lets users edit a rejected question', async ({ page }) => {
  await page.route('**/search', route => route.fulfill({ status: 422, json: { detail: [] } }))

  await page.goto('/')
  const question = page.getByRole('textbox', { name: 'Votre question' })
  await question.fill('budget')
  await page.getByRole('button', { name: 'Rechercher' }).click()
  await expect(page.getByRole('alert')).toContainText('Vérifiez votre question')
  await expect(page.getByRole('button', { name: 'Réessayer' })).toHaveCount(0)
  await page.getByRole('button', { name: 'Modifier' }).click()
  await expect(question).toBeFocused()
  await expect(question).toHaveValue('budget')
})

test('rechecks the index after a startup error', async ({ page }) => {
  let indexReady = false
  await page.route('**/health', route => indexReady ? route.fallback() : route.fulfill({
    status: 503,
    json: { status: 'unavailable', index_loaded: false, chunk_count: 0, error_code: 'index_not_found' },
  }))

  await page.goto('/')
  await expect(page.getByText('Aucun index n’a été trouvé.', { exact: false })).toBeVisible()
  indexReady = true
  await page.getByRole('button', { name: 'Vérifier à nouveau' }).click()
  await expect(page.getByText('Index prêt')).toBeVisible()
})

test('recovers the corpus after the server becomes available', async ({ page }) => {
  let indexReady = false
  await page.route('**/documents', route => indexReady
    ? route.fulfill({ json: { documents: [{
      document_name: 'transport.pdf', chunk_count: 2, source_url: pdfUrl,
    }] } })
    : route.fulfill({ status: 503, json: {
      detail: 'The service is temporarily unavailable.', error_code: 'index_corrupted',
    } }))

  await page.goto('/corpus')
  await expect(page.getByRole('alert')).toContainText('L’index est illisible ou incomplet.')
  await expect(page.getByRole('listitem')).toHaveCount(0)
  indexReady = true
  await page.getByRole('button', { name: 'Réessayer' }).click()
  await expect(page.getByRole('heading', { name: 'transport.pdf' })).toBeVisible()
})

test('shows a recovery page if a React screen cannot render', async ({ page }) => {
  await page.addInitScript(() => {
    const formatNumber = Number.prototype.toLocaleString
    Number.prototype.toLocaleString = function (...args) {
      if (this.valueOf() === 2) throw new Error('Test rendering failure')
      return Reflect.apply(formatNumber, this, args)
    }
  })

  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Une erreur inattendue est survenue' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Recharger la page' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Retour à la recherche' })).toHaveAttribute('href', '/')
})
