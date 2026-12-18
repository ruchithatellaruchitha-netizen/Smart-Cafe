import React from 'react'
import { StatusPage } from './pages/StatusPage'

export default function App() {
  return <div className="app">
    <header className="navbar"><div className="navbar__inner">
      <a className="brand" href="/" aria-label="Smart Campus Cafeteria home"><span className="brand__mark">C</span><span>campus<span className="brand__light">cafe</span></span></a>
      <span className="navbar__badge">Campus dining</span>
    </div></header>
    <main><StatusPage /></main>
    <footer className="footer">Smart Campus Cafeteria · Live status for the pilot counter</footer>
  </div>
}
