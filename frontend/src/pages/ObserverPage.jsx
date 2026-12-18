import React, { useEffect, useState } from 'react'
import { observerRecordObservation, observerCompleteObservation } from '../api'
import { useAuth } from '../hooks/useAuth'

export const ObserverPage = () => {
  const { role, isSignedIn, signIn } = useAuth()
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [observations, setObservations] = useState([])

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

    fetchStatus()

    // Refresh every 30 seconds
    const interval = setInterval(fetchStatus, 30000)
    return () => clearInterval(interval)
  }, [])

  if (!isSignedIn) {
    return (
      <div className="auth-screen">
        <h2>Observer Sign-in Required</h2>
        <p>Please sign in to access the observer page.</p>
        <button onClick={() => signIn('observer')}>Sign in as Observer</button>
      </div>
    )
  }

  if (loading || !status) {
    return (
      <div className="observer-loading">
        Loading observer dashboard...
      </div>
    )
  }

  return (
    <div className="observer-page">
      <h2>Observer - Record Wait Timings</h2>

      {/* Order Wait Observation Form */}
      <div className="observation-form">
        <h3>Record Order Wait</h3>
        <p>
          Time from joining the queue to order acceptance. Observer samples these
          times to help calculate the order wait estimate.
        </p>

        <label>
          Queue entered at (HH:MM:SS):
          <input
            type="time"
            id="queueEntered"
            step="60"
            onChange={(e) => setQueueEntered(e.target.value)}
          />
        </label>

        <label>
          Order accepted at (HH:MM:SS):
          <input
            type="time"
            id="orderAccepted"
            step="60"
            onChange={(e) => setOrderAccepted(e.target.value)}
          />
        </label>

        <button
          onClick={() => recordObservation('order_accepted_at')}
          className="form-button"
          disabled={!queueEntered || !orderAccepted}
        >
          Record Order Acceptance
        </button>
      </div>

      {/* Pickup Wait Observation Form */}
      <div className="observation-form">
        <h3>Record Pickup Wait</h3>
        <p>
          Time from order acceptance to order number callout. Observer samples these
          times to help calculate the pickup wait estimate.
        </p>

        <label>
          Order accepted at (HH:MM:SS):
          <input
            type="time"
            id="pickupQueueAccepted"
            step="60"
            onChange={(e) => setPickupQueueAccepted(e.target.value)}
          />
        </label>

        <label>
          Order number called at (HH:MM:SS):
          <input
            type="time"
            id="calloutAt"
            step="60"
            onChange={(e) => setCalloutAt(e.target.value)}
          />
        </label>

        <button
          onClick={() => recordObservation('callout_at')}
          className="form-button"
          disabled={!pickupQueueAccepted || !calloutAt}
        >
          Record Callout
        </button>
      </div>

      {/* Recorded Observations List */}
      <div className="observations-list">
        <h3>Recorded Observations</h3>
        {observations.length === 0 && (
          <p>No observations recorded yet.</p>
        )}
        <ul>
          {observations.map((obs) => (
            <li key={obs.id}>
              {obs.queue_entered_at && (
                <span>Queue entered: {new Date(obs.queue_entered_at).toLocaleTimeString()}</span>
              )}
              {obs.order_accepted_at && (
                <span> · Order accepted: {new Date(obs.order_accepted_at).toLocaleTimeString()}</span>
              )}
              {obs.callout_at && (
                <span> · Callout: {new Date(obs.callout_at).toLocaleTimeString()}</span>
              )}
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}