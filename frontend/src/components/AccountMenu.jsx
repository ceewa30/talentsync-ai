import { useContext, useEffect, useRef, useState } from 'react'
import {
  ChevronDown,
  LogOut,
  RefreshCw,
  ShieldCheck,
  UserRound,
} from 'lucide-react'

import { api } from '../api.js'
import { AccountContext } from './AccountContext.js'
import './AccountMenu.css'


function ProfileForm({ user }) {
  const [name, setName] = useState(user.display_name || '')
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState(null)

  async function submit(event) {
    event.preventDefault()

    if (saving) return

    setSaving(true)
    setNotice(null)

    try {
      const updated = await api.updateProfile(
        name.trim() || null
      )

      setName(updated.display_name || '')

      setNotice({
        ok: true,
        text: 'Profile saved successfully.',
      })
    } catch (error) {
      setNotice({
        ok: false,
        text: error.message,
      })
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="account-form" onSubmit={submit}>
      <label htmlFor="display-name">
        Display name
      </label>

      <input
        id="display-name"
        value={name}
        autoComplete="nickname"
        maxLength={100}
        disabled={saving}
        onChange={(event) => setName(event.target.value)}
      />

      <label htmlFor="profile-email">
        Email address
      </label>

      <input
        id="profile-email"
        type="email"
        value={user.email}
        readOnly
      />

      <div className="account-detail">
        <span>Account role</span>
        <strong>{user.role || 'Not available'}</strong>
      </div>

      {notice && (
        <p
          role={notice.ok ? 'status' : 'alert'}
          className={
            notice.ok
              ? 'account-success'
              : 'account-error'
          }
        >
          {notice.text}
        </p>
      )}

      <button
        className="account-primary"
        type="submit"
        disabled={saving}
      >
        {saving ? 'Saving...' : 'Save profile'}
      </button>
    </form>
  )
}


function PasswordForm() {
  const [current, setCurrent] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()

    if (saving) return

    setError('')

    if (password !== confirm) {
      setError('New passwords do not match.')
      return
    }

    if (password.length < 15 || password.length > 128) {
      setError('Use a password containing 15–128 characters.')
      return
    }

    if (current === password) {
      setError('Choose a different new password.')
      return
    }

    setSaving(true)

    try {
      await api.changePassword(current, password)
    } catch (err) {
      setError(err.message)
    } finally {
      setCurrent('')
      setPassword('')
      setConfirm('')
      setSaving(false)
    }
  }

  return (
    <form className="account-form" onSubmit={submit}>
      <label htmlFor="current-password">
        Current password
      </label>

      <input
        id="current-password"
        type="password"
        autoComplete="current-password"
        value={current}
        maxLength={128}
        required
        disabled={saving}
        onChange={(event) => setCurrent(event.target.value)}
      />

      <label htmlFor="new-password">
        New password
      </label>

      <input
        id="new-password"
        type="password"
        autoComplete="new-password"
        value={password}
        minLength={15}
        maxLength={128}
        required
        disabled={saving}
        onChange={(event) => setPassword(event.target.value)}
      />

      <label htmlFor="confirm-password">
        Confirm new password
      </label>

      <input
        id="confirm-password"
        type="password"
        autoComplete="new-password"
        value={confirm}
        minLength={15}
        maxLength={128}
        required
        disabled={saving}
        onChange={(event) => setConfirm(event.target.value)}
      />

      <p className="account-hint">
        Changing your password signs out all active sessions.
      </p>

      {error && (
        <p role="alert" className="account-error">
          {error}
        </p>
      )}

      <button
        className="account-primary"
        type="submit"
        disabled={saving}
      >
        {saving ? 'Changing...' : 'Change password'}
      </button>
    </form>
  )
}


