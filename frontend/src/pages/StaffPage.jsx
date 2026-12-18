import React, { useEffect, useState } from 'react'
import { getStatus, staffSetSeating, staffSetMenuItem, staffSetClosure } from '../api'
import { useAuth } from '../hooks/useAuth'

export const StaffPage = () => {
  const { role, isSignedIn, signIn, signOut } = useAuth()
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // Fetch status on mount
  useEffect(() => {
    async function fetchStatus() {
      try {
        const data = await getStatus()
        setStatus(data)
      } catch (e) {
        setError(e.message || 'Failed to load status')
      } finally {
        setLoading(false)
      }
    }

    if (isSignedIn) {
      fetchStatus()
    }

    // Refresh every 30 seconds
    const interval = setInterval(fetchStatus, 30000)
    return () => clearInterval(interval)
  }, [isSignedIn])

  if (!isSignedIn) {
    return (
      <div className="auth-screen">
        <h2>Staff Sign-in Required</h2>
        <p>Please sign in to access the staff page.</p>
        <button onClick={() => signIn('staff')}>Sign in as Staff</button>
      </div>
    )
  }

  if (loading || !status) {
    return (
      <div className="staff-loading">
        Loading staff dashboard...
      </div>
    )
  }

  return (
    <div className="staff-page">
      <h2>Staff Dashboard</h2>

      {/* Seating Control */}
      <div className="control-panel">
        <h3>Seating Status</h3>
        <p>Current: {status.seating.message}</p>
        <button
          onClick={() => staffSetSeating(!status.seating.busy)}
          className="control-button"
          disabled={status.seating.busy !== undefined && status.seating.busy === false}
        >
          {status.seating.busy ? 'Mark Seating Not Busy' : 'Mark Seating Busy'}
        </button>
        {status.seating.error && (
          <p className="error">{status.seating.error}</p>
        )}
      </div>

      {/* Menu Controls */}
      <div className="control-panel">
        <h3>Menu Items</h3>
        <p>Staff can update item availability status.</p>
        {/* Menu item form would go here */}
      </div>

      {/* Closure Control */}
      <div className="control-panel">
        <h3>Counter Closure</h3>
        <button
          onClick={() => staffSetClosure(true)}
          className="control-button danger"
        >
          Mark Counter Closed
        </button>
        <button
          onClick={() => staffSetClosure(false)}
          className="control-button"
        >
          Reopen Counter
        </button>
      </div>

      {/* Logout */}
      <div style={{ marginTop: '20px' }}>
        <button onClick={() => signOut()} className="logout-button">
          Sign Out
        </button>
      </div>
    </div>
  )
}