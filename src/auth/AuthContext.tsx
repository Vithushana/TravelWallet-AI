import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, apiClient } from '../lib/api'
import type { AuthResponse, User } from '../lib/api'

interface AuthContextValue {
  user: User | null
  loading: boolean
  bootstrapError: string | null
  signIn: (email: string, password: string, rememberMe: boolean) => Promise<void>
  signOut: () => Promise<void>
  refreshProfile: () => Promise<User>
  setUser: (user: User) => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)
  const [bootstrapError, setBootstrapError] = useState<string | null>(null)

  const acceptSession = useCallback((session: AuthResponse) => {
    apiClient.setAccessToken(session.access_token)
    setUser(session.user)
    setBootstrapError(null)
  }, [])

  useEffect(() => {
    let active = true
    apiClient.refresh()
      .then((session) => {
        if (active) acceptSession(session)
      })
      .catch((error: unknown) => {
        if (!active) return
        apiClient.setAccessToken(null)
        if (error instanceof ApiError && error.status !== 401) {
          setBootstrapError(error.message)
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [acceptSession])

  const signIn = useCallback(async (email: string, password: string, rememberMe: boolean) => {
    const session = await apiClient.request<AuthResponse>('/auth/login', {
      method: 'POST',
      body: { email, password, remember_me: rememberMe },
      retryAuth: false,
    })
    acceptSession(session)
  }, [acceptSession])

  const signOut = useCallback(async () => {
    try {
      await apiClient.request<void>('/auth/logout', { method: 'POST', retryAuth: false })
    } finally {
      apiClient.setAccessToken(null)
      setUser(null)
    }
  }, [])

  const refreshProfile = useCallback(async () => {
    const profile = await apiClient.request<User>('/users/me')
    setUser(profile)
    return profile
  }, [])

  const value = useMemo(
    () => ({ user, loading, bootstrapError, signIn, signOut, refreshProfile, setUser }),
    [user, loading, bootstrapError, signIn, signOut, refreshProfile],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used within AuthProvider.')
  return context
}
