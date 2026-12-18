import React, { useEffect, useState } from 'react'
import { StatusPage } from './pages/StatusPage'
import { StaffPage } from './pages/StaffPage'
import { ObserverPage } from './pages/ObserverPage'
import { useAuth } from './hooks/useAuth'

export default function App() {
  const { role, isSignedIn } = useAuth()
  const [page, setPage] = useState<'student' | 'staff' | 'observer'>('student')

  // Determine initial page based on role
  useEffect(() => {
    if (role === 'staff') {
      setPage('staff')
    } else if (role === 'observer') {
      setPage('observer')
    } else {
      setPage('student')
    }
  }, [role])

  return (
    <div className="app">
      <nav className="navbar">
        <span className="navbar-title">Smart Campus Cafeteria</span>
        {isSignedIn && (
          <div className="navbar-user">
            {role}: {/* staff / observer */}
          </div>
        )}
        {!isSignedIn && (
          <a href="/api/status" className="navbar-link">View Status</a>
        )}
      </nav>

      <main className="content">
        {page === 'student' && <StatusPage />}
        {page === 'staff' && <StaffPage />}
        {page === 'observer' && <ObserverPage />}
      </main>
    </div>
  )
}