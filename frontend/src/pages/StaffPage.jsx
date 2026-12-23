import React, { useCallback, useEffect, useState } from 'react'
import {
  addDraftItem,
  copyYesterdayMenu,
  deleteDraftItem,
  getDraftMenu,
  getStatus,
  markFoodReceived,
  markOrderAccepted,
  publishMenu,
  setClosure,
  setSeating,
  startObservation,
  updateDraftItem,
} from '../api'

const time = (value) =>
  value ? new Date(value).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit', second: '2-digit' }) : null

const DRAFT_STATUSES = ['Not yet confirmed', 'Available', 'Running low', 'Sold out']

function DraftRow({ item, disabled, onSave, onDelete }) {
  const [name, setName] = useState(item.name)
  const [status, setStatus] = useState(item.status)

  useEffect(() => {
    setName(item.name)
    setStatus(item.status)
  }, [item])

  const dirty = name.trim() !== item.name || status !== item.status

  return (
    <li className="draft-row">
      <div className="draft-row__fields">
        <input
          type="text"
          aria-label={`Item name for ${item.name}`}
          value={name}
          maxLength={200}
          onChange={(e) => setName(e.target.value)}
          disabled={disabled}
        />
        <select
          aria-label={`Availability for ${item.name}`}
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          disabled={disabled}
        >
          {DRAFT_STATUSES.map((option) => (
            <option key={option} value={option}>{option}</option>
          ))}
        </select>
      </div>
      <div className="draft-row__actions">
        <button
          type="button"
          className="small-button"
          disabled={disabled || !dirty || !name.trim()}
          onClick={() => onSave(item.id, { name: name.trim(), status })}
        >
          Save item
        </button>
        <button
          type="button"
          className="small-button small-button--danger"
          disabled={disabled}
          onClick={() => onDelete(item.id, item.name)}
        >
          Remove
        </button>
        <span className="draft-row__meta">
          {status === 'Not yet confirmed'
            ? 'Not yet confirmed'
            : item.confirmedAt && status === item.status
              ? `Saved ${time(item.confirmedAt)}`
              : 'Unsaved changes'}
        </span>
      </div>
    </li>
  )
}

