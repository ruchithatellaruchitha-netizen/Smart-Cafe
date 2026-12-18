/** API client for the Smart Campus Cafeteria backend. */

/** GET /api/status - Public status snapshot */
export async function getStatus() {
  const res = await fetch('/api/status', {
    method: 'GET',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    credentials: 'omit', // public read-only: no cookies
  })

  if (!res.ok) {
    const text = await res.text()
    throw new Error(`API error ${res.status}: ${text}`)
  }

  return res.json()
}

/** PUT /api/staff/seating - Staff seating update */
export async function staffSetSeating(busy) {
  const res = await fetch('/api/staff/seating', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ busy }),
    credentials: 'include', // staff: use cookies
  })

  if (!res.ok) {
    const text = await res.text()
    throw new Error(`Staff seating error ${res.status}: ${text}`)
  }

  return res.json()
}

/** PUT /api/staff/menu/{itemId} - Staff menu update */
export async function staffSetMenuItem(itemId, status) {
  const res = await fetch(`/api/staff/menu/${itemId}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ status }),
    credentials: 'include',
  })

  if (!res.ok) {
    const text = await res.text()
    throw new Error(`Staff menu error ${res.status}: ${text}`)
  }

  return res.json()
}

/** PUT /api/staff/closure - Staff closure update */
export async function staffSetClosure(closed) {
  const res = await fetch('/api/staff/closure', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ closed }),
    credentials: 'include',
  })

  if (!res.ok) {
    const text = await res.text()
    throw new Error(`Staff closure error ${res.status}: ${text}`)
  }

  return res.json()
}

/** POST /api/observer/observations - Observer record observation */
export async function observerRecordObservation(observation) {
  const res = await fetch('/api/observer/observations', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(observation),
    credentials: 'omit', // observer: anonymous, no cookies needed
  })

  if (!res.ok) {
    const text = await res.text()
    throw new Error(`Observer observation error ${res.status}: ${text}`)
  }

  return res.json()
}

/** PATCH /api/observer/observations/{id} - Observer complete timestamp */
export async function observerCompleteObservation(id, type, timestamp) {
  const res = await fetch(`/api/observer/observations/${id}`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ [type]: timestamp }),
    credentials: 'omit',
  })

  if (!res.ok) {
    const text = await res.text()
    throw new Error(`Observer complete error ${res.status}: ${text}`)
  }

  return res.json()
}