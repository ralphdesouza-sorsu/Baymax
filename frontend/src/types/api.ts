export interface ApiError {
  code: string
  message: string
}

export interface HealthResponse {
  status: 'ok'
  service: string
  firestore: 'connected'
  llm_provider: 'ollama' | 'openai_compatible' | 'gemini'
}

export interface Account {
  id: string
  email: string
  display_name: string
}

export interface MemoryInput {
  title: string
  text: string
  category: string
  event_date: string | null
}

export interface Memory {
  id: string
  title: string
  text: string
  category: string
  event_date: string | null
  created_at: string
  updated_at: string
}

export interface Conversation {
  id: string
  title: string
  updated_at: string
}

export interface Citation {
  id: string
  title: string
  snippet: string
}

export interface Message {
  id: string
  role: 'user' | 'model'
  content: string
  created_at: string
  sources: Citation[]
}

export interface ConversationDetail extends Conversation {
  messages: Message[]
}

export interface ChatReply {
  user_message: Message
  reply: Message
}
