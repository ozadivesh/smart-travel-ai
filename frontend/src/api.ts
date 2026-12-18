export const API_URL = import.meta.env.VITE_API_URL || ''

export async function apiRequest(path: string, options: RequestInit = {}) {
  const token = localStorage.getItem('smarttrip_token')
  const headers = new Headers(options.headers || {})
  if (!headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json')
  }
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), 15000)

  try {
    const response = await fetch(`${API_URL}${path}`, { ...options, headers, signal: controller.signal })
    const text = await response.text()
    let data: any = null
    if (text) {
      try {
        data = JSON.parse(text)
      } catch {
        data = text
      }
    }

    if (!response.ok) {
      const message = data?.error?.message || data?.detail || data?.message || `Request failed (${response.status})`
      const error = new Error(message) as Error & { status?: number }
      error.status = response.status
      throw error
    }
    return data
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      const timeoutError = new Error('The server took too long to respond. Please try again.') as Error & { status?: number }
      timeoutError.status = 0
      throw timeoutError
    }
    if (error instanceof Error) {
      const requestError = error as Error & { status?: number }
      if (!requestError.status) {
        const networkError = new Error('Unable to connect to SmartTrip AI. Please check that the server is running.') as Error & { status?: number }
        networkError.status = 0
        throw networkError
      }
    }
    throw error
  } finally {
    window.clearTimeout(timeout)
  }
}
