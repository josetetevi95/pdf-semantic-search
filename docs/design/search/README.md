# Datapolitics document search

This design supports an analyst searching indexed public PDFs. The English mockups use fictional documents and passages. The interface supports French and English.

| View | User task |
| --- | --- |
| [First visit](home.png) | Enter a question or edit the example. |
| [Desktop results](desktop-results.png) | Switch between passages while keeping the ranked list visible. |
| [Mobile list and reader](mobile-reader.png) | Read a passage, then return to the same position in the list. |
| [Search states](search-states.png) | Follow a pending request, revise a question or retry after an error. |
| Corpus | Browse the documents in the index and open available PDFs. |

## Layout

Prefer an installed copy of TT Fors. Local builds can use TT Fors Trial in four weights (400, 500, 600 and 700) when the files are available in `app/frontend/src/assets/fonts/fors-trial/`. The folder is git-ignored and excluded from Docker, so the app registers only the font files present at build time. Inter and the system sans-serif font are the remaining fallbacks in Tailwind's `--font-sans` stack. Set body text to at least 16 px and desktop reading text to 18 px with a 1.65 line height. Keep the reading column around 60–68 characters wide. Use white surfaces on a cool gray background (#F4F6FA), dark text (#182032) and indigo (#484BC4) for actions, focus and selection. The theme tokens live in `app/frontend/src/index.css`. Give the selected item a visible side marker. Treat page references as text.

Center the workspace at a maximum content width of 1,200 px (1,264 px including side padding). From 1,024 px up, allocate about 36% to the result list and the remaining space to the reader. Allow both columns to shrink. Below that breakpoint, show the list and the reader as successive views. Below 768 px, stack the field and button, use 16–20 px side margins and omit the welcome illustration. Give controls a minimum height of 44 px.

Wrap full filenames, including long unbroken segments, using `overflow-wrap: anywhere`. Limit list previews to two lines. Preserve paragraph breaks in the full passage and use normal page scrolling for long text.

## Search and reading

1. Selecting the example fills and focuses the question field. Trim the query before sending it to `POST /search`. The API applies its configured result limit. For a blank question, focus the field and prompt the user to enter a question.
2. Keep the question during loading, prevent duplicate submissions and clear earlier results when sending a new request.
3. Preserve the order of `results` and report its actual length. On desktop, select the first passage initially. On mobile, show the list first and provide an Edit button for the submitted question. Scope the selection to its query.
4. Each result includes the exact filename, page, passage number and a short preview. Repeat its citation above the full text in the reader. Display `page_number` as supplied and use `chunk_index + 1` for the human-readable passage number.
5. In quick results and the reader, offer an Open PDF link when the API supplies a source URL for the document. Open it in a new tab so the search stays open. Preserve the cited page in the URL and add a text fragment for the selected passage. Viewers that support PDF text fragments can scroll to and highlight the matching text. A viewer that cannot locate the passage can still use the page reference. Keep the citation selectable.
6. On mobile, both the return control and browser Back restore the list and focus the selected passage. Restore the list scroll position and bring the selection into view when it is offscreen. Use the actual result count in the return label. Preserve the question and selection on resize. When a mobile reader session is open and the selection changes on desktop, browser Forward restores the latest selection.

## States and accessibility

| State | Behavior |
| --- | --- |
| Loading | Announce the search once through a persistent status region. Hide decorative elements from assistive technology and respect reduced-motion preferences. |
| Results | Announce the returned count. Keep the similarity score out of the reading view. An unrelated question can still return the closest passages. |
| Empty | Show the empty state only after a successful response with an empty list. Keep the form available for another search. |
| Error | Announce the failure through an alert and keep the question. Distinguish connection failures, timeouts, malformed responses, server failures, rate limits and rejected requests. On HTTP `503`, show the known cause from the response's `error_code` ([API contract](../../api.md#error-codes)). An unrecognized code uses the generic unavailable message. Retry resubmits the failed request. A rejected request offers to edit the question. Search submits the current input. |

Use native controls, visible labels and a 2 px offset focus ring. In the split-view design, expose each result as a button in an ordered list. Include its filename and page in its accessible name. Mark the current desktop selection with `aria-current="true"`, keep focus on the selected button and offer a skip link to the reader. On mobile, expose the passage heading at level one and focus it when opening the reader. On desktop, keep the page title at level one and the passage heading at level two. When closing the submitted form removes the focused control, move focus to the results heading.

## Frontend entry point

`App.tsx` selects the page for the current route. Under `app/frontend/src/features/<name>/`, each feature keeps pages in `pages/` and shared types in `types/`.

The React page at `/` opens in quick search mode. Below the introduction, show the index readiness check and then the indexed passage count or the reason search is unavailable. Enter a question and press Enter to display the ranked passages with full text and citations. Use the reader button above the results to switch to the desktop workspace or the mobile list. Both views use the same search response and the same draft question. The language selector updates the interface and keeps the original query, filenames and passage text.

The header provides Search and Corpus links and marks the active page. The page at `/corpus` lists indexed filenames and the number of indexed passages per document. Offer an Open PDF link when the document is available. The list shows pending, empty and error states, with a retry action on errors. The index status also offers a new check when unavailable.

HTTP requests time out after 15 seconds, including time spent waiting for the response body. A malformed response uses the error state and leaves the result or document list empty. Unknown pages offer a link back to Search. Missing, invalid and temporarily unavailable PDF links offer a link to the corpus. Unexpected server or React rendering errors offer a way to reload or return to Search. Temporary PDF errors also offer a reload.

On first visit, the interface uses the first supported language in the browser's preference list, including regional variants such as `en-GB` and `fr-CA`. It falls back to French if none match. Choosing a language in the header applies it immediately and remembers it for future visits in the same browser.

The language button shows the current language, its flag and a chevron that points up while the menu is open. The menu aligns with the button's right edge and marks the active language with a check. Use the arrow keys to navigate, Enter or Space to select, and Escape to close and restore focus to the button. The flags are decorative. The accessible names use the language labels.

The results, reader, form and search state live in `app/frontend/src/features/search/`. The mobile reader adds a history entry when a passage opens so the browser Back button can return to the result list. Empty and error states use the shared status component. The frontend calls the existing `POST /search` API contract. The desktop welcome illustration is a decorative WebP generated with ImageGen from the home mockup.

## Integration checks

- At a width of 320 px and at 200% zoom, check an unbroken filename and a passage with multiple paragraphs. The citation and full text should remain available without horizontal scrolling.
- Using the keyboard, open two passages from different pages of the same file. Check the citation in the reader and the return position on mobile.
- Open a passage on mobile, switch to desktop and select a different passage. Return to the mobile viewport, then use browser Back and Forward. Verify that Forward restores the desktop selection.
- Check the readiness feedback on Search and Corpus navigation in both languages. From the corpus and from a cited passage, open an available PDF.
- Exercise a successful empty response, a network failure and a successful retry. Check the retained question, the request count and the state announcement.
