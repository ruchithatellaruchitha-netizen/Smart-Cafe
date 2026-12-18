import React, { useEffect, useState } from 'react'
import { getStatus } from '../api'

export const StatusPage = () => {
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    async function fetchStatus() {
      setLoading(true)
      setError(null)
      try {
        const data = await getStatus()
        setStatus(data)
      } catch (e) {
        setError(
          e.message || 'Failed to load status. Please retry.'
        )
      } finally {
        setLoading(false)
      }
    }

    fetchStatus()

    // Refresh every 30 seconds to keep signals fresh
    const interval = setInterval(fetchStatus, 30000)
    return () => clearInterval(interval)
  }, [refreshKey])

  if (loading) {
    return (
      <div className="status-loading">
        Loading status...
      </div>
    )
  }

  if (error) {
    return (
      <div className="status-error">
        <p>{error}</p>
        <button
          onClick={() => setRefreshKey((r) => r + 1)}
          className="retry-button"
        >
          Retry
        </button>
      </div>
    )
  }

  if (!status) {
    return <div>No status available</div>
  }

  return (
    <div className="status-page">
      {status.closed && (
        <div className="closed-banner">
          <p>Closed</p>
        </div>
      )}

      <div className="signals-row">
        {/* Order Wait Signal */}
        <div className="signal-card">
          <h3>Order Wait</h3>
          <p>{status.orderWait.message}</p>
          {status.orderWait.updated_at && (
            <small>Last updated: {new Date(status.orderWait.updated_at).toLocaleTimeString()}</small>
          )}
        </div>

        {/* Pickup Wait Signal */}
        <div className="signal-card">
          <h3>Pickup Wait</h3>
          <p>{status.pickupWait.message}</p>
          {status.pickupWait.updated_at && (
            <small>Last updated: {new Date(status.pickupWait.updated_at).toLocaleTimeString()}</small>
          )}
        </div>
      </div>

      <div className="signals-row">
        {/* Seating Status */}
        <div className="signal-card">
          <h3>Seating</h3>
          <p>{status.seating.message}</p>
          {status.seating.checked_at && (
            <small>Checked: {new Date(status.seating.checked_at).toLocaleTimeString()}</small>
          )}
        </div>

        {/* Menu Status */}
        <div className="signal-card">
          <h3>Menu</h3>
          <p>{status.menu.state === 'current' ? 'Items available' : 'No recent confirmations'}</p>
          {status.menu.items.length > 0 && (
            <ul>
              {status.menu.items.map((item) => (
                <li key={item.id}>
                  {item.name}: {item.status}
                  {item.confirmed_at && (
                    <small> · confirmed {new Date(item.confirmed_at).toLocaleTimeString()}</small>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  )
}