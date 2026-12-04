import type {
  ApiError,
  ChatReply,
  HealthResponse,
  Memory,
  MemoryInput,
} from '../types/api'
import { signOut as firebaseSignOut } from 'firebase/auth'
import { auth } from './firebase'

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1'

export class ApiRequestError extends Error {
  public readonly code: string

  constructor(error: ApiError) {
    super(error.message)
    this.name = 'ApiRequestError'
    this.code = error.code
  }
}

async function request<T>(path: string, options: RequestInit = {}, mayRefreshToken = true): Promise<T> {
  const user = auth?.currentUser
  if (!user) throw new ApiRequestError({ code: 'AUTH_REQUIRED', message: 'Please sign in to continue.' })
  const headers = new Headers(options.headers)
  headers.set('Content-Type', 'application/json')
  try {
    headers.set('Authorization', `Bearer ${await user.getIdToken()}`)
  } catch {
    throw new ApiRequestError({
      code: 'AUTH_UNAVAILABLE',
      message: 'BayMax could not verify your sign-in. Please check your connection and try again.',
    })
  }

  let response: Response
  try {
    response = await fetch(`${apiBaseUrl}${path}`, { ...options, headers })
  } catch {
    throw new ApiRequestError({
      code: 'API_UNAVAILABLE',
      message: 'BayMax could not reach its secure service. Please check that the backend is running and try again.',
    })
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null) as ApiError | { detail?: ApiError } | null
    const error = body && 'code' in body ? body : body && 'detail' in body ? body.detail : null
    if (response.status === 401) {
      if (mayRefreshToken) {
        try {
          await user.getIdToken(true)
        } catch {
          if (auth) await firebaseSignOut(auth)
          throw new ApiRequestError({ code: 'INVALID_TOKEN', message: 'Your sign-in expired. Please sign in again.' })
        }
        return request(path, options, false)
      }
      if (auth) await firebaseSignOut(auth)
      throw new ApiRequestError({ code: 'INVALID_TOKEN', message: 'Your sign-in expired. Please sign in again.' })
    }
    throw new ApiRequestError(error && typeof error.message === 'string'
      ? error
      : { code: 'API_REQUEST_FAILED', message: 'BayMax could not complete that request. Please try again.' })
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export function getHealth(): Promise<HealthResponse> {
  return request('/health')
}

export function createMemory(memory: MemoryInput): Promise<Memory> {
  return request('/memories', { method: 'POST', body: JSON.stringify(memory) })
}

export function updateMemory(id: string, memory: MemoryInput): Promise<Memory> {
  return request(`/memories/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify(memory) })
}

export function deleteMemory(id: string): Promise<void> {
  return request(`/memories/${encodeURIComponent(id)}`, { method: 'DELETE' })
}

export function sendMessage(conversationId: string, content: string): Promise<ChatReply> {
  return request(`/conversations/${encodeURIComponent(conversationId)}/messages`, {
    method: 'POST',
    body: JSON.stringify({ content }),
  })
}
