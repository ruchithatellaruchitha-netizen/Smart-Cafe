import React, { useCallback, useEffect, useState } from 'react'
import { getStatus } from '../api'

const time = (value) =>
  value ? new Date(value).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : null

function SignalCard({ icon, label, value, detail, updated }) {
  return (
    <article className="signal-card">
      <div className="signal-card__top">
        <span className="signal-card__icon" aria-hidden="true">{icon}</span>
        <span className="signal-card__label">{label}</span>
      </div>
      <div className="signal-card__value">{value}</div>
      <p className="signal-card__detail">{detail}</p>
      <div className="signal-card__updated">
        {updated ? `Updated ${time(updated)}` : 'Awaiting a recent update'}
      </div>
    </article>
  )
}

export const StatusPage = () => {
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [refreshing, setRefreshing] = useState(false)

  const refresh = useCallback(async (initial = false) => {
    if (initial) setLoading(true)
    else setRefreshing(true)
    try {
      const data = await getStatus()
      setStatus(data)
      setError(null)
    } catch (e) {
      // Do not present old values as current when a fresh fetch fails.
      setStatus(null)
      setError(e.message || 'Could not load the cafeteria status.')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    refresh(true)
    const interval = setInterval(() => refresh(), 30000)
    return () => clearInterval(interval)
  }, [refresh])

  const isCurrent = (signal) => signal?.state === 'current'
  const menuItems = status?.menu?.items || []

  const closed = status?.closed === true
  const closedDetail = status?.closedReason === 'schedule'
    ? 'Outside service hours.'
    : 'Cafeteria staff marked the counter closed.'

  return (
    <div className="status-page">
      <section className="hero">
        <div className="hero__copy">
          <span className="eyebrow">
            {status?.demo ? 'DEMO CAFETERIA BOARD · SYNTHETIC DATA' : 'LIVE CAFETERIA BOARD'}
          </span>
          <h1>Lunch, at a glance.</h1>
          <p>Check the queue, pickup, seating, and menu before you head over.</p>
          <div className="hero__actions">
            <span className={`service-pill ${closed ? 'service-pill--closed' : ''}`}>
              <span className="service-pill__dot" />
              {closed ? 'Counter closed' : status?.demo ? 'Demo data' : 'Status board online'}
            </span>
            <button className="refresh-button" onClick={() => refresh()} disabled={refreshing}>
              {refreshing ? 'Refreshing…' : '↻ Refresh status'}
            </button>
          </div>
        </div>
        <div className="hero__art" aria-hidden="true">☕</div>
      </section>

      <div className="board-heading">
        <div>
          <span className="eyebrow eyebrow--dark">TODAY'S SNAPSHOT</span>
          <h2>Current status</h2>
        </div>
        <span className="as-of">{status?.asOf ? `Checked ${time(status.asOf)}` : 'Checking now'}</span>
      </div>

      {error && (
        <div className="status-error" role="alert">
          {error}
          <button onClick={() => refresh()}>Try again</button>
        </div>
      )}
      {loading && <div className="status-loading">Loading cafeteria status…</div>}

      {status && (
        <>
          {closed && (
            <div className="closed-banner" role="status">
              <strong>Closed.</strong> {closedDetail} Wait estimates do not apply.
            </div>
          )}

          <div className="signal-grid">
            <SignalCard
              icon="↗"
              label="Order queue"
              value={
                closed
                  ? 'Closed'
                  : isCurrent(status.orderWait)
                    ? `${status.orderWait.minMinutes}–${status.orderWait.maxMinutes} min`
                    : 'Order wait unavailable'
              }
              detail="Time from joining the queue to order acceptance."
              updated={isCurrent(status.orderWait) ? status.orderWait.updatedAt : null}
            />
            <SignalCard
              icon="◷"
              label="Pickup wait"
              value={
                closed
                  ? 'Closed'
                  : isCurrent(status.pickupWait)
                    ? `${status.pickupWait.minMinutes}–${status.pickupWait.maxMinutes} min`
                    : 'Pickup wait unavailable'
              }
              detail="Time from order acceptance to food handover."
              updated={isCurrent(status.pickupWait) ? status.pickupWait.updatedAt : null}
            />
            <SignalCard
              icon="▦"
              label="Seating"
              value={
                isCurrent(status.seating)
                  ? status.seating.busy
                    ? 'Seating busy'
                    : 'Seating not busy'
                  : 'Seating not recently checked'
              }
              detail="A quick check, not a guarantee of an open seat."
              updated={isCurrent(status.seating) ? status.seating.updatedAt : null}
            />
            <article className="signal-card menu-card">
              <div className="signal-card__top">
                <span className="signal-card__icon" aria-hidden="true">☰</span>
                <span className="signal-card__label">Today's menu</span>
              </div>
              <div className="signal-card__value">
                {menuItems.length ? `${menuItems.length} items listed` : 'No items listed yet'}
              </div>
              <p className="signal-card__detail">
                Each item is current for 30 minutes after staff confirm it.
              </p>
              {menuItems.length ? (
                <ul className="menu-list">
                  {menuItems.map((item) => (
                    <li key={item.id}>
                      <span>
                        {item.name}
                        <small>
                          {item.state === 'current' && item.confirmedAt
                            ? `Confirmed ${time(item.confirmedAt)}`
                            : 'Not recently confirmed'}
                        </small>
                      </span>
                      <strong className={item.state === 'current' ? '' : 'menu-status--expired'}>
                        {item.status}
                      </strong>
                    </li>
                  ))}
                </ul>
              ) : (
                <div className="menu-empty">
                  Today's published menu will appear here after staff publish it.
                </div>
              )}
            </article>
          </div>
        </>
      )}

      <div className="board-note">
        <span aria-hidden="true">ⓘ</span>
        <p>
          Estimates come from recent staff timing observations and can change. Missing or expired updates are shown
          clearly instead of guessing.
        </p>
      </div>
    </div>
  )
}
