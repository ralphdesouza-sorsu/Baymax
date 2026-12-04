import { lazy, Suspense, useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { Archive, ArrowRight, AudioLines, BookHeart, Check, ChevronRight, Download, Heart, LockKeyhole, Mic, Moon, MoreHorizontal, Network, Pencil, Plus, Send, ShieldCheck, Sparkles, Sun, X } from 'lucide-react'
import { getHealth } from '../services/api'
import { conversationsRepo } from '../services/conversationsRepo'
import { memoriesRepo } from '../services/memoriesRepo'
import type { HealthResponse, Memory, MemoryInput, Message } from '../types/api'

type Page = 'home' | 'conversations' | 'memories' | 'canvas' | 'review' | 'actions' | 'archive' | 'legacy' | 'settings'
type LegacyMemory = { title: string; detail: string; date: string; category: string }
const MemoryCanvas = lazy(() => import('../features/canvas/MemoryCanvas').then((module) => ({ default: module.MemoryCanvas })))
const categories = [
  'People & relationships',
  'Places & events',
  'Food & nutrition',
  'Health & fitness',
  'Education & learning',
  'Work & productivity',
  'Recreation & hobbies',
  'Personal life',
]
const welcomeMessage: Message = {
  id: 'welcome',
  role: 'model',
  content: 'Hi, I’m glad you’re here. This is your space to talk, reflect, or save a moment. What’s on your mind?',
  created_at: new Date().toISOString(),
  sources: [],
}
function readLegacyMemories(): LegacyMemory[] {
  const stored = localStorage.getItem('baymax-memories')
  if (!stored) return []
  try {
    const parsed: unknown = JSON.parse(stored)
    if (!Array.isArray(parsed)) return []
    return parsed.filter((item): item is LegacyMemory =>
      typeof item === 'object'
      && item !== null
      && 'title' in item && typeof item.title === 'string'
      && 'detail' in item && typeof item.detail === 'string'
      && 'date' in item && typeof item.date === 'string'
      && 'category' in item && typeof item.category === 'string',
    )
  } catch {
    return []
  }
}
const titleByPage: Record<Page, { eyebrow: string; title: string; subtitle: string }> = {
  home: { eyebrow: 'YOUR COMPANION SPACE', title: 'I’m here to listen, talk, and keep your meaningful memories.', subtitle: 'A little space for the things you want to carry with you.' },
  conversations: { eyebrow: 'A MOMENT TOGETHER', title: 'Conversations', subtitle: 'A gentle place to put your thoughts into words.' },
  memories: { eyebrow: 'YOUR STORY, KEPT SAFE', title: 'My memories', subtitle: 'The moments, people, and little details that make your story yours.' },
  canvas: { eyebrow: 'SEE THE CONNECTIONS', title: 'Neural canvas', subtitle: 'A small preview of how your memories may connect over time.' },
  review: { eyebrow: 'YOU’RE IN CONTROL', title: 'Review together', subtitle: 'Nothing becomes a saved memory until you say so.' },
  actions: { eyebrow: 'ONLY WITH YOUR SAY-SO', title: 'Actions & plans', subtitle: 'Review suggested next steps. Nothing happens unless you confirm it.' },
  archive: { eyebrow: 'YOURS TO KEEP', title: 'Your archive', subtitle: 'Download a copy of the memories in your account.' },
  legacy: { eyebrow: 'YOUR WISHES, YOUR RULES', title: 'Legacy vault', subtitle: 'A calm place to explore future legacy preferences.' },
  settings: { eyebrow: 'MAKE THIS SPACE YOURS', title: 'Settings', subtitle: 'Shape how BayMax feels to use. Preferences stay on this device.' },
}

function displayMemoryDate(memory: Memory): string {
  const date = memory.event_date ? new Date(`${memory.event_date}T00:00:00`) : new Date(memory.created_at)
  return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
}

export function BayMaxPage({ page }: { page: Page }) {
  const navigate = useNavigate()
  const location = useLocation()
  const [memories, setMemories] = useState<Memory[]>([])
  const [loadedMemoryPage, setLoadedMemoryPage] = useState<Page | null>(null)
  const [memoryError, setMemoryError] = useState('')
  const [legacyMemories, setLegacyMemories] = useState<LegacyMemory[]>(readLegacyMemories)
  const [isImportingLegacy, setIsImportingLegacy] = useState(false)
  const [draftTitle, setDraftTitle] = useState('')
  const [draftText, setDraftText] = useState('')
  const [draftCategory, setDraftCategory] = useState(categories[0])
  const [draftDate, setDraftDate] = useState(new Date().toISOString().slice(0, 10))
  const [editingMemoryId, setEditingMemoryId] = useState<string | null>(null)
  const [isSavingMemory, setIsSavingMemory] = useState(false)
  const [conversationId, setConversationId] = useState<string | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [isSending, setIsSending] = useState(false)
  const [chatError, setChatError] = useState('')
  const [reviewed, setReviewed] = useState<string[]>([])
  const [confirmed, setConfirmed] = useState<string[]>([])
  const [notice, setNotice] = useState('')
  const [tone, setTone] = useState(localStorage.getItem('baymax-tone') ?? 'Warm and gentle')
  const [llmProvider, setLlmProvider] = useState<HealthResponse['llm_provider'] | null>(null)
  const [llmProviderUnavailable, setLlmProviderUnavailable] = useState(false)
  const heading = titleByPage[page]
  const memoryLoading = ['home', 'memories', 'archive'].includes(page) && loadedMemoryPage !== page
  const chatPrivacyNotice = llmProviderUnavailable
    ? 'The configured chat provider could not be verified. Check your connection before sharing sensitive details.'
    : llmProvider === 'ollama'
      ? 'Your memories and messages are processed by a local AI on this device and are not sent to external AI services.'
      : llmProvider === 'gemini'
        ? "Relevant saved memories and recent messages are sent to Google Gemini by the BayMax backend to answer. Avoid highly sensitive details and review Google's Gemini API data terms."
        : 'Your memories and recent messages are processed by BayMax’s configured chat provider when you chat.'
  const legacyChatNotice = llmProvider === 'ollama'
    ? 'Relevant details are processed by a local AI on this device.'
    : llmProvider === 'gemini'
      ? 'Relevant details may be sent to Google Gemini when you chat.'
      : 'Relevant details are processed by BayMax’s configured chat provider when you chat.'

  useEffect(() => {
    if (!['conversations', 'memories', 'settings'].includes(page)) return
    let active = true
    void getHealth()
      .then(({ llm_provider }) => {
        if (active) {
          setLlmProvider(llm_provider)
          setLlmProviderUnavailable(false)
        }
      })
      .catch(() => {
        if (active) {
          setLlmProvider(null)
          setLlmProviderUnavailable(true)
        }
      })
    return () => { active = false }
  }, [page])

  useEffect(() => {
    if (!['home', 'memories', 'archive'].includes(page)) return
    let active = true
    void memoriesRepo.list()
      .then((items) => {
        if (!active) return
        setMemories(items)
        setMemoryError('')
        setLoadedMemoryPage(page)
      })
      .catch((error: unknown) => {
        if (!active) return
        setMemoryError(error instanceof Error ? error.message : 'Your memories could not be loaded.')
        setLoadedMemoryPage(page)
      })
    return () => { active = false }
  }, [page])

  useEffect(() => {
    if (page !== 'memories' || memoryLoading || !location.hash) return
    const frame = window.requestAnimationFrame(() => {
      document.getElementById(location.hash.slice(1))?.scrollIntoView({ behavior: 'smooth' })
    })
    return () => window.cancelAnimationFrame(frame)
  }, [page, memoryLoading, location.hash])

  useEffect(() => {
    if (page !== 'conversations') return
    let active = true
    void conversationsRepo.list()
      .then(async (conversations) => {
        if (!active || conversations.length === 0) return
        const latest = await conversationsRepo.get(conversations[0].id)
        if (!active) return
        setConversationId(latest.id)
        setMessages(latest.messages.length ? latest.messages : [welcomeMessage])
      })
      .catch((error: unknown) => {
        if (active) setChatError(error instanceof Error ? error.message : 'Your conversation could not be loaded.')
      })
    return () => { active = false }
  }, [page])

  const clearMemoryDraft = () => {
    setDraftTitle('')
    setDraftText('')
    setDraftCategory(categories[0])
    setDraftDate(new Date().toISOString().slice(0, 10))
    setEditingMemoryId(null)
  }

  const saveMemory = async () => {
    const payload: MemoryInput = {
      title: draftTitle.trim(),
      text: draftText.trim(),
      category: draftCategory,
      event_date: draftDate || null,
    }
    if (!payload.title || !payload.text || isSavingMemory) return
    setIsSavingMemory(true)
    setMemoryError('')
    try {
      const saved = editingMemoryId
        ? await memoriesRepo.update(editingMemoryId, payload)
        : await memoriesRepo.create(payload)
      setMemories((current) => editingMemoryId
        ? current.map((memory) => memory.id === saved.id ? saved : memory)
        : [saved, ...current])
      setNotice(editingMemoryId ? 'Your memory was updated for future conversations.' : 'Your memory is saved in your account.')
      clearMemoryDraft()
    } catch (error) {
      setMemoryError(error instanceof Error ? error.message : 'Your memory could not be saved. Please try again.')
    } finally {
      setIsSavingMemory(false)
    }
  }

  const beginEditingMemory = (memory: Memory) => {
    setEditingMemoryId(memory.id)
    setDraftTitle(memory.title)
    setDraftText(memory.text)
    setDraftCategory(memory.category)
    setDraftDate(memory.event_date ?? '')
    setMemoryError('')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const removeMemory = async (memory: Memory) => {
    setMemoryError('')
    try {
      await memoriesRepo.remove(memory.id)
      setMemories((current) => current.filter((item) => item.id !== memory.id))
      setNotice('Memory removed from your account.')
    } catch (error) {
      setMemoryError(error instanceof Error ? error.message : 'That memory could not be removed.')
    }
  }

  const importLegacyMemories = async () => {
    if (isImportingLegacy) return
    setIsImportingLegacy(true)
    setMemoryError('')
    let remaining = [...legacyMemories]
    let imported: Memory[] = []
    try {
      while (remaining.length) {
        const [legacyMemory, ...unimported] = remaining
        const eventDate = /^\d{4}-\d{2}-\d{2}$/.test(legacyMemory.date) ? legacyMemory.date : null
        const saved = await memoriesRepo.create({
          title: legacyMemory.title,
          text: legacyMemory.detail,
          category: legacyMemory.category.slice(0, 80) || categories[categories.length - 1],
          event_date: eventDate,
        })
        imported = [saved, ...imported]
        remaining = unimported
        setMemories((current) => [saved, ...current])
        setLegacyMemories(remaining)
        if (remaining.length) localStorage.setItem('baymax-memories', JSON.stringify(remaining))
        else localStorage.removeItem('baymax-memories')
      }
      setNotice(`Imported ${imported.length} browser ${imported.length === 1 ? 'memory' : 'memories'} to your account and indexed them.`)
    } catch (error) {
      setMemoryError(
        `Imported ${imported.length} of ${legacyMemories.length}. The rest remain in this browser; ${error instanceof Error ? error.message : 'please try again.'}`,
      )
    } finally {
      setIsImportingLegacy(false)
    }
  }

  const startConversation = async () => {
    setChatError('')
    try {
      const conversation = await conversationsRepo.create()
      setConversationId(conversation.id)
      setMessages([])
      setNotice('A new conversation is ready.')
    } catch (error) {
      setChatError(error instanceof Error ? error.message : 'A new conversation could not be started.')
    }
  }

  const sendCurrentMessage = async () => {
    const value = input.trim()
    if (!value || isSending) return
    setInput('')
    setChatError('')
    setIsSending(true)
    const pending: Message = {
      id: `pending-${Date.now()}`,
      role: 'user',
      content: value,
      created_at: new Date().toISOString(),
      sources: [],
    }
    const previousMessages = messages.filter((message) => message.id !== 'welcome')
    setMessages([...previousMessages, pending])
    try {
      const activeConversation = conversationId ?? (await conversationsRepo.create()).id
      if (!conversationId) setConversationId(activeConversation)
      const response = await conversationsRepo.sendMessage(activeConversation, value)
      setMessages([...previousMessages, response.user_message, response.reply])
    } catch (error) {
      setChatError(error instanceof Error ? error.message : 'BayMax could not reply right now. Please try again.')
    } finally {
      setIsSending(false)
    }
  }

  const exportArchive = () => {
    const blob = new Blob([JSON.stringify({ exportedAt: new Date().toISOString(), memories }, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'baymax-memories.json'
    link.click()
    URL.revokeObjectURL(url)
    setNotice('Your memories were downloaded.')
  }

  return <div className="page-wrap">
    {page !== 'home' && <div className="page-heading"><div><p className="eyebrow">{heading.eyebrow}</p><h1>{heading.title}</h1><p className="subheading">{heading.subtitle}</p></div><span className="local-badge"><span className="demo-dot"/> Your account</span></div>}
    {notice && <div className="notice" role="status"><Check size={16}/>{notice}<button aria-label="Dismiss message" onClick={() => setNotice('')}><X size={15}/></button></div>}
    {page === 'home' && <>
      <section className="welcome-card">
        <div className="welcome-copy"><div className="hello-pill"><span className="hello-heart"><Heart size={14} fill="currentColor"/></span> A gentle place, just for you</div><h2>I’m here to listen,<br className="desktop-break"/> talk, and keep your<br className="desktop-break"/> meaningful memories.</h2><p>Share what’s on your mind, revisit special moments, or continue the story of your life — at your pace.</p><div className="welcome-buttons"><button className="button-primary" onClick={() => navigate('/conversations')}><Heart size={16} fill="currentColor"/> Start a conversation</button><button className="button-secondary" onClick={() => navigate('/memories')}><Plus size={17}/> Save a memory</button></div><div className="privacy-line"><LockKeyhole size={14}/> Your space is private. You choose what stays.</div></div>
        <div className="companion-art"><img src="/baymax-companion.png" alt="A peaceful illustration of a friendly white companion sitting by a sunny window"/><span className="art-caption"><span className="tiny-sparkle">✦</span> I’m right here.</span></div>
      </section>
      <div className="below-grid"><section className="continue-panel"><div className="section-title"><div><p className="eyebrow">PICK UP WHERE YOU LEFT OFF</p><h2>Continue your story</h2></div><button className="text-link" onClick={() => navigate('/memories')}>All memories <ArrowRight size={15}/></button></div><div className="memory-preview-list">{memoryLoading ? <p className="empty-note">Opening your memories…</p> : memories.slice(0, 2).map((item, i) => <article className="memory-preview" key={item.id}><span className={`memory-icon color-${i % 3}`}><BookHeart size={18}/></span><div className="memory-preview-copy"><strong>{item.title}</strong><p>{item.text}</p><small>{displayMemoryDate(item)}<span> · </span>{item.category}</small></div><ChevronRight className="muted-chevron" size={18}/></article>)}</div>{!memoryLoading && !memories.length && <p className="empty-note">Your story starts with a moment you choose to save.</p>}{memoryError && <p className="form-error" role="alert">{memoryError}</p>}</section><aside className="side-panel"><span className="side-icon"><Sparkles size={18}/></span><p className="eyebrow">A SMALL REMINDER</p><h3>You don’t have to do it all today.</h3><p>There’s no right way to begin. One thought, one memory, one moment at a time.</p><button className="text-link" onClick={() => navigate('/settings')}>Make this space yours <ArrowRight size={15}/></button></aside></div>
      <section className="quick-start"><p className="eyebrow">A FEW WAYS TO BEGIN</p><div className="quick-links"><button onClick={() => navigate('/conversations')}><span><Heart size={19}/></span><b>Talk it out</b><small>Share what’s on your mind</small><ArrowRight size={15}/></button><button onClick={() => navigate('/memories')}><span><BookHeart size={19}/></span><b>Save a moment</b><small>Keep something meaningful</small><ArrowRight size={15}/></button><button onClick={() => navigate('/canvas')}><span><Network size={19}/></span><b>See your story</b><small>Explore how things connect</small><ArrowRight size={15}/></button></div></section>
    </>}
    {page === 'conversations' && <section className="content-panel conversation-panel">
      <div className="conversation-top"><span className="online-mark"/><span>BayMax</span><small>{llmProvider === 'ollama' ? 'Local AI · ' : ''}your recent chat is saved to your account</small><button aria-label="Start a new conversation" onClick={() => void startConversation()} disabled={isSending}><MoreHorizontal size={19}/></button></div>
      <div className="message-list" aria-live="polite">
        {(messages.length ? messages : [welcomeMessage]).map((message) => <div key={message.id} className={`message-row ${message.role === 'user' ? 'you' : 'baymax'}`}><span className="message-avatar">{message.role === 'model' ? <Heart size={13} fill="currentColor"/> : 'Y'}</span><div className="message-bubble">{message.content}<small>{message.role === 'model' ? 'BayMax' : 'You'}</small>{message.role === 'model' && message.sources.length > 0 && <div className="memory-sources"><strong>From your memories</strong>{message.sources.map((source) => <a key={source.id} href={`/memories#memory-${source.id}`}><BookHeart size={13}/><span><b>{source.title}</b><small>{source.snippet}</small></span></a>)}</div>}</div></div>)}
        {isSending && <div className="message-row baymax" role="status"><span className="message-avatar"><Heart size={13} fill="currentColor"/></span><div className="message-bubble">I’m thinking…<small>BayMax</small></div></div>}
      </div>
      {chatError && <p className="centered-note form-error" role="alert">{chatError}</p>}
      <div className="composer"><button className="icon-button" aria-label="Voice input preview" onClick={() => setNotice('Voice capture and transcription will be added with the backend. No microphone was accessed.')}><Mic size={18}/></button><input aria-label="Your message" placeholder="Write what’s on your mind…" value={input} onChange={(event) => setInput(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter') void sendCurrentMessage() }} disabled={isSending}/><button className="send-button" aria-label="Send message" onClick={() => void sendCurrentMessage()} disabled={isSending || !input.trim()}><Send size={17}/></button></div>
      <p className="centered-note"><ShieldCheck size={14}/> {chatPrivacyNotice}</p>
    </section>}
    {page === 'memories' && <>
      {legacyMemories.length > 0 && <section className="legacy-import-card content-panel"><div><strong>{legacyMemories.length} older browser memor{legacyMemories.length === 1 ? 'y' : 'ies'} found</strong><p>These may include sample demo entries. Importing saves them to your account for future chats. {legacyChatNotice}</p></div><button className="button-secondary compact" onClick={() => void importLegacyMemories()} disabled={isImportingLegacy}>{isImportingLegacy ? 'Importing…' : 'Import browser memories'}</button></section>}
      <section className="memory-add content-panel">
        <label htmlFor="memory-title">Memory title</label><input id="memory-title" value={draftTitle} onChange={(event) => setDraftTitle(event.target.value)} maxLength={200} placeholder="Give this moment a name"/>
        <label htmlFor="memory-draft">A moment you want to keep</label><textarea id="memory-draft" value={draftText} onChange={(event) => setDraftText(event.target.value)} placeholder="A person, a place, a little thing you don’t want to forget…" rows={3} maxLength={16000}/>
        <div className="memory-fields"><label htmlFor="memory-category">Category<select id="memory-category" value={draftCategory} onChange={(event) => setDraftCategory(event.target.value)}>{categories.map((category) => <option key={category}>{category}</option>)}</select></label><label htmlFor="memory-date">Date<input id="memory-date" type="date" value={draftDate} onChange={(event) => setDraftDate(event.target.value)}/></label></div>
        {memoryError && <p className="form-error" role="alert">{memoryError}</p>}
        <div className="form-foot"><small>Saved to your account and available in future chats.</small><div className="memory-form-actions">{editingMemoryId && <button className="button-secondary compact" onClick={clearMemoryDraft}>Cancel</button>}<button className="button-primary compact" onClick={() => void saveMemory()} disabled={isSavingMemory || !draftTitle.trim() || !draftText.trim()}>{editingMemoryId ? <Check size={15}/> : <Plus size={15}/>} {isSavingMemory ? 'Saving…' : editingMemoryId ? 'Update memory' : 'Save this memory'}</button></div></div>
      </section>
      <div className="section-title list-header"><div><p className="eyebrow">YOUR PERSONAL COLLECTION</p><h2>{memories.length} moments kept</h2></div><button className="text-link" onClick={() => navigate('/review')}>Review suggestions <ArrowRight size={15}/></button></div>
      {memoryLoading && <p className="empty-note">Opening your memories…</p>}
      {memoryError && !memoryLoading && <p className="form-error" role="alert">{memoryError}</p>}
      <div className="memory-list">{memories.map((item, i) => <article className="memory-card" id={`memory-${item.id}`} key={item.id}><div className={`memory-icon color-${i % 3}`}><BookHeart size={19}/></div><div className="memory-card-copy"><div className="memory-card-meta"><span>{item.category}</span><small>{displayMemoryDate(item)}</small></div><h3>{item.title}</h3><p>{item.text}</p><small className="source-line">Added by you · Available to BayMax in future chats</small></div><button className="edit-memory" aria-label={`Edit ${item.title}`} onClick={() => beginEditingMemory(item)}><Pencil size={15}/></button><button className="delete-memory" aria-label={`Delete ${item.title}`} onClick={() => void removeMemory(item)}><X size={16}/></button></article>)}</div>
      {!memoryLoading && !memoryError && memories.length === 0 && <p className="empty-note">No memories yet. Save a moment above, and BayMax can find it when you chat.</p>}
    </>}
    {page === 'canvas' && <Suspense fallback={<div className="canvas-loading" role="status">Opening your sample memory map…</div>}><MemoryCanvas onOpenMemories={() => navigate('/memories')} /></Suspense>}
    {page === 'review' && <div className="stack-list">{[{title:'A meaningful Sunday with Mum', detail:'Suggested from a sample conversation · People & relationships'}, {title:'Your favorite quiet places', detail:'Suggested from a sample conversation · Places & events'}].map((item) => <article className="review-card content-panel" key={item.title}><div className="review-symbol"><Sparkles size={19}/></div><div className="review-copy"><small>MEMORY SUGGESTION · DEMO</small><h3>{item.title}</h3><p>{item.detail}</p><p className="provenance"><ShieldCheck size={14}/> Source preview: sample conversation · No real personal data used</p></div>{reviewed.includes(item.title) ? <span className="reviewed-label"><Check size={15}/> {reviewed.find((value) => value.startsWith(item.title))?.endsWith('approved') ? 'Approved locally' : 'Dismissed'}</span> : <div className="review-actions"><button className="button-secondary compact" onClick={() => { setReviewed([...reviewed, `${item.title} dismissed`]); setNotice('Suggestion dismissed in this session.') }}><X size={15}/> Dismiss</button><button className="button-primary compact" onClick={() => { setReviewed([...reviewed, `${item.title} approved`]); setNotice('This sample suggestion was approved locally; no memory was added.') }}><Check size={15}/> Approve</button></div>}</article>)}</div>}
    {page === 'actions' && <div className="stack-list">{[{title:'Set aside a little time to call Mum',detail:'A gentle reminder proposal · No reminder will be created in demo mode.'},{title:'Save the lemon cake recipe',detail:'Follow-up suggestion · Nothing will be sent or scheduled.'}].map((item) => <article className="action-card content-panel" key={item.title}><div className="action-icon"><AudioLines size={19}/></div><div className="action-copy"><small>PROPOSED ACTION · DEMO</small><h3>{item.title}</h3><p>{item.detail}</p><span className="approval-label"><LockKeyhole size={13}/> Requires your confirmation</span></div>{confirmed.includes(item.title) ? <span className="reviewed-label"><Check size={15}/> Confirmed in demo</span> : <div className="review-actions"><button className="button-secondary compact" onClick={() => { setConfirmed([...confirmed, item.title]); setNotice('Proposal dismissed. No action was taken.') }}>Not now</button><button className="button-primary compact" onClick={() => { setConfirmed([...confirmed, item.title]); setNotice('Demo confirmation recorded locally. No task was created or sent.') }}>Review & confirm <ArrowRight size={14}/></button></div>}</article>)}</div>}
    {page === 'archive' && <section className="content-panel archive-card"><div className="archive-icon"><Archive size={22}/></div><div><p className="eyebrow">A PORTABLE COPY</p><h2>Take your memories with you.</h2><p>Download the memories saved in your account as a JSON file.</p><div className="archive-stats"><span><BookHeart size={15}/> {memories.length} memories</span><span><LockKeyhole size={15}/> Account storage</span></div><button className="button-primary" onClick={exportArchive} disabled={memoryLoading}><Download size={16}/> Download memories</button>{memoryError && <p className="form-error" role="alert">{memoryError}</p>}</div></section>}
    {page === 'legacy' && <section className="legacy-card content-panel"><span className="legacy-icon"><Heart size={22}/></span><p className="eyebrow">A THOUGHTFUL FUTURE</p><h2>Your legacy should reflect your wishes.</h2><p>BayMax’s future Legacy Vault will let you define who may access selected materials, under what conditions, and how those decisions can be reviewed.</p><div className="legacy-boundary"><LockKeyhole size={17}/><div><strong>Not active yet</strong><span>No policies, permissions, or access rules are being enforced in this demo. The policy language and Prolog authorization proof-of-concept remain a separate implementation milestone.</span></div></div><button className="button-secondary" onClick={() => navigate('/settings')}>Explore your preferences <ArrowRight size={15}/></button></section>}
    {page === 'settings' && <div className="settings-stack"><section className="setting-card content-panel"><div className="setting-symbol"><Sun size={20}/></div><div className="setting-content"><h2>Appearance</h2><p>Choose the feeling of your space. Switch between themes whenever you like.</p><div className="settings-theme"><button onClick={() => { document.documentElement.dataset.theme='light'; localStorage.setItem('baymax-theme','light'); window.dispatchEvent(new CustomEvent('baymax-theme-change',{detail:'light'})) }}><Sun size={17}/> Light</button><button onClick={() => { document.documentElement.dataset.theme='dark'; localStorage.setItem('baymax-theme','dark'); window.dispatchEvent(new CustomEvent('baymax-theme-change',{detail:'dark'})) }}><Moon size={17}/> Dark</button></div><small>Theme choice is saved on this device.</small></div></section><section className="setting-card content-panel"><div className="setting-symbol"><Heart size={20}/></div><div className="setting-content"><h2>Companion style</h2><p>What kind of presence feels right to you?</p><label className="select-label" htmlFor="tone-select">Conversation tone</label><select id="tone-select" value={tone} onChange={(event) => { setTone(event.target.value); localStorage.setItem('baymax-tone', event.target.value); setNotice('Preference saved on this device.') }}><option>Warm and gentle</option><option>Clear and practical</option><option>Quiet and reflective</option></select><small>This preference is stored on this device.</small></div></section><section className="setting-card content-panel"><div className="setting-symbol"><ShieldCheck size={20}/></div><div className="setting-content"><h2>Your privacy</h2><p>Your memories and conversations are scoped to your account. {chatPrivacyNotice}</p><button className="text-link" onClick={() => { localStorage.removeItem('baymax-tone'); setTone('Warm and gentle'); setNotice('Local preference cleared. Your account memories and conversations were not changed.') }}>Clear local preference <ArrowRight size={14}/></button></div></section></div>}
  </div>
}