export const StaffPage = () => {
  const [status, setStatus] = useState(null)
  const [draft, setDraft] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState(null)
  const [syncError, setSyncError] = useState(null)

  const [pending, setPending] = useState(null)
  const [actionError, setActionError] = useState(null)
  const [notice, setNotice] = useState(null)

  const [activeObservation, setActiveObservation] = useState(null)
  const [completedCount, setCompletedCount] = useState(0)

  const [newItemName, setNewItemName] = useState('')
  const [newItemStatus, setNewItemStatus] = useState('Not yet confirmed')

  const loadAll = useCallback(async () => {
    setLoading(true)
    setLoadError(null)
    try {
      const [nextStatus, nextDraft] = await Promise.all([getStatus(), getDraftMenu()])
      setStatus(nextStatus)
      setDraft(nextDraft)
    } catch (e) {
      setLoadError(e.message || 'Could not load the staff dashboard.')
    } finally {
      setLoading(false)
    }
  }, [])

  const refreshStatus = useCallback(async (showError = true) => {
    try {
      const data = await getStatus()
      setStatus(data)
      setSyncError(null)
      return data
    } catch (e) {
      if (showError) setSyncError(e.message || 'Could not refresh status.')
      return null
    }
  }, [])

  useEffect(() => {
    loadAll()
    const interval = setInterval(() => refreshStatus(true), 30000)
    return () => clearInterval(interval)
  }, [loadAll, refreshStatus])

  const run = async (key, action) => {
    setPending(key)
    setActionError(null)
    setNotice(null)
    try {
      return await action()
    } catch (e) {
      setActionError(e.message || 'Could not save changes. Try again.')
      return null
    } finally {
      setPending(null)
    }
  }

  // ── Seating ────────────────────────────────────────────────────────
  const saveSeating = async (busy) => {
    const result = await run('seating', () => setSeating(busy))
    if (result) {
      setStatus((prev) => ({
        ...prev,
        seating: {
          state: 'current',
          busy: result.busy,
          updatedAt: result.checkedAt,
          message: result.message,
        },
      }))
      setNotice(`Seating saved: ${result.message}.`)
    }
  }

  // ── Closure ────────────────────────────────────────────────────────
  const saveClosure = async (closed) => {
    const result = await run('closure', () => setClosure(closed))
    if (result) {
      setStatus((prev) => ({
        ...prev,
        closed: result.closed,
        closedReason: result.closed ? 'manual' : prev.closedReason === 'schedule' ? 'schedule' : null,
      }))
      setNotice(result.closed ? 'Counter closure saved.' : 'Counter reopen request saved.')
      // Refresh so the schedule remains authoritative outside service hours.
      await refreshStatus(true)
    }
  }

  // ── Timing observations ────────────────────────────────────────────
  const observationBusy = pending === 'observation'
  const canJoin = !activeObservation || Boolean(activeObservation.foodReceivedAt)
  const canAccept = Boolean(activeObservation && !activeObservation.orderAcceptedAt && !activeObservation.foodReceivedAt)
  const canReceive = Boolean(activeObservation && activeObservation.orderAcceptedAt && !activeObservation.foodReceivedAt)

  const recordJoined = async () => {
    const result = await run('observation', startObservation)
    if (result) {
      setActiveObservation(result)
      setNotice('Joined queue recorded by the server.')
    }
  }

  const recordAccepted = async () => {
    if (!activeObservation) return
    const result = await run('observation', () => markOrderAccepted(activeObservation.id))
    if (result) {
      setActiveObservation(result)
      setNotice('Order accepted recorded by the server.')
    }
  }

  const recordReceived = async () => {
    if (!activeObservation) return
    const result = await run('observation', () => markFoodReceived(activeObservation.id))
    if (result) {
      setActiveObservation(result)
      setCompletedCount((count) => count + 1)
      setNotice('Food received recorded. This observation is complete.')
    }
  }

  // ── Menu draft ─────────────────────────────────────────────────────
  const copyPrevious = async () => {
    const result = await run('copy', copyYesterdayMenu)
    if (result) {
      setDraft(result)
      setNotice(`Copied ${result.items.length} item${result.items.length === 1 ? '' : 's'} from yesterday. Set availability before publishing.`)
    }
  }

  const saveDraftItem = async (itemId, changes) => {
    const result = await run(`item-${itemId}`, () => updateDraftItem(itemId, changes))
    if (result) {
      setDraft((prev) => ({
        ...prev,
        items: prev.items.map((item) => (item.id === itemId ? result : item)),
      }))
      setNotice(`Saved ${result.status === 'Not yet confirmed' ? result.name : `${result.name} (${result.status})`}.`)
    }
  }

  const removeDraftItem = async (itemId, name) => {
    if (!window.confirm(`Remove ${name} from today's draft?`)) return
    const result = await run(`delete-${itemId}`, () => deleteDraftItem(itemId))
    if (result) {
      setDraft((prev) => ({ ...prev, items: prev.items.filter((item) => item.id !== itemId) }))
      setNotice(`Removed ${name} from today's draft.`)
    }
  }

  const addItem = async (event) => {
    event.preventDefault()
    const name = newItemName.trim()
    if (!name) {
      setActionError('Enter an item name.')
      return
    }
    const result = await run('add', () => addDraftItem(name, newItemStatus))
    if (result) {
      setDraft((prev) => ({ ...prev, items: [...(prev?.items || []), result] }))
      setNewItemName('')
      setNewItemStatus('Not yet confirmed')
      setNotice(`Added ${result.name} to today's draft.`)
    }
  }

  const publishDraft = async () => {
    if (!draft?.items?.length) {
      setActionError('Add at least one item before publishing.')
      return
    }
    if (draft.items.some((item) => item.status === 'Not yet confirmed')) {
      setActionError('Set availability for every item before publishing.')
      return
    }
    const result = await run('publish', publishMenu)
    if (result) {
      setNotice(`Menu published at ${time(result.publishedAt)}. Students see it on their next refresh.`)
      const freshDraft = await getDraftMenu().catch(() => null)
      if (freshDraft) setDraft(freshDraft)
      await refreshStatus(true)
    }
  }

  if (loading) {
    return <div className="status-loading">Loading staff dashboard…</div>
  }

  if (loadError || !status || !draft) {
    return (
      <div className="staff-page">
        <div className="status-error" role="alert">
          {loadError || 'Could not load the staff dashboard.'}
          <button onClick={loadAll}>Try again</button>
        </div>
      </div>
    )
  }

  const anyPending = pending !== null
  const draftItems = draft.items || []
  const hasUnconfirmed = draftItems.some((item) => item.status === 'Not yet confirmed')
  const latestConfirmed = draftItems.reduce((latest, item) => {
    if (!item.confirmedAt) return latest
    return !latest || new Date(item.confirmedAt) > new Date(latest) ? item.confirmedAt : latest
  }, null)

  return (
    <div className="staff-page">
      <div className="staff-heading">
        <div>
          <span className="eyebrow eyebrow--dark">CAFETERIA STAFF</span>
          <h1>Staff dashboard</h1>
          <p>Changes are saved only after the server confirms them.</p>
        </div>
        <button type="button" className="secondary-button" onClick={() => refreshStatus(true)} disabled={anyPending}>
          ↻ Refresh status
        </button>
      </div>

      {actionError && <div className="form-error" role="alert">{actionError}</div>}
      {notice && <div className="form-success" role="status">{notice}</div>}
      {syncError && <div className="form-error" role="alert">{syncError}</div>}

      <div className="staff-grid">
        {/* Seating */}
        <section className="staff-panel" aria-labelledby="seating-heading">
          <h2 id="seating-heading">Seating</h2>
          <p className="staff-panel__current">
            Current: <strong>{status.seating.message}</strong>
            {status.seating.state === 'current' && status.seating.updatedAt && (
              <span> · {time(status.seating.updatedAt)}</span>
            )}
          </p>
          <p className="staff-panel__hint">Check the dining area, then report Busy or Not busy.</p>
          <div className="button-row">
            <button
              type="button"
              className="primary-button"
              onClick={() => saveSeating(true)}
              disabled={anyPending}
            >
              Mark busy
            </button>
            <button
              type="button"
              className="secondary-button"
              onClick={() => saveSeating(false)}
              disabled={anyPending}
            >
              Mark not busy
            </button>
          </div>
        </section>

        {/* Closure */}
        <section className="staff-panel" aria-labelledby="closure-heading">
          <h2 id="closure-heading">Counter closure</h2>
          <p className="staff-panel__current">
            Current: <strong>{status.closed ? 'Closed' : 'Open'}</strong>
            {status.closedReason === 'schedule' && <span> · outside service hours</span>}
          </p>
          <p className="staff-panel__hint">
            A manual closure hides wait estimates at once. Outside service hours the counter stays closed.
          </p>
          <div className="button-row">
            <button
              type="button"
              className="primary-button primary-button--danger"
              onClick={() => saveClosure(true)}
              disabled={anyPending}
            >
              Close counter
            </button>
            <button
              type="button"
              className="secondary-button"
              onClick={() => saveClosure(false)}
              disabled={anyPending}
            >
              Reopen counter
            </button>
          </div>
        </section>

        {/* Timing observation */}
        <section className="staff-panel staff-panel--wide" aria-labelledby="observation-heading">
          <h2 id="observation-heading">Timing observation</h2>
          <p className="staff-panel__hint">
            Tap the three buttons as the order moves through the counter. The server records each time. Do not type times.
          </p>
          <div className="observation-buttons">
            <button
              type="button"
              className="observation-button"
              onClick={recordJoined}
              disabled={anyPending || !canJoin}
            >
              <span className="observation-button__step">1</span>
              Joined Queue
            </button>
            <button
              type="button"
              className="observation-button"
              onClick={recordAccepted}
              disabled={anyPending || !canAccept}
            >
              <span className="observation-button__step">2</span>
              Order Accepted
            </button>
            <button
              type="button"
              className="observation-button"
              onClick={recordReceived}
              disabled={anyPending || !canReceive}
            >
              <span className="observation-button__step">3</span>
              Food Received
            </button>
          </div>
          <div className="observation-status">
            {!activeObservation && <p>No observation in progress. Tap Joined Queue to start one.</p>}
            {activeObservation && (
              <ul>
                <li>Joined queue: {time(activeObservation.joinedQueueAt) || '—'}</li>
                <li>Order accepted: {activeObservation.orderAcceptedAt ? time(activeObservation.orderAcceptedAt) : 'Not recorded'}</li>
                <li>Food received: {activeObservation.foodReceivedAt ? time(activeObservation.foodReceivedAt) : 'Not recorded'}</li>
              </ul>
            )}
            <p className="observation-count">Completed this session: {completedCount}</p>
          </div>
        </section>

        {/* Menu draft */}
        <section className="staff-panel staff-panel--wide" aria-labelledby="menu-heading">
          <div className="panel-heading">
            <div>
              <h2 id="menu-heading">Today's menu draft</h2>
              <p className="staff-panel__hint">
                Service date {draft.serviceDate}. Draft changes stay hidden from students until you publish.
              </p>
            </div>
            {draftItems.length > 0 && (
              <span className="draft-badge">
                {hasUnconfirmed ? 'Needs availability' : 'Ready to publish'}
              </span>
            )}
          </div>

          {draftItems.length === 0 ? (
            <div className="menu-empty-state">
              <p>Today's draft is empty.</p>
              <button type="button" className="secondary-button" onClick={copyPrevious} disabled={anyPending}>
                Copy yesterday's menu
              </button>
            </div>
          ) : (
            <>
              <ul className="draft-list">
                {draftItems.map((item) => (
                  <DraftRow
                    key={item.id}
                    item={item}
                    disabled={anyPending}
                    onSave={saveDraftItem}
                    onDelete={removeDraftItem}
                  />
                ))}
              </ul>
              <p className="draft-meta">
                {latestConfirmed ? `Latest item confirmation: ${time(latestConfirmed)}` : 'No item availability confirmed yet.'}
                {' · '}Each item stays current for 30 minutes after confirmation.
              </p>
            </>
          )}

          <form className="add-item-form" onSubmit={addItem}>
            <div className="add-item-form__fields">
              <label htmlFor="new-item-name">Add menu item</label>
              <input
                id="new-item-name"
                type="text"
                placeholder="Item name"
                maxLength={200}
                value={newItemName}
                onChange={(e) => setNewItemName(e.target.value)}
                disabled={anyPending}
              />
              <select
                aria-label="Availability for the new item"
                value={newItemStatus}
                onChange={(e) => setNewItemStatus(e.target.value)}
                disabled={anyPending}
              >
                {DRAFT_STATUSES.map((option) => (
                  <option key={option} value={option}>{option}</option>
                ))}
              </select>
            </div>
            <button type="submit" className="secondary-button" disabled={anyPending || !newItemName.trim()}>
              Add item
            </button>
          </form>

          <div className="publish-row">
            <button
              type="button"
              className="primary-button"
              onClick={publishDraft}
              disabled={anyPending || draftItems.length === 0 || hasUnconfirmed}
            >
              {pending === 'publish' ? 'Publishing…' : 'Publish menu'}
            </button>
            {hasUnconfirmed && draftItems.length > 0 && (
              <span className="publish-hint">Set availability for every item to publish.</span>
            )}
          </div>
        </section>
      </div>
    </div>
  )
}
