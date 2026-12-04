import { collection, getDocs, orderBy, query, Timestamp } from 'firebase/firestore'
import type { Memory, MemoryInput } from '../types/api'
import { auth, requireFirestore } from './firebase'
import { createMemory, deleteMemory, updateMemory } from './api'

function currentUid(): string {
  const uid = auth?.currentUser?.uid
  if (!uid) throw new Error('Please sign in to view your memories.')
  return uid
}

function timestampToIso(value: unknown): string {
  if (value instanceof Timestamp) return value.toDate().toISOString()
  if (value instanceof Date) return value.toISOString()
  throw new Error('A saved memory has an invalid timestamp.')
}

function mapMemory(id: string, data: Record<string, unknown>): Memory {
  if (
    typeof data.title !== 'string'
    || typeof data.text !== 'string'
    || typeof data.category !== 'string'
    || (data.date !== null && typeof data.date !== 'string')
  ) {
    throw new Error('A saved memory has an invalid shape.')
  }
  return {
    id,
    title: data.title,
    text: data.text,
    category: data.category,
    event_date: data.date,
    created_at: timestampToIso(data.createdAt),
    updated_at: timestampToIso(data.updatedAt),
  }
}

export const memoriesRepo = {
  async list(): Promise<Memory[]> {
    try {
      const memories = collection(requireFirestore(), 'users', currentUid(), 'memories')
      const snapshots = await getDocs(query(memories, orderBy('createdAt', 'desc')))
      return snapshots.docs.map((snapshot) => mapMemory(snapshot.id, snapshot.data()))
    } catch (error) {
      if (error instanceof Error && error.message.startsWith('A saved memory')) throw error
      throw new Error('Your memories could not be loaded. Please try again.', { cause: error })
    }
  },

  create(memory: MemoryInput): Promise<Memory> {
    return createMemory(memory)
  },

  update(id: string, memory: MemoryInput): Promise<Memory> {
    return updateMemory(id, memory)
  },

  remove(id: string): Promise<void> {
    return deleteMemory(id)
  },
}
