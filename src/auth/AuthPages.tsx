import { useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { Eye, EyeOff, Plane } from 'lucide-react'
import { apiClient, ApiError } from '../lib/api'
import { useAuth } from './AuthContext'
import './AuthPages.css'

function AuthFrame({ children, title, description }: {
  children: ReactNode
  title: string
  description: string
}) {
  return (
    <main className="auth-page">
      <section className="auth-card">
        <Link className="auth-brand" to="/login">
          <span className="auth-brand-mark"><Plane size={20} /></span>
          <span>TravelWallet <b>AI</b></span>
        </Link>
        <header className="auth-heading">
          <h1>{title}</h1>
          <p>{description}</p>
        </header>
        {children}
      </section>
      <p className="auth-footnote">Plan Smart. Travel Better. Spend Wisely.</p>
    </main>
  )
}

function AuthAlert({ children, kind = 'error' }: { children: ReactNode; kind?: 'error' | 'success' }) {
  return <div className={`auth-alert ${kind}`} role={kind === 'error' ? 'alert' : 'status'}>{children}</div>
}

function PasswordInput({ label, value, onChange, autoComplete }: {
  label: string
  value: string
  onChange: (value: string) => void
  autoComplete: string
}) {
  const [visible, setVisible] = useState(false)
  return (
    <label className="auth-field">
      <span>{label}</span>
      <div className="password-field">
        <input
          required
          type={visible ? 'text' : 'password'}
          value={value}
          autoComplete={autoComplete}
          onChange={(event) => onChange(event.target.value)}
        />
        <button type="button" className="password-toggle" aria-label={visible ? 'Hide password' : 'Show password'} onClick={() => setVisible(!visible)}>
          {visible ? <EyeOff size={17} /> : <Eye size={17} />}
        </button>
      </div>
    </label>
  )
}

function useAuthRedirect() {
  const { user, loading } = useAuth()
  if (loading) return { redirect: null, loading: true }
  if (user) return { redirect: <Navigate to="/dashboard" replace />, loading: false }
  return { redirect: null, loading: false }
}

export function LoginPage() {
  const { signIn, bootstrapError } = useAuth()
  const navigate = useNavigate()
  const [search] = useSearchParams()
  const redirect = search.get('next')
  const state = useAuthRedirect()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(true)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  if (state.loading) return <AuthLoading />
  if (state.redirect) return state.redirect

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await signIn(email, password, remember)
      navigate(redirect?.startsWith('/') ? redirect : '/dashboard', { replace: true })
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Unable to sign in. Try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthFrame title="Welcome back" description="Sign in to continue to your account.">
      {bootstrapError && <AuthAlert>{bootstrapError}</AuthAlert>}
      {error && <AuthAlert>{error}</AuthAlert>}
      <form className="auth-form" onSubmit={submit}>
        <label className="auth-field"><span>Email address</span><input type="email" required autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} /></label>
        <PasswordInput label="Password" value={password} onChange={setPassword} autoComplete="current-password" />
        <div className="auth-row">
          <label className="remember-label"><input type="checkbox" checked={remember} onChange={(event) => setRemember(event.target.checked)} /> Remember me</label>
          <Link to="/forgot-password">Forgot password?</Link>
        </div>
        <button className="auth-submit" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
      </form>
      <p className="auth-switch">New to TravelWallet? <Link to="/register">Create an account</Link></p>
    </AuthFrame>
  )
}

export function RegisterPage() {
  const state = useAuthRedirect()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  if (state.loading) return <AuthLoading />
  if (state.redirect) return state.redirect

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setNotice('')
    if (password !== confirm) {
      setError('Passwords do not match.')
      return
    }
    setBusy(true)
    try {
      const result = await apiClient.request<{ message: string }>('/auth/register', {
        method: 'POST',
        body: { name, email, password },
        retryAuth: false,
      })
      setNotice(result.message)
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Unable to create your account.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthFrame title="Create your account" description="Start managing your money and travel in one place.">
      {error && <AuthAlert>{error}</AuthAlert>}
      {notice && <AuthAlert kind="success">{notice} <Link to="/login">Sign in</Link></AuthAlert>}
      <form className="auth-form" onSubmit={submit}>
        <label className="auth-field"><span>Full name</span><input required minLength={2} maxLength={80} autoComplete="name" value={name} onChange={(event) => setName(event.target.value)} /></label>
        <label className="auth-field"><span>Email address</span><input required type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} /></label>
        <PasswordInput label="Password (12+ characters, upper/lowercase and number)" value={password} onChange={setPassword} autoComplete="new-password" />
        <PasswordInput label="Confirm password" value={confirm} onChange={setConfirm} autoComplete="new-password" />
        <button className="auth-submit" disabled={busy}>{busy ? 'Creating account…' : 'Create account'}</button>
      </form>
      <p className="auth-switch">Already registered? <Link to="/login">Sign in</Link></p>
    </AuthFrame>
  )
}

export function ForgotPasswordPage() {
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setNotice('')
    const data = new FormData(event.currentTarget)
    try {
      const result = await apiClient.request<{ message: string }>('/auth/forgot-password', {
        method: 'POST',
        body: { email: String(data.get('email') ?? '') },
        retryAuth: false,
      })
      setNotice(result.message)
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Unable to request a password reset.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthFrame title="Reset your password" description="Enter your email and we’ll send a reset link if an account exists.">
      {notice && <AuthAlert kind="success">{notice}</AuthAlert>}
      {error && <AuthAlert>{error}</AuthAlert>}
      <form className="auth-form" onSubmit={submit}>
        <label className="auth-field"><span>Email address</span><input required type="email" name="email" autoComplete="email" /></label>
        <button className="auth-submit" disabled={busy}>{busy ? 'Sending…' : 'Send reset link'}</button>
      </form>
      <p className="auth-switch"><Link to="/login">Back to sign in</Link></p>
    </AuthFrame>
  )
}

export function ResetPasswordPage() {
  const [params] = useSearchParams()
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const token = params.get('token')
    if (!token) {
      setError('The reset link is missing its one-time token.')
      return
    }
    if (password !== confirm) {
      setError('Passwords do not match.')
      return
    }
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const result = await apiClient.request<{ message: string }>('/auth/reset-password', {
        method: 'POST',
        body: { token, new_password: password },
        retryAuth: false,
      })
      setNotice(result.message)
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Unable to reset your password.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthFrame title="Choose a new password" description="Create a strong password for your account.">
      {notice && <AuthAlert kind="success">{notice} <Link to="/login">Sign in</Link></AuthAlert>}
      {error && <AuthAlert>{error}</AuthAlert>}
      <form className="auth-form" onSubmit={submit}>
        <PasswordInput label="New password" value={password} onChange={setPassword} autoComplete="new-password" />
        <PasswordInput label="Confirm new password" value={confirm} onChange={setConfirm} autoComplete="new-password" />
        <button className="auth-submit" disabled={busy}>{busy ? 'Saving…' : 'Reset password'}</button>
      </form>
    </AuthFrame>
  )
}

export function AuthLoading() {
  return <main className="auth-page"><div className="auth-loading" role="status">Checking your session…</div></main>
}
