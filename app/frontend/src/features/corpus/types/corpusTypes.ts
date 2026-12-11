export interface IndexedDocument {
  document_name: string
  chunk_count: number
  source_url: string | null
}

export interface DocumentsResponse {
  documents: IndexedDocument[]
}
