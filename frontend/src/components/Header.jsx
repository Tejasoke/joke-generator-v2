import { ExternalLink, Sparkles, Sun, Moon } from 'lucide-react'
import DeviceBadge from './DeviceBadge'

export default function Header({ isDark, onToggleTheme }) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 dark:border-white/[0.08]
                       bg-white/85 dark:bg-[#0c0e13]/85 backdrop-blur-md">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 h-15 flex items-center justify-between gap-4">
        {/* Brand */}
        <div className="flex items-center gap-3 min-w-0">
          <div
            className="w-8 h-8 rounded-xl bg-indigo-600 text-white shadow-sm shadow-indigo-600/25
                       flex items-center justify-center shrink-0"
          >
            <Sparkles className="w-4 h-4" />
          </div>
          <div className="flex items-center gap-2.5 min-w-0">
            <span className="font-display text-base font-bold tracking-tight text-slate-900 dark:text-white truncate">
              Joke Studio
            </span>
            <span className="hidden sm:inline-block text-[11px] font-mono text-slate-500 dark:text-slate-400
                             px-2 py-0.5 rounded-md bg-slate-100 dark:bg-white/[0.05]
                             border border-slate-200 dark:border-white/[0.08]">
              Uncensored 3B
            </span>
          </div>
        </div>

        {/* Right Controls */}
        <div className="flex items-center gap-2 sm:gap-2.5 shrink-0">
          <DeviceBadge />

          <button
            type="button"
            onClick={onToggleTheme}
            aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
            title={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
            className="p-2 rounded-lg border border-slate-200 dark:border-white/[0.09]
                       bg-white dark:bg-white/[0.04] text-slate-600 dark:text-slate-300
                       hover:bg-slate-50 dark:hover:bg-white/[0.08] hover:text-slate-900 dark:hover:text-white
                       transition-colors cursor-pointer"
          >
            {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>

          <a
            href="/docs"
            target="_blank"
            rel="noreferrer"
            className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium
                       text-slate-700 dark:text-slate-200 hover:text-slate-950 dark:hover:text-white
                       bg-white dark:bg-white/[0.04] hover:bg-slate-50 dark:hover:bg-white/[0.08]
                       border border-slate-200 dark:border-white/[0.09] transition-colors"
          >
            <span>API Docs</span>
            <ExternalLink className="w-3 h-3 text-slate-400" />
          </a>
        </div>
      </div>
    </header>
  )
}
