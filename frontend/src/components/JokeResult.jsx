import { useState } from 'react'
import { Copy, Check, RotateCcw, Sparkles } from 'lucide-react'
import { getStyleMeta } from '../constants/styles'

function parseJokeParts(text) {
  if (!text) return { setup: null, punchline: null }
  if (text.includes('Punchline:')) {
    const [rawSetup, ...rest] = text.split('Punchline:')
    return {
      setup: rawSetup.replace(/^Setup:\s*/i, '').trim(),
      punchline: rest.join('Punchline:').trim(),
    }
  }
  if (text.startsWith('Setup:')) {
    return {
      setup: text.replace(/^Setup:\s*/i, '').trim(),
      punchline: null,
    }
  }
  return { setup: null, punchline: null }
}

export default function JokeResult({
  streamingText,
  finalJoke,
  activeStyle,
  activeTopic,
  selectedStyle,
  isLoading,
  onRegenerate,
}) {
  const [copied, setCopied] = useState(false)

  const displayText = finalJoke ?? streamingText
  const { setup, punchline } = parseJokeParts(displayText)
  const hasContent = Boolean(isLoading || displayText)
  const styleMeta = getStyleMeta(hasContent ? activeStyle : selectedStyle)

  async function handleCopy() {
    if (!displayText) return
    try {
      await navigator.clipboard.writeText(displayText)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch (e) {
      console.error('Failed to copy', e)
    }
  }

  return (
    <section
      className="rounded-2xl bg-white dark:bg-[#111318]
                 border border-slate-200/90 dark:border-white/[0.08]
                 shadow-sm dark:shadow-[0_12px_36px_-12px_rgba(0,0,0,0.6)]
                 min-h-[320px] flex flex-col justify-between"
      role="region"
      aria-label="Generated output"
      aria-live="polite"
    >
      {/* Header bar */}
      <div className="px-5 sm:px-6 py-4 border-b border-slate-100 dark:border-white/[0.07] flex items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 min-w-0">
          <span
            className="inline-flex items-center gap-1.5 text-xs font-semibold
                       text-indigo-700 dark:text-indigo-300
                       px-2.5 py-1 rounded-lg bg-indigo-50 dark:bg-indigo-500/15
                       border border-indigo-200/80 dark:border-indigo-400/25"
          >
            <styleMeta.Icon className="w-3.5 h-3.5" />
            <span>{styleMeta.label}</span>
          </span>
          {hasContent && activeTopic && (
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400 truncate">
              {activeTopic}
            </span>
          )}
        </div>

        <div className="shrink-0">
          {finalJoke ? (
            <span className="text-[11px] font-mono text-emerald-700 dark:text-emerald-400 flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 dark:bg-emerald-400" />
              Completed
            </span>
          ) : isLoading ? (
            <span className="text-[11px] font-mono text-indigo-600 dark:text-indigo-300 flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-indigo-500 dark:bg-indigo-400 animate-pulse" />
              Generating
            </span>
          ) : (
            <span className="text-[11px] font-mono text-slate-400 dark:text-slate-500">
              Preview
            </span>
          )}
        </div>
      </div>

      {/* Output Body */}
      <div className="px-5 sm:px-7 py-8 my-auto">
        {!hasContent ? (
          <div className="max-w-md">
            <div className="w-10 h-10 rounded-xl bg-indigo-50 dark:bg-indigo-500/12 border border-indigo-100 dark:border-indigo-400/20 flex items-center justify-center mb-4">
              <Sparkles className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
            </div>
            <h2 className="font-display text-lg font-semibold text-slate-900 dark:text-slate-100 mb-1.5">
              Ready to generate
            </h2>
            <p className="text-sm text-slate-500 dark:text-slate-400 leading-relaxed">
              Enter a topic on the left, choose a comedic style, and click <span className="font-medium text-slate-700 dark:text-slate-200">Generate Joke</span>. The model ranks multiple candidates and streams the best Setup &amp; Punchline.
            </p>
          </div>
        ) : isLoading && !displayText ? (
          <div className="space-y-3" aria-label="Generating joke candidates">
            <p className="text-xs font-mono text-indigo-600 dark:text-indigo-300 mb-2">
              Generating &amp; ranking best punchline...
            </p>
            <div className="h-4 w-11/12 rounded-md bg-slate-200/80 dark:bg-white/[0.07] animate-pulse" />
            <div className="h-4 w-3/4 rounded-md bg-slate-100 dark:bg-white/[0.05] animate-pulse" />
            <div className="h-5 w-4/5 rounded-md bg-indigo-100 dark:bg-indigo-500/15 animate-pulse mt-3" />
          </div>
        ) : setup && punchline ? (
          <div className="animate-fade-up space-y-6">
            <div>
              <span className="block text-[11px] font-mono uppercase tracking-wider text-slate-400 dark:text-slate-500 mb-2">
                Setup
              </span>
              <p className="text-base sm:text-lg text-slate-700 dark:text-slate-200 leading-relaxed">
                {setup}
              </p>
            </div>
            <div className="pl-4 border-l-3 border-indigo-500 dark:border-indigo-400">
              <span className="block text-[11px] font-mono uppercase tracking-wider text-indigo-600 dark:text-indigo-400 mb-1.5">
                Punchline
              </span>
              <p className="font-display text-xl sm:text-2xl font-semibold text-slate-950 dark:text-white leading-snug tracking-tight">
                {punchline}
              </p>
            </div>
          </div>
        ) : (
          <p className="text-base sm:text-lg text-slate-800 dark:text-slate-100 leading-relaxed whitespace-pre-line">
            {displayText}
            {!finalJoke && <span className="cursor-blink" aria-hidden="true" />}
          </p>
        )}
      </div>

      {/* Footer Actions */}
      <div className="px-5 sm:px-6 py-3.5 border-t border-slate-100 dark:border-white/[0.07] bg-slate-50/70 dark:bg-black/20 rounded-b-2xl flex items-center justify-between gap-2 flex-wrap">
        <span className="text-[11px] font-mono text-slate-400 dark:text-slate-500">
          Uncensored 3B · Abliterated
        </span>

        {finalJoke && (
          <div className="flex items-center gap-2 ml-auto">
            <button
              type="button"
              onClick={handleCopy}
              title="Copy setup and punchline to clipboard"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium
                         bg-white dark:bg-white/[0.05] border border-slate-200 dark:border-white/[0.1]
                         text-slate-700 dark:text-slate-200
                         hover:bg-slate-100 dark:hover:bg-white/[0.1] transition-colors cursor-pointer"
            >
              {copied ? (
                <>
                  <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                  <span className="text-emerald-700 dark:text-emerald-300">Copied</span>
                </>
              ) : (
                <>
                  <Copy className="w-3.5 h-3.5 text-slate-400" />
                  <span>Copy</span>
                </>
              )}
            </button>

            <button
              type="button"
              onClick={onRegenerate}
              disabled={isLoading}
              title="Generate a fresh joke for the same topic and style"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium
                         bg-indigo-600 hover:bg-indigo-700 text-white shadow-xs
                         transition-colors cursor-pointer disabled:opacity-50"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Regenerate</span>
            </button>
          </div>
        )}
      </div>
    </section>
  )
}
