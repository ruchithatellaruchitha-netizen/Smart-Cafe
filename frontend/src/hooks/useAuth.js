import { useState, useEffect } from 'react'

export const useAuth = () => {
  const [role, setRole] = useState(null)
  const [isSignedIn, setIsSignedIn] = useState(false)

  // Check auth status on mount
  useEffect(() => {
    // In a real deployment, this would check session/tokens
    // For now, check if we have staff/observer indicators
    const checkAuth = () => {
      // Try to determine role from session or cookies
      // This is a placeholder - real implementation would use OIDC or session cookies
      const potentialRole = localStorage.getItem('cafeteria_role')
      if (potentialRole) {
        setRole(potentialRole)
        setIsSignedIn(true)
      }
    }

    checkAuth()
  }, [])

  const signIn = (role) => {
    localStorage.setItem('cafeteria_role', role)
    setRole(role)
    setIsSignedIn(true)
  }

  const signOut = () => {
    localStorage.removeItem('cafeteria_role')
    setRole(null)
    setIsSignedIn(false)
  }

  return { role, isSignedIn, signIn, signOut }
}