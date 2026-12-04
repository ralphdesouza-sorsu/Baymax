import { useEffect, useState } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { onAuthStateChanged, type User } from 'firebase/auth'
import { AppLayout } from './layouts/AppLayout'
import { AuthPage } from './pages/AuthPage'
import { BayMaxPage } from './pages/BayMaxPage'
import { signOut } from './services/auth'
import { auth } from './services/firebase'
import type { Account } from './types/api'

function toAccount(user: User): Account {
  return {
    id: user.uid,
    email: user.email ?? '',
    display_name: user.displayName || user.email?.split('@')[0] || 'Friend',
  }
}

export function App() {
  const [account, setAccount] = useState<Account | null>(null)
  const [isCheckingSession, setIsCheckingSession] = useState(Boolean(auth))

  useEffect(() => {
    if (!auth) return
    return onAuthStateChanged(
      auth,
      (user) => {
        setAccount(user ? toAccount(user) : null)
        setIsCheckingSession(false)
      },
      () => {
        setAccount(null)
        setIsCheckingSession(false)
      },
    )
  }, [])

  const handleSignOut = () => {
    void signOut()
  }

  if (isCheckingSession) return <main className="auth-page"><p role="status">Opening your space…</p></main>
  if (!account) return <AuthPage/>

  return <Routes><Route element={<AppLayout account={account} onSignOut={handleSignOut} />}>
    <Route path="/" element={<BayMaxPage key="home" page="home" />} />
    <Route path="/conversations" element={<BayMaxPage key="conversations" page="conversations" />} />
    <Route path="/memories" element={<BayMaxPage key="memories" page="memories" />} />
    <Route path="/canvas" element={<BayMaxPage key="canvas" page="canvas" />} />
    <Route path="/review" element={<BayMaxPage key="review" page="review" />} />
    <Route path="/actions" element={<BayMaxPage key="actions" page="actions" />} />
    <Route path="/archive" element={<BayMaxPage key="archive" page="archive" />} />
    <Route path="/legacy" element={<BayMaxPage key="legacy" page="legacy" />} />
    <Route path="/settings" element={<BayMaxPage key="settings" page="settings" />} />
    <Route path="*" element={<Navigate to="/" replace />} />
  </Route></Routes>
}
