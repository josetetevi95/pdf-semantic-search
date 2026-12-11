export interface HealthResponse {
  status: 'ok' | 'unavailable'
  index_loaded: boolean
  chunk_count: number
  error_code: string | null
}
