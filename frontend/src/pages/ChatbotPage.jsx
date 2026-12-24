import React, { useCallback, useEffect, useState } from 'react'
import { getChatbotStatus, sendChatbotMessage } from '../api'

const time = (value) =>
  value ? new Date(value).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : null

const SUGGESTIONS = ['What is available today?', 'Can I get that without onions?']

export const ChatbotPage = () => {
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState(null)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [sendError, setSendError] = useState(null)
  const [failedText, setFailedText] = useState(null)

  const loadStatus = useCallback(async () => {
    setLoading(true)
    try {
      const data = await getChatbotStatus()
      setStatus(data)
      setLoadError(null)
    } catch (e) {
      setStatus(null)
      setLoadError(e.message || 'Could not load the chatbot menu.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadStatus()
  }, [loadStatus])

  const send = useCallback(
    async (text) => {
      const trimmed = text.trim()
      if (!trimmed || sending) return
      setInput('')
      setSendError(null)
      setFailedText(null)
      setSending(true)
      setMessages((prev) => [...prev, { role: 'user', text: trimmed }])
      try {
        const data = await sendChatbotMessage(trimmed)
        setMessages((prev) => [...prev, { role: 'assistant', text: data.reply }])
        if (data.menu) {
          setStatus({
            serviceDate: data.serviceDate,
            asOf: data.asOf,
            state: data.menu.state,
            items: data.menu.items,
          })
        }
      } catch (e) {
        setSendError(e.message || 'Chatbot service is unavailable. Try again.')
        setFailedText(trimmed)
      } finally {
        setSending(false)
      }
    },
    [sending]
  )

  const items = status?.items || []
  const hasMenu = items.length > 0

  return (
    <div className="chatbot-page">
      <div className="board-heading">
        <div>
          <span className="eyebrow eyebrow--dark">STUDENT CHATBOT</span>
          <h1 className="chatbot-title">Ask about today's menu</h1>
        </div>
        <span className="as-of">{status?.asOf ? `Checked ${time(status.asOf)}` : 'Checking now'}</span>
      </div>

      {loadError && (
        <div className="status-error" role="alert">
          Could not load the chatbot menu. {loadError}
          <button type="button" onClick={loadStatus}>
            Try again
          </button>
        </div>
      )}
      {loading && <div className="status-loading">Loading today's published menu…</div>}

      {!loading && !loadError && (
        <div className="chatbot-grid">
          <section className="chatbot-panel" aria-label="Today's published menu">
            <h2>Today's published menu</h2>
            {status?.serviceDate && <p className="chatbot-menu-date">Service date: {status.serviceDate}</p>}
            {hasMenu ? (
              <ul className="menu-list">
                {items.map((item) => (
                  <li key={item.id}>
                    <span>
                      {item.name}
                      <small>
                        {item.state === 'current' && item.confirmedAt
                          ? `Confirmed ${time(item.confirmedAt)}`
                          : 'Not recently confirmed'}
                      </small>
                    </span>
                    <strong className={item.state === 'current' ? '' : 'menu-status--expired'}>{item.status}</strong>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="menu-empty">
                Staff have not published today's menu yet. The chatbot cannot list items or confirm customization
                options until they publish the menu.
              </div>
            )}
            <p className="chatbot-note">
              This chatbot is read-only. It cannot place orders or confirm ingredients, prices, or stock that staff
              have not confirmed.
            </p>
          </section>

          <section className="chatbot-panel" aria-label="Chat with the cafeteria chatbot">
            <div className="chatbot-thread" aria-live="polite">
              {messages.length === 0 && (
                <div className="chatbot-empty">
                  <p>Ask about today's menu or ask to change an item on it.</p>
                  <div className="button-row">
                    {SUGGESTIONS.map((text) => (
                      <button
                        key={text}
                        type="button"
                        className="small-button"
                        onClick={() => send(text)}
                        disabled={sending || !hasMenu}
                      >
                        {text}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              {messages.map((message, index) => (
                <div key={index} className={`chatbot-message chatbot-message--${message.role}`}>
                  <span className="chatbot-message__who">{message.role === 'user' ? 'You' : 'Chatbot'}</span>
                  <p>{message.text}</p>
                </div>
              ))}
              {sending && (
                <div className="chatbot-message chatbot-message--assistant">
                  <span className="chatbot-message__who">Chatbot</span>
                  <p>Thinking…</p>
                </div>
              )}
            </div>

            {sendError && (
              <div className="status-error" role="alert">
                Chatbot service is unavailable. {sendError}
                {failedText && (
                  <button type="button" onClick={() => send(failedText)}>
                    Try again
                  </button>
                )}
              </div>
            )}

            <form
              className="chatbot-form"
              onSubmit={(event) => {
                event.preventDefault()
                send(input)
              }}
            >
              <input
                type="text"
                value={input}
                onChange={(event) => setInput(event.target.value)}
                placeholder="Ask about today's menu…"
                aria-label="Chat message"
                maxLength={500}
                disabled={sending}
              />
              <button type="submit" className="primary-button" disabled={sending || !input.trim()}>
                {sending ? 'Sending…' : 'Send'}
              </button>
            </form>
          </section>
        </div>
      )}
    </div>
  )
}
