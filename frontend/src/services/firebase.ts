import { getApp, getApps, initializeApp } from 'firebase/app'
import { getAuth, type Auth } from 'firebase/auth'
import { getFirestore, type Firestore } from 'firebase/firestore'

const config = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
  appId: import.meta.env.VITE_FIREBASE_APP_ID,
}

export const firebaseConfigured = Object.values(config).every((value) => typeof value === 'string' && value.trim())
export const firebaseConfigurationError = 'Add the Firebase web app settings to the project root .env file, then restart Vite.'

const app = firebaseConfigured
  ? getApps().length ? getApp() : initializeApp(config)
  : null

export const auth: Auth | null = app ? getAuth(app) : null
export const firestoreDb: Firestore | null = app ? getFirestore(app) : null

export function requireFirestore(): Firestore {
  if (!firestoreDb) throw new Error(firebaseConfigurationError)
  return firestoreDb
}
