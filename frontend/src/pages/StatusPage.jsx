import React, { useCallback, useEffect, useState } from 'react'
import { getStatus } from '../api'

const time = value => value ? new Date(value).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : null

function SignalCard({ icon, label, value, detail, updated }) {
  return <article className="signal-card">
    <div className="signal-card__top"><span className="signal-card__icon" aria-hidden="true">{icon}</span><span className="signal-card__label">{label}</span></div>
    <div className="signal-card__value">{value}</div>
    <p className="signal-card__detail">{detail}</p>
    <div className="signal-card__updated">{updated ? `Updated ${time(updated)}` : 'Awaiting a recent update'}</div>
  </article>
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
      setStatus(await getStatus())
      setError(null)
    } catch (e) {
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

  const current = signal => signal?.state === 'current'
  const menuItems = status?.menu?.items || []

  return <div className="status-page">
    <section className="hero">
      <div className="hero__copy">
        <span className="eyebrow">{status?.demo ? 'DEMO CAFETERIA BOARD · SYNTHETIC DATA' : 'LIVE CAFETERIA BOARD'}</span>
        <h1>Lunch, at a glance.</h1>
        <p>Check the queue, pickup, seating, and menu before you head over.</p>
        <div className="hero__actions">
          <span className={`service-pill ${status?.closed ? 'service-pill--closed' : ''}`}><span className="service-pill__dot" />{status?.closed ? 'Counter closed' : status?.demo ? 'Demo data' : 'Status board online'}</span>
          <button className="refresh-button" onClick={() => refresh()} disabled={refreshing}>{refreshing ? 'Refreshing…' : '↻ Refresh status'}</button>
        </div>
      </div>
      <div className="hero__art" aria-hidden="true">☕</div>
    </section>

    <div className="board-heading"><div><span className="eyebrow eyebrow--dark">TODAY'S SNAPSHOT</span><h2>Current status</h2></div><span className="as-of">{status?.asOf ? `Checked ${time(status.asOf)}` : 'Checking now'}</span></div>
    {error && <div className="status-error" role="alert">{error} <button onClick={() => refresh()}>Try again</button></div>}
    {loading && <div className="status-loading">Loading cafeteria status…</div>}

    {status && <>
      {status.closed && <div className="closed-banner">The counter is currently closed. Wait estimates may not apply.</div>}
      <div className="signal-grid">
        <SignalCard icon="↗" label="Order queue" value={status.closed ? 'Counter closed' : current(status.orderWait) ? `${status.orderWait.min_minutes}–${status.orderWait.max_minutes} min` : 'Order wait unavailable'} detail="Time from joining the queue to placing an order." updated={status.orderWait.updated_at} />
        <SignalCard icon="◷" label="Pickup wait" value={status.closed ? 'Counter closed' : current(status.pickupWait) ? `${status.pickupWait.min_minutes}–${status.pickupWait.max_minutes} min` : 'Pickup wait unavailable'} detail="Time from placing an order to pickup callout." updated={status.pickupWait.updated_at} />
        <SignalCard icon="▦" label="Seating" value={current(status.seating) ? status.seating.busy ? 'Seating busy' : 'Seating not busy' : 'Seating not recently checked'} detail="A quick crowd check, not a guarantee of an open seat." updated={status.seating.checked_at} />
        <article className="signal-card menu-card">
          <div className="signal-card__top"><span className="signal-card__icon" aria-hidden="true">☰</span><span className="signal-card__label">Menu availability</span></div>
          <div className="signal-card__value">{menuItems.length ? `${menuItems.length} items listed` : 'No items listed yet'}</div>
          <p className="signal-card__detail">Availability is shown only when staff recently confirmed it.</p>
          {menuItems.length ? <ul className="menu-list">{menuItems.map(item => <li key={item.id}><span>{item.name}<small>{item.confirmed_at ? `Confirmed ${time(item.confirmed_at)}` : 'No confirmation yet'}</small></span><strong>{item.status}</strong></li>)}</ul> : <div className="menu-empty">Menu updates will appear here when the counter adds them.</div>}
        </article>
      </div>
    </>}
    <div className="board-note"><span aria-hidden="true">ⓘ</span><p>Estimates come from recent observations and can change. Missing updates are shown clearly instead of guessing.</p></div>
  </div>
}
