import { useState, useSyncExternalStore } from 'react'
import { getSession, register, signIn, signOut, subscribeSession } from '../auth.js'
import './AuthGate.css'
import { AccountContext } from './AccountContext.js'

export default function AuthGate({ children }) {
  const session = useSyncExternalStore(subscribeSession, getSession, getSession)
  const [mode, setMode] = useState('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      if (mode === 'register') await register(email, password)
      await signIn(email, password)
      setPassword('')
      setEmail('')
      setMode('login')
    } catch (err) {
      setPassword('')
      setError(err.message || 'Sign-in failed.')
    } finally {
      setBusy(false)
    }
  }

  async function logout() {
    setBusy(true)
    setError('')
    try {
      await signOut()
    } catch {
      setError('Signed out locally. Server-side session revocation could not be confirmed.')
    } finally {
      setBusy(false)
    }
  }

  if (session) {
    return (
      <AccountContext.Provider
        key={session.generation}
        value={{
          session,
          onSignOut: logout,
          logoutBusy: busy,
        }}
      >
        {children}
      </AccountContext.Provider>
    )
  }

  return <main className="auth-page">
    <section className="auth-panel" aria-labelledby="auth-title">
      <div className="auth-brand">TalentSync <span>AI</span></div>
      <h1 id="auth-title">{mode === 'login' ? 'Sign in' : 'Create your account'}</h1>
      <form onSubmit={submit}>
        <label htmlFor="auth-email">Email</label>
        <input id="auth-email" type="email" autoComplete="username" required value={email}
          onChange={event => setEmail(event.target.value)} disabled={busy} />
        <label htmlFor="auth-password">Password</label>
        <input id="auth-password" type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
          minLength={mode === 'register' ? 12 : undefined} maxLength={128} required value={password}
          onChange={event => setPassword(event.target.value)} disabled={busy} />
        {mode === 'register' && <p className="auth-hint">Use at least 12 characters. Registration must be enabled by the server administrator.</p>}
        {error && <p role="alert" className="auth-error">{error}</p>}
        <button className="auth-primary" type="submit" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}</button>
      </form>
      <button className="auth-toggle" type="button" disabled={busy} onClick={() => {
        setMode(mode === 'login' ? 'register' : 'login')
        setPassword('')
        setError('')
      }}>{mode === 'login' ? 'Create an account' : 'Already registered? Sign in'}</button>
    </section>
  </main>
}
