import { apiFetch, setToken } from './client'
import type { UserMe } from '../types/api'

export async function login(email: string, password: string): Promise<void> {
  const body = new URLSearchParams()
  body.set('username', email)
  body.set('password', password)
  const res = await apiFetch<{ access_token: string; token_type: string }>(
    '/api/v1/auth/login',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: body.toString(),
      skipAuth: true,
    },
  )
  setToken(res.access_token)
}

export async function fetchMe(): Promise<UserMe> {
  return apiFetch<UserMe>('/api/v1/auth/me')
}

export function logout(): void {
  setToken(null)
}