function Usage() {
  const [usage, setUsage] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    setLoading(true)
    setError('')
    setUsage(null)

    api.getAIUsage(controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return

        if (
          !Number.isSafeInteger(data.requests_used) ||
          data.requests_used < 0 ||
          !Number.isSafeInteger(data.daily_limit) ||
          data.daily_limit <= 0
        ) {
          throw new Error('Invalid usage response.')
        }

        setUsage(data)
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setError(err.message)
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })

    return () => controller.abort()
  }, [refreshKey])

  return (
    <div className="account-usage">
      <div className="account-usage-header">
        <h3>Daily AI usage</h3>

        <button
          type="button"
          disabled={loading}
          aria-label="Refresh AI usage"
          onClick={() => setRefreshKey((value) => value + 1)}
        >
          <RefreshCw size={17} />
        </button>
      </div>

      {loading && (
        <p role="status">Loading usage...</p>
      )}

      {error && (
        <p role="alert" className="account-error">
          {error}
        </p>
      )}

      {usage && (
        <>
          <p className="account-usage-number">
            {usage.requests_used} / {usage.daily_limit}
          </p>

          <progress
            className="account-progress"
            value={Math.min(
              usage.requests_used,
              usage.daily_limit
            )}
            max={usage.daily_limit}
            aria-label="Daily AI quota usage"
          />

          <p className="account-remaining">
            {Math.max(
              0,
              usage.daily_limit - usage.requests_used
            )} requests remaining
          </p>
        </>
      )}
    </div>
  )
}


export default function AccountMenu() {
  const { session, onSignOut, logoutBusy } =
    useContext(AccountContext)

  const [open, setOpen] = useState(false)
  const [section, setSection] = useState('profile')

  const menuRef = useRef(null)
  const buttonRef = useRef(null)

  const { user } = session

  const name = user.display_name || user.email
  const initial = name.charAt(0).toUpperCase()

  useEffect(() => {
    if (!open) return

    function handleClick(event) {
      if (!menuRef.current?.contains(event.target)) {
        setOpen(false)
      }
    }

    function handleKey(event) {
      if (event.key === 'Escape') {
        setOpen(false)
        buttonRef.current?.focus()
      }
    }

    document.addEventListener('pointerdown', handleClick)
    document.addEventListener('keydown', handleKey)

    return () => {
      document.removeEventListener('pointerdown', handleClick)
      document.removeEventListener('keydown', handleKey)
    }
  }, [open])

  return (
    <div className="account-menu" ref={menuRef}>
      <button
        ref={buttonRef}
        type="button"
        className="account-trigger"
        aria-label="Account and profile settings"
        aria-expanded={open}
        aria-controls={open ? 'account-panel' : undefined}
        onClick={() => {
          if (!open) setSection('profile')
          setOpen((value) => !value)
        }}
      >
        <span className="account-avatar">
          {initial}
        </span>

        <span className="account-trigger-name">
          {user.display_name || 'Account'}
        </span>

        <ChevronDown size={16} />
      </button>

      {open && (
        <section
          id="account-panel"
          className="account-panel"
          aria-label="Account settings"
        >
          <div className="account-profile">
            <span className="account-avatar account-avatar-large">
              {initial}
            </span>

            <div className="account-identity">
              <strong>
                {user.display_name || 'My account'}
              </strong>

              <p>{user.email}</p>

              <span className="account-active">
                Active account
              </span>
            </div>
          </div>

          <div className="account-sections">
            <button
              type="button"
              aria-pressed={section === 'profile'}
              onClick={() => setSection('profile')}
            >
              <UserRound size={16} />
              Profile
            </button>

            <button
              type="button"
              aria-pressed={section === 'security'}
              onClick={() => setSection('security')}
            >
              <ShieldCheck size={16} />
              Security
            </button>
          </div>

          {section === 'profile' ? (
            <>
              <ProfileForm user={user} />
              <hr />
              <Usage />
            </>
          ) : (
            <PasswordForm />
          )}

          <hr />

          <p className="account-hint">
            Session expires{' '}
            {new Date(session.expiresAt).toLocaleTimeString()}
          </p>

          <button
            type="button"
            className="account-logout"
            disabled={logoutBusy}
            onClick={onSignOut}
          >
            <LogOut size={18} />
            Sign out all sessions
          </button>
        </section>
      )}
    </div>
  )
}