import React, { useState } from 'react'

export const LoginPage = ({ onLogin, notice }) => {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)

  const submit = async (event) => {
    event.preventDefault()
    if (!username.trim() || !password) {
      setError('Enter your username and password.')
      return
    }
    setSubmitting(true)
    setError(null)
    try {
      await onLogin(username.trim(), password)
    } catch (e) {
      setError(e.message || 'Sign-in failed.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="auth-page">
      <section className="auth-card">
        <span className="eyebrow eyebrow--dark">SMART CAMPUS CAFETERIA</span>
        <h1>Sign in</h1>
        <p className="auth-lede">
          Students view today's published status. Cafeteria staff update the menu, seating, closure, and timing observations.
        </p>
        {notice && <div className="auth-notice" role="status">{notice}</div>}
        {error && <div className="form-error" role="alert">{error}</div>}
        <form onSubmit={submit} className="auth-form">
          <label htmlFor="username">Username</label>
          <input
            id="username"
            name="username"
            type="text"
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            disabled={submitting}
            required
          />
          <label htmlFor="password">Password</label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            disabled={submitting}
            required
          />
          <button type="submit" className="primary-button" disabled={submitting}>
            {submitting ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
        <p className="auth-note">Access is read-only for students. Staff features appear only for staff accounts.</p>
      </section>
    </div>
  )
}
