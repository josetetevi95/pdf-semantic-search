// Shared HTTP client: JSON requests and error handling.

const requestTimeoutMs = 15_000

type TransportFailure = 'network' | 'timeout' | 'invalidResponse'
export type RequestFailure = TransportFailure | 'server' | 'rejected' | 'rateLimited' | 'unknown'

class TransportError extends Error {
  readonly kind: TransportFailure

  constructor(kind: TransportFailure) {
    super(kind)
    this.name = 'TransportError'
    this.kind = kind
  }
}

export class HttpError extends Error {
  readonly status: number
  // `error_code` of the API's error body; `null` when the answer carried none.
  readonly errorCode: string | null

  constructor(status: number, message: string, errorCode: string | null = null) {
    super(message)
    this.name = 'HttpError'
    this.status = status
    this.errorCode = errorCode
  }
}

interface JsonOptions {
  signal?: AbortSignal
  acceptedStatuses?: readonly number[]
}

type Validate<T> = (body: unknown, status: number) => body is T

export function getJson<TResponse>(
  path: string,
  validate: Validate<TResponse>,
  options?: JsonOptions,
): Promise<TResponse> {
  return requestJson(path, {}, validate, options)
}

export function postJson<TResponse>(
  path: string,
  body: unknown,
  validate: Validate<TResponse>,
  signal?: AbortSignal,
): Promise<TResponse> {
  return requestJson(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }, validate, { signal })
}

async function requestJson<TResponse>(
  path: string,
  init: RequestInit,
  validate: Validate<TResponse>,
  { signal, acceptedStatuses = [] }: JsonOptions = {},
): Promise<TResponse> {
  const request = new AbortController()
  const abort = () => request.abort(signal?.reason)
  signal?.throwIfAborted()
  signal?.addEventListener('abort', abort, { once: true })
  const timeout = window.setTimeout(
    () => request.abort(new TransportError('timeout')),
    requestTimeoutMs,
  )

  try {
    const response = await fetch(path, { ...init, signal: request.signal })
    if (!response.ok && !acceptedStatuses.includes(response.status)) {
      const errorCode = await readErrorCode(response)
      request.signal.throwIfAborted()
      throw new HttpError(response.status, response.statusText, errorCode)
    }

    const body: unknown = await response.json()
    if (!validate(body, response.status)) throw new TransportError('invalidResponse')
    return body
  } catch (error) {
    request.signal.throwIfAborted()
    if (error instanceof SyntaxError) throw new TransportError('invalidResponse')
    if (error instanceof TypeError) throw new TransportError('network')
    throw error
  } finally {
    window.clearTimeout(timeout)
    signal?.removeEventListener('abort', abort)
  }
}

export function classifyRequestError(error: unknown): RequestFailure {
  if (error instanceof TransportError) return error.kind
  if (error instanceof HttpError) {
    if (error.status === 429) return 'rateLimited'
    if (error.status >= 500) return 'server'
    if (error.status >= 400) return 'rejected'
  }
  return 'unknown'
}

export function isJsonObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

// An error can also come from a proxy, with a body that is not the API's JSON.
async function readErrorCode(response: Response): Promise<string | null> {
  try {
    const body: unknown = await response.json()
    if (isJsonObject(body) && typeof body.error_code === 'string') return body.error_code
  } catch {
    // Not JSON: the status alone describes the failure.
  }
  return null
}
