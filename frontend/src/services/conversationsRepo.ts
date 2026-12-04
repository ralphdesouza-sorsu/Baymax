import {
  collection,
  doc,
  getDoc,
  getDocs,
  limit,
  orderBy,
  query,
  serverTimestamp,
  setDoc,
  Timestamp,
} from 'firebase/firestore'
import type {
  ChatReply,
  Conversation,
  ConversationDetail,
  Message,
} from '../types/api'
import { auth, requireFirestore } from './firebase'
import { sendMessage as sendMessageRequest } from './api'

function currentUid(): string {
  const uid = auth?.currentUser?.uid
  if (!uid) throw new Error('Please sign in to view your conversations.')
  return uid
}

function timestampToIso(value: unknown): string {
  if (value instanceof Timestamp) return value.toDate().toISOString()
  if (value instanceof Date) return value.toISOString()
  throw new Error('A saved conversation has an invalid timestamp.')
}

function mapConversation(id: string, data: Record<string, unknown>): Conversation {
  if (typeof data.title !== 'string') throw new Error('A saved conversation has an invalid title.')
  return { id, title: data.title, updated_at: timestampToIso(data.updatedAt) }
}

function mapMessage(id: string, data: Record<string, unknown>): Message {
  if (
    (data.role !== 'user' && data.role !== 'model')
    || typeof data.text !== 'string'
    || !Array.isArray(data.memorySources)
  ) {
    throw new Error('A saved conversation message has an invalid shape.')
  }
  const sources = data.memorySources.map((source) => {
    if (
      typeof source !== 'object'
      || source === null
      || !('id' in source && typeof source.id === 'string')
      || !('title' in source && typeof source.title === 'string')
      || !('snippet' in source && typeof source.snippet === 'string')
    ) {
      throw new Error('A saved memory citation has an invalid shape.')
    }
    return { id: source.id, title: source.title, snippet: source.snippet }
  })
  return {
    id,
    role: data.role,
    content: data.text,
    created_at: timestampToIso(data.createdAt),
    sources,
  }
}

export const conversationsRepo = {
  async list(): Promise<Conversation[]> {
    try {
      const conversations = collection(requireFirestore(), 'users', currentUid(), 'conversations')
      const snapshots = await getDocs(query(conversations, orderBy('updatedAt', 'desc'), limit(100)))
      return snapshots.docs.map((snapshot) => mapConversation(snapshot.id, snapshot.data()))
    } catch (error) {
      if (error instanceof Error && error.message.startsWith('A saved')) throw error
      throw new Error('Your conversations could not be loaded. Please try again.', { cause: error })
    }
  },

  async create(): Promise<Conversation> {
    try {
      const db = requireFirestore()
      const reference = doc(collection(db, 'users', currentUid(), 'conversations'))
      const now = new Date().toISOString()
      await setDoc(reference, {
        title: 'A conversation',
        createdAt: serverTimestamp(),
        updatedAt: serverTimestamp(),
      })
      return { id: reference.id, title: 'A conversation', updated_at: now }
    } catch (error) {
      if (import.meta.env.DEV && error instanceof Error) {
        const code = 'code' in error && typeof error.code === 'string' ? error.code : undefined
        console.error({ code, message: error.message })
      }
      throw new Error('A new conversation could not be started. Please try again.', { cause: error })
    }
  },

  async get(id: string): Promise<ConversationDetail> {
    try {
      const db = requireFirestore()
      const reference = doc(db, 'users', currentUid(), 'conversations', id)
      const snapshot = await getDoc(reference)
      if (!snapshot.exists()) throw new Error('That conversation could not be found.')
      const conversation = mapConversation(snapshot.id, snapshot.data())
      const messageSnapshots = await getDocs(
        query(collection(reference, 'messages'), orderBy('createdAt', 'desc'), limit(200)),
      )
      const messages = messageSnapshots.docs
        .reverse()
        .map((message) => mapMessage(message.id, message.data()))
      return { ...conversation, messages }
    } catch (error) {
      if (error instanceof Error && error.message.startsWith('A saved')) throw error
      if (error instanceof Error && error.message === 'That conversation could not be found.') throw error
      throw new Error('Your conversation could not be loaded. Please try again.', { cause: error })
    }
  },

  sendMessage(conversationId: string, content: string): Promise<ChatReply> {
    return sendMessageRequest(conversationId, content)
  },
}
