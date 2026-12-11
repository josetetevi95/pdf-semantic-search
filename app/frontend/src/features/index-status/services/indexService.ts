import type { HealthResponse } from '@/features/index-status/types/indexStatusTypes'
import { getJson, isJsonObject } from '@/lib/httpClient'

export function readIndexHealth(signal: AbortSignal): Promise<HealthResponse> {
  return getJson('/health', isHealthResponse, { signal, acceptedStatuses: [503] })
}

function isHealthResponse(body: unknown, status: number): body is HealthResponse {
  if (!isJsonObject(body) || typeof body.chunk_count !== 'number'
    || !Number.isSafeInteger(body.chunk_count) || body.chunk_count < 0
    || (body.error_code !== null && typeof body.error_code !== 'string')) return false

  return (status === 200 && body.status === 'ok' && body.index_loaded === true)
    || (status === 503 && body.status === 'unavailable' && body.index_loaded === false)
}
