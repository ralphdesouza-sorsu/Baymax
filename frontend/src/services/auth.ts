import {
  browserSessionPersistence,
  createUserWithEmailAndPassword,
  GoogleAuthProvider,
  setPersistence,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut as firebaseSignOut,
  updateProfile,
} from 'firebase/auth'
import { auth, firebaseConfigurationError } from './firebase'

function requireAuth() {
  if (!auth) throw new Error(firebaseConfigurationError)
  return auth
}

function friendlyAuthError(error: unknown): Error {
  const code = error && typeof error === 'object' && 'code' in error ? error.code : null
  if (code === 'auth/email-already-in-use') return new Error('An account already uses that email. Try signing in instead.')
  if (code === 'auth/invalid-email') return new Error('Enter a valid email address.')
  if (code === 'auth/invalid-credential' || code === 'auth/user-not-found' || code === 'auth/wrong-password') {
    return new Error('That email and password combination was not recognized.')
  }
  if (code === 'auth/weak-password') return new Error('Use a stronger password with at least 12 characters.')
  if (code === 'auth/popup-closed-by-user') return new Error('Google sign-in was closed before it finished.')
  return new Error('BayMax could not complete sign-in. Please check your connection and try again.')
}

export async function signIn(email: string, password: string): Promise<void> {
  try {
    const firebaseAuth = requireAuth()
    await setPersistence(firebaseAuth, browserSessionPersistence)
    await signInWithEmailAndPassword(firebaseAuth, email.trim(), password)
  } catch (error) {
    if (error instanceof Error && error.message === firebaseConfigurationError) throw error
    throw friendlyAuthError(error)
  }
}

export async function signUp(email: string, password: string, displayName: string): Promise<void> {
  try {
    const firebaseAuth = requireAuth()
    await setPersistence(firebaseAuth, browserSessionPersistence)
    const result = await createUserWithEmailAndPassword(firebaseAuth, email.trim(), password)
    await updateProfile(result.user, { displayName: displayName.trim() })
  } catch (error) {
    if (error instanceof Error && error.message === firebaseConfigurationError) throw error
    throw friendlyAuthError(error)
  }
}

export async function signInWithGoogle(): Promise<void> {
  try {
    const firebaseAuth = requireAuth()
    await setPersistence(firebaseAuth, browserSessionPersistence)
    await signInWithPopup(firebaseAuth, new GoogleAuthProvider())
  } catch (error) {
    if (error instanceof Error && error.message === firebaseConfigurationError) throw error
    throw friendlyAuthError(error)
  }
}

export async function signOut(): Promise<void> {
  await firebaseSignOut(requireAuth())
}
