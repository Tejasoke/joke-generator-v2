import { useState, useEffect, useCallback } from 'react'
import { AlertCircle, AlertTriangle, Clock, Trash2, Copy, Check } from 'lucide-react'
import Header         from './components/Header'
import TopicInput     from './components/TopicInput'
import StylePicker    from './components/StylePicker'
import StrictToggle   from './components/StrictToggle'
import GenerateButton from './components/GenerateButton'
import JokeResult     from './components/JokeResult'
import { getStyleMeta } from './constants/styles'
import { useJokeStream } from './hooks/useJokeStream'

function formatStreamError(error) {
  if (!error) return null
  if (error.includes('Inappropriate')) {
    return { type: 'error', message: 'Inappropriate topic detected. Please try another.' }
  }
  if (error.includes('Could not generate')) {
    return { type: 'warning', message: "Couldn't generate a suitable joke. Try a different topic or style." }
  }
  return { type: 'error', message: error }
}

export default function App() {
  const [isDark,       setIsDark]       = useState(false)
  const [topic,        setTopic]        = useState('')
  const [style,        setStyle]        = useState('Normal')
  const [strictMode,   setStrictMode]   = useState(false)
  const [localAlert,   setLocalAlert]   = useState(null)
  const [history,      setHistory]      = useState([])
  const [selectedJoke, setSelectedJoke] = useState(null)
  const [copiedId,     setCopiedId]     = useState(null)
  const [activeRun,    setActiveRun]    = useState({ topic: '', style: 'Normal' })

  const { streamingText, finalJoke, isLoading, error, startStream, reset } =
    useJokeStream()

  useEffect(() => {
    document.documentElement.classList.toggle('dark', isDark)
  }, [isDark])

  const activeAlert = localAlert ?? formatStreamError(error)

  const runGeneration = useCallback(
    (targetTopic, targetStyle) => {
      setLocalAlert(null)
      setSelectedJoke(null)
      const trimmed = targetTopic.trim()
      if (!trimmed) {
        setLocalAlert({ type: 'warning', message: 'Please enter a topic first.' })
        return
      }
      setActiveRun({ topic: trimmed, style: targetStyle })
      reset()
      startStream({
        topic: trimmed,
        style: targetStyle,
        strictMode,
        onDone: ({ joke }) => {
          setHistory((prev) => [
            {
              id: `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
              joke,
              topic: trimmed,
              style: targetStyle,
            },
            ...prev.slice(0, 5),
          ])
        },
      })
    },
    [strictMode, startStream, reset]
  )

  const handleGenerate = useCallback(() => {
    runGeneration(topic, style)
  }, [runGeneration, topic, style])

  const handleRegenerate = useCallback(() => {
    const targetTopic = activeRun.topic || topic
    const targetStyle = activeRun.topic ? activeRun.style : style
    runGeneration(targetTopic, targetStyle)
  }, [runGeneration, activeRun, topic, style])

  function handleSelectHistory(item) {
    setSelectedJoke(item)
    setActiveRun({ topic: item.topic, style: item.style })
    setTopic(item.topic)
    setStyle(item.style)
  }

  async function handleCopyHistory(e, item) {
    e.stopPropagation()
    try {
      await navigator.clipboard.writeText(item.joke)
      setCopiedId(item.id)
      setTimeout(() => setCopiedId(null), 1800)
    } catch (err) {
      console.error('Failed to copy', err)
    }
  }

  const displayedFinal = selectedJoke ? selectedJoke.joke : finalJoke
  const displayedStream = selectedJoke ? '' : streamingText

  return (
    <div className="min-h-screen bg-[#f8fafc] dark:bg-[#0a0b0e] text-slate-900 dark:text-slate-100 relative flex flex-col transition-colors duration-200 selection:bg-indigo-500/20">
      {/* Subtle editorial background */}
      <div aria-hidden="true" className="pointer-events-none fixed inset-0">
        <div className="absolute inset-0 bg-editorial-dots" />
        <div className="absolute -top-40 left-1/2 -translate-x-1/2 w-[56rem] h-[20rem] rounded-full bg-indigo-500/[0.06] dark:bg-indigo-500/[0.08] blur-[120px]" />
      </div>

      <Header isDark={isDark} onToggleTheme={() => setIsDark((d) => !d)} />

      <main className="relative z-10 flex-1 w-full max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-10">
        {/* Page Heading */}
        <div className="mb-7">
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-slate-950 dark:text-white">
            AI Joke Generator
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Generate structured setup-and-punchline jokes tailored to your topic and tone.
          </p>
        </div>

        {/* Alert */}
        {activeAlert && (
          <div
            className={`animate-fade-up mb-5 px-4 py-3 rounded-xl text-xs font-medium
                        border flex items-center gap-2.5
                        ${activeAlert.type === 'error'
                          ? 'bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-500/35 text-rose-800 dark:text-rose-200'
                          : 'bg-amber-50 dark:bg-amber-950/40 border-amber-200 dark:border-amber-500/35 text-amber-800 dark:text-amber-200'
                        }`}
            role="alert"
          >
            {activeAlert.type === 'error' ? (
              <AlertCircle className="w-4 h-4 shrink-0 text-rose-500 dark:text-rose-400" />
            ) : (
              <AlertTriangle className="w-4 h-4 shrink-0 text-amber-500 dark:text-amber-400" />
            )}
            <span>{activeAlert.message}</span>
          </div>
        )}

        {/* 2-Column Workspace */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left Panel: Controls */}
          <div
            className="lg:col-span-5 rounded-2xl bg-white dark:bg-[#111318]
                       border border-slate-200/90 dark:border-white/[0.08]
                       shadow-sm dark:shadow-[0_12px_36px_-12px_rgba(0,0,0,0.6)]
                       p-5 sm:p-6"
          >
            <TopicInput
              value={topic}
              onChange={setTopic}
              onEnter={handleGenerate}
              disabled={isLoading}
            />
            <StylePicker
              selected={style}
              onChange={setStyle}
              disabled={isLoading}
            />
            <StrictToggle
              checked={strictMode}
              onChange={setStrictMode}
              disabled={isLoading}
              isAdultStyle={style === 'Adult'}
            />
            <GenerateButton
              onClick={handleGenerate}
              isLoading={isLoading}
            />
          </div>

          {/* Right Panel: Output + History */}
          <div className="lg:col-span-7 flex flex-col gap-5">
            <JokeResult
              streamingText={displayedStream}
              finalJoke={displayedFinal}
              activeStyle={activeRun.style}
              activeTopic={activeRun.topic}
              selectedStyle={style}
              isLoading={isLoading}
              onRegenerate={handleRegenerate}
            />

            {history.length > 0 && (
              <section
                className="animate-fade-up rounded-2xl bg-white dark:bg-[#111318]
                           border border-slate-200/90 dark:border-white/[0.08]
                           shadow-sm overflow-hidden"
                aria-label="Recent generations"
              >
                <div className="px-5 py-3 border-b border-slate-100 dark:border-white/[0.07] flex items-center justify-between">
                  <div className="flex items-center gap-2 text-xs font-semibold text-slate-700 dark:text-slate-300">
                    <Clock className="w-3.5 h-3.5 text-slate-400" />
                    <span>Recent generations</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setHistory([])
                      setSelectedJoke(null)
                    }}
                    className="inline-flex items-center gap-1 text-xs text-slate-500
                               hover:text-rose-600 dark:hover:text-rose-400 transition-colors cursor-pointer"
                  >
                    <Trash2 className="w-3 h-3" />
                    <span>Clear</span>
                  </button>
                </div>

                <div className="divide-y divide-slate-100 dark:divide-white/[0.06] max-h-72 overflow-y-auto">
                  {history.map((item) => {
                    const meta = getStyleMeta(item.style)
                    const isViewing = displayedFinal === item.joke
                    return (
                      <div
                        key={item.id}
                        role="button"
                        tabIndex={0}
                        onClick={() => handleSelectHistory(item)}
                        onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && handleSelectHistory(item)}
                        className={`px-5 py-3.5 flex items-start justify-between gap-4 text-left
                                    transition-colors cursor-pointer
                                    ${isViewing
                                      ? 'bg-indigo-50/60 dark:bg-indigo-500/[0.08]'
                                      : 'hover:bg-slate-50 dark:hover:bg-white/[0.025]'
                                    }`}
                      >
                        <div className="min-w-0">
                          <div className="flex items-center gap-2 mb-1">
                            <span className="text-[11px] font-semibold text-indigo-600 dark:text-indigo-300">
                              {meta.label}
                            </span>
                            <span className="text-slate-300 dark:text-slate-600">/</span>
                            <span className="text-xs font-medium text-slate-500 dark:text-slate-400 truncate">
                              {item.topic}
                            </span>
                          </div>
                          <p className="text-sm text-slate-700 dark:text-slate-300 leading-relaxed whitespace-pre-line">
                            {item.joke}
                          </p>
                        </div>

                        <button
                          type="button"
                          onClick={(e) => handleCopyHistory(e, item)}
                          aria-label="Copy joke"
                          title="Copy joke"
                          className="p-1.5 rounded-lg text-slate-400 hover:text-slate-800 dark:hover:text-white
                                     hover:bg-slate-100 dark:hover:bg-white/[0.08]
                                     transition-colors shrink-0 cursor-pointer"
                        >
                          {copiedId === item.id ? (
                            <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                          ) : (
                            <Copy className="w-3.5 h-3.5" />
                          )}
                        </button>
                      </div>
                    )
                  })}
                </div>
              </section>
            )}
          </div>
        </div>
      </main>

      <footer className="relative z-10 border-t border-slate-200/80 dark:border-white/[0.07] py-5 px-4 sm:px-6 lg:px-8">
        <div className="max-w-6xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
          <span>Built by Tejas Oke &amp; Kartikey Singh</span>
          <span className="font-mono">FastAPI · llama.cpp · Uncensored 3B</span>
        </div>
      </footer>
    </div>
  )
}
