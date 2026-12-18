import { useEffect, useState, type ReactNode } from 'react'
import { apiRequest } from './api'
import { AuthContext } from './authContextInstance'

interface AuthUser {
  id: number
  name: string
  email: string
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [loading, setLoading] = useState(() => Boolean(localStorage.getItem('smarttrip_token')))

  useEffect(() => {
    const token = localStorage.getItem('smarttrip_token')
    if (!token) return

    apiRequest('/api/auth/me')
      .then(setUser)
      .catch(() => {
        localStorage.removeItem('smarttrip_token')
        setUser(null)
      })
      .finally(() => setLoading(false))
  }, [])

  const saveSession = (data: any) => {
    localStorage.setItem('smarttrip_token', data.access_token)
    setUser(data.user)
  }

  const login = async (email: string, password: string) => {
    const data = await apiRequest('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    })
    saveSession(data)
  }

  const register = async (name: string, email: string, password: string) => {
    const data = await apiRequest('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ name, email, password }),
    })
    saveSession(data)
  }

  const logout = () => {
    localStorage.removeItem('smarttrip_token')
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  )
}
