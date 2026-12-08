const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000/api/v1').replace(/\/+$/, '')

export interface HealthResponse {
  status: string
  service: string
}

export interface User {
  id: string
  name: string
  email: string
  base_currency: string
  created_at: string
}

export interface AuthResponse {
  access_token: string
  token_type: 'bearer'
  user: User
}

export class ApiError extends Error {
  readonly status: number

  constructor(
    message: string,
    status: number,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

type RequestOptions = Omit<RequestInit, 'body'> & { body?: BodyInit | object; retryAuth?: boolean }

class ApiClient {
  private readonly baseUrl: string
  private accessToken: string | null = null
  private refreshPromise: Promise<AuthResponse> | null = null

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl
  }

  setAccessToken(token: string | null): void {
    this.accessToken = token
  }

  async request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const { retryAuth = true, ...init } = options
    const response = await this.fetch(path, init)
    if (response.status === 401 && retryAuth && !path.includes('/auth/')) {
      try {
        await this.refresh()
        return this.request<T>(path, { ...options, retryAuth: false })
      } catch {
        this.setAccessToken(null)
        throw new ApiError('Your session has expired. Please sign in again.', 401)
      }
    }

    if (!response.ok) {
      throw new ApiError(await this.readError(response), response.status)
    }
    if (response.status === 204) return undefined as T
    return response.json() as Promise<T>
  }

  async getHealth(signal?: AbortSignal): Promise<HealthResponse> {
    return this.request<HealthResponse>('/health', { method: 'GET', signal })
  }

  async download(path: string, filename: string): Promise<void> {
    const headers = new Headers({ Accept: 'application/octet-stream' })
    if (this.accessToken) headers.set('Authorization', `Bearer ${this.accessToken}`)
    const response = await fetch(`${this.baseUrl}${path}`, { headers, credentials: 'include' })
    if (!response.ok) throw new ApiError(await this.readError(response), response.status)
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = filename
    anchor.click()
    URL.revokeObjectURL(url)
  }

  async refresh(): Promise<AuthResponse> {
    if (!this.refreshPromise) {
      this.refreshPromise = this.request<AuthResponse>('/auth/refresh', {
        method: 'POST',
        retryAuth: false,
      }).then((result) => {
        this.setAccessToken(result.access_token)
        return result
      }).finally(() => {
        this.refreshPromise = null
      })
    }
    return this.refreshPromise
  }

  private async fetch(path: string, options: Omit<RequestOptions, 'retryAuth'>): Promise<Response> {
    const headers = new Headers(options.headers)
    const isFormData = typeof FormData !== 'undefined' && options.body instanceof FormData
    let body: BodyInit | undefined

    if (options.body instanceof FormData || typeof options.body === 'string' || options.body instanceof Blob) {
      body = options.body
    } else if (options.body !== undefined) {
      headers.set('Content-Type', 'application/json')
      body = JSON.stringify(options.body)
    }
    headers.set('Accept', 'application/json')
    if (!isFormData && body === undefined) headers.delete('Content-Type')
    if (this.accessToken && !headers.has('Authorization')) {
      headers.set('Authorization', `Bearer ${this.accessToken}`)
    }
    return fetch(`${this.baseUrl}${path.startsWith('/') ? path : `/${path}`}`, {
      ...options,
      headers,
      body,
      credentials: 'include',
    })
  }

  private async readError(response: Response): Promise<string> {
    try {
      const body = await response.json() as { detail?: unknown; message?: string }
      if (typeof body.detail === 'string') return body.detail
      if (body.detail && typeof body.detail === 'object' && 'message' in body.detail) {
        return String(body.detail.message)
      }
      if (Array.isArray(body.detail)) return body.detail.map((item) => item.msg).join('; ')
      if (body.message) return body.message
    } catch {
      return `Request failed with HTTP ${response.status}.`
    }
    return `Request failed with HTTP ${response.status}.`
  }
}

export const apiClient = new ApiClient(API_BASE_URL)
