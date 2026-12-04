import { useState } from 'react'
import type { FormEvent } from 'react'
import { Heart, LockKeyhole } from 'lucide-react'
import { signIn, signInWithGoogle, signUp } from '../services/auth'
import { firebaseConfigurationError, firebaseConfigured } from '../services/firebase'

export function AuthPage() {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (isSubmitting) return
    setError('')
    setIsSubmitting(true)
    try {
      if (mode === 'register') await signUp(email, password, displayName.trim())
      else await signIn(email, password)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'BayMax could not sign you in. Please try again.')
    } finally {
      setIsSubmitting(false)
    }
  }

  const continueWithGoogle = async () => {
    if (isSubmitting) return
    setError('')
    setIsSubmitting(true)
    try {
      await signInWithGoogle()
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'BayMax could not sign you in. Please try again.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return <main className="auth-page">
    <section className="auth-card content-panel">
      <div className="auth-brand"><span className="brand-mark"><Heart size={17} fill="currentColor"/></span><span>baymax<span className="brand-dot">.</span></span></div>
      <p className="eyebrow">YOUR COMPANION SPACE</p>
      <h1>{mode === 'register' ? 'Make a little space for your story.' : 'Welcome back.'}</h1>
      <p className="auth-intro">Sign in to keep your memories and conversations in your own account.</p>
      <form onSubmit={(event) => void submit(event)} className="auth-form">
        {mode === 'register' && <label>What should BayMax call you?<input autoComplete="name" value={displayName} onChange={(event) => setDisplayName(event.target.value)} required maxLength={120}/></label>}
        <label>Email address<input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required maxLength={320}/></label>
        <label>Password<input type="password" autoComplete={mode === 'register' ? 'new-password' : 'current-password'} value={password} onChange={(event) => setPassword(event.target.value)} required minLength={mode === 'register' ? 12 : 1} maxLength={128}/></label>
        {mode === 'register' && <small className="auth-helper">Use at least 12 characters. Firebase Authentication securely manages your password.</small>}
        {error && <p className="auth-error" role="alert">{error}</p>}
        {!firebaseConfigured && <p className="auth-error" role="alert">{firebaseConfigurationError}</p>}
        <button className="button-primary auth-submit" type="submit" disabled={isSubmitting || !firebaseConfigured}>{isSubmitting ? 'One moment…' : mode === 'register' ? 'Create account' : 'Sign in'}</button>
      </form>
      <button className="auth-google" onClick={() => void continueWithGoogle()} disabled={isSubmitting || !firebaseConfigured}>
        Continue with Google
      </button>
      <button className="auth-toggle" disabled={!firebaseConfigured} onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError('') }}>
        {mode === 'login' ? 'New to BayMax? Create an account' : 'Already have an account? Sign in'}
      </button>
      <p className="auth-privacy"><LockKeyhole size={14}/> Memories are scoped to your account. Their processing depends on BayMax's configured chat provider.</p>
    </section>
  </main>
}
