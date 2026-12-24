import React, { useCallback, useEffect, useState } from 'react'
import { getSession, login, logout } from './api'
import { LoginPage } from './pages/LoginPage'
import { StaffPage } from './pages/StaffPage'
import { StatusPage } from './pages/StatusPage'
import { ChatbotPage } from './pages/ChatbotPage'

const HOME_FOR_ROLE = { staff: '/staff', student: '/status' }

export default function App() {
  const [path, setPath] = useState(window.location.pathname)
  const [session, setSession] = useState(null)
  const [checkingSession, setCheckingSession] = useState(true)
  const [sessionError, setSessionError] = useState(null)

  const navigate = useCallback((nextPath, replace = false) => {
    if (replace) window.history.replaceState({}, '', nextPath)
    else window.history.pushState({}, '', nextPath)
    setPath(nextPath)
  }, [])

  useEffect(() => {
    const onPop = () => setPath(window.location.pathname)
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [])

  useEffect(() => {
    let cancelled = false
    getSession()
      .then((data) => {
        if (!cancelled) setSession(data)
      })
      .catch((error) => {
        if (!cancelled) setSessionError(error.message || 'Could not check your session.')
      })
      .finally(() => {
        if (!cancelled) setCheckingSession(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  // Students never stay on a staff route.
  useEffect(() => {
    if (session?.user?.role === 'student' && path === '/staff') navigate('/status', true)
  }, [session, path, navigate])

  const handleLogin = async (username, password) => {
    const data = await login(username, password)
    setSession(data)
    setSessionError(null)
    const user = data.user
    const requested = path === '/status' || path === '/staff' || path === '/chatbot' ? path : null
    let target = requested || HOME_FOR_ROLE[user.role] || '/status'
    if (user.role === 'student' && target === '/staff') target = '/status'
    navigate(target, true)
    return data
  }

  const handleLogout = async () => {
    try {
      await logout()
    } catch {
      // The session cookie is cleared by the server on success. Clear locally too.
    }
    setSession(null)
    navigate('/login', true)
  }

  const role = session?.user?.role
  const home = HOME_FOR_ROLE[role] || '/status'
  let content
  if (checkingSession) {
    content = <div className="status-loading">Checking sign-in…</div>
  } else if (!session) {
    content = (
      <LoginPage
        onLogin={handleLogin}
        notice={
          sessionError
            ? `Sign-in check failed: ${sessionError}`
            : path === '/staff'
              ? 'Staff sign-in is required for the dashboard.'
              : path === '/status'
                ? "Sign in to view today's cafeteria status."
                : path === '/chatbot'
                  ? 'Sign in to use the cafeteria chatbot.'
                  : null
        }
      />
    )
  } else if (role === 'staff' && path === '/status') {
    content = <StatusPage />
  } else if (role === 'staff') {
    content = <StaffPage />
  } else if (path === '/chatbot') {
    content = <ChatbotPage />
  } else {
    content = <StatusPage />
  }

  return (
    <div className="app">
      <header className="navbar">
        <div className="navbar__inner">
          <a
            className="brand"
            href={home}
            aria-label="Smart Campus Cafeteria home"
            onClick={(e) => {
              e.preventDefault()
              navigate(session ? home : '/login')
            }}
          >
            <span className="brand__mark">C</span>
            <span>campus<span className="brand__light">cafe</span></span>
          </a>
          {session ? (
            <nav className="navbar__nav" aria-label="Main navigation">
              {role === 'staff' && (
                <>
                  <a
                    href="/staff"
                    className={path === '/staff' ? 'nav-link nav-link--active' : 'nav-link'}
                    onClick={(e) => {
                      e.preventDefault()
                      navigate('/staff')
                    }}
                  >
                    Staff dashboard
                  </a>
                  <a
                    href="/status"
                    className={path === '/status' ? 'nav-link nav-link--active' : 'nav-link'}
                    onClick={(e) => {
                      e.preventDefault()
                      navigate('/status')
                    }}
                  >
                    Student view
                  </a>
                </>
              )}
              {role === 'student' && (
                <>
                  <a
                    href="/status"
                    className={path === '/status' ? 'nav-link nav-link--active' : 'nav-link'}
                    onClick={(e) => {
                      e.preventDefault()
                      navigate('/status')
                    }}
                  >
                    Status
                  </a>
                  <a
                    href="/chatbot"
                    className={path === '/chatbot' ? 'nav-link nav-link--active' : 'nav-link'}
                    onClick={(e) => {
                      e.preventDefault()
                      navigate('/chatbot')
                    }}
                  >
                    Chatbot
                  </a>
                  <span className="navbar__badge">Student · view only</span>
                </>
              )}
              <span className="navbar__user">{session.user.displayName}</span>
              <button type="button" className="nav-logout" onClick={handleLogout}>Sign out</button>
            </nav>
          ) : (
            <span className="navbar__badge">Campus dining</span>
          )}
        </div>
      </header>
      <main>{content}</main>
      <footer className="footer">Smart Campus Cafeteria · Live status for the pilot counter</footer>
    </div>
  )
}
