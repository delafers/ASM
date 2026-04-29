const TOKEN_KEY = 'bpm_access_token'

export function getApiBase(): string {
  return import.meta.env.VITE_API_BASE ?? ''
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean } = {},
): Promise<T> {
  const { skipAuth, headers: hdrs, ...rest } = options
  const headers = new Headers(hdrs)
  if (!headers.has('Content-Type') && rest.body && !(rest.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  if (!skipAuth) {
    const t = getToken()
    if (t) headers.set('Authorization', `Bearer ${t}`)
  }
  const url = `${getApiBase()}${path.startsWith('/') ? path : `/${path}`}`
  const res = await fetch(url, { ...rest, headers })
  if (res.status === 401) {
    setToken(null)
    throw new ApiError(401, 'Требуется вход')
  }
  const text = await res.text()
  let data: unknown = null
  if (text) {
    try {
      data = JSON.parse(text) as unknown
    } catch {
      data = text
    }
  }
  if (!res.ok) {
    let msg = text || res.statusText
    if (typeof data === 'object' && data !== null && 'detail' in data) {
      const d = (data as { detail: unknown }).detail
      if (Array.isArray(d)) {
        msg = d.map((x) => (typeof x === 'object' && x && 'msg' in x ? String((x as { msg: unknown }).msg) : String(x))).join('; ')
      } else if (typeof d === 'string') {
        msg = d
      } else {
        msg = JSON.stringify(d)
      }
    }
    throw new ApiError(res.status, msg)
  }
  return data as T
}

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}
