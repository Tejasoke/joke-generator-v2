import { Shuffle, X } from 'lucide-react'

const SUGGESTIONS = [
  'Software engineering',
  'Monday standup',
  'Job interviews',
  'First dates',
  'Gym culture',
  'Coffee addiction',
  'Tax season',
  'Corporate meetings',
]

export default function TopicInput({ value, onChange, onEnter, disabled }) {
  function handleRandom() {
    if (disabled) return
    const pool = SUGGESTIONS.filter((item) => item.toLowerCase() !== value.trim().toLowerCase())
    const pick = pool[Math.floor(Math.random() * pool.length)] || SUGGESTIONS[0]
    onChange(pick)
  }

  return (
    <div className="mb-6">
      <div className="flex items-center justify-between mb-2">
        <label
          htmlFor="topic-input"
          className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
        >
          Topic
        </label>

        <button
          type="button"
          onClick={handleRandom}
          disabled={disabled}
          title="Fill a random sample topic"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-indigo-600 dark:text-indigo-400
                     hover:text-indigo-700 dark:hover:text-indigo-300 transition-colors cursor-pointer
                     disabled:opacity-40 disabled:cursor-not-allowed"
        >
          <Shuffle className="w-3.5 h-3.5" />
          <span>Random topic</span>
        </button>
      </div>

      <div className="relative">
        <input
          id="topic-input"
          type="text"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && !disabled && onEnter()}
          disabled={disabled}
          placeholder="e.g. gym culture, job interviews, Mondays..."
          autoComplete="off"
          className="w-full bg-slate-50 dark:bg-[#0c0e13] border border-slate-200 dark:border-white/[0.11]
                     rounded-xl text-slate-900 dark:text-slate-100 placeholder-slate-400 dark:placeholder-slate-500
                     pl-4 pr-10 py-3 text-sm outline-none
                     transition-all duration-150
                     hover:border-slate-300 dark:hover:border-white/[0.2]
                     focus:bg-white dark:focus:bg-[#0e1017]
                     focus:border-indigo-500 focus:ring-3 focus:ring-indigo-500/15
                     disabled:opacity-50 disabled:cursor-not-allowed"
        />

        {value && !disabled && (
          <button
            type="button"
            onClick={() => onChange('')}
            aria-label="Clear topic"
            title="Clear topic"
            className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg
                       text-slate-400 hover:text-slate-700 dark:hover:text-slate-200
                       hover:bg-slate-200/70 dark:hover:bg-white/[0.08]
                       transition-colors cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Preset topic pills */}
      <div className="mt-2.5 flex items-center gap-1.5 flex-wrap">
        {SUGGESTIONS.slice(0, 6).map((suggestion) => {
          const active = value.trim().toLowerCase() === suggestion.toLowerCase()
          return (
            <button
              key={suggestion}
              type="button"
              disabled={disabled}
              onClick={() => onChange(suggestion)}
              className={`text-xs px-2.5 py-1 rounded-lg border font-medium transition-all cursor-pointer
                          disabled:opacity-40 disabled:cursor-not-allowed
                          ${active
                            ? 'bg-indigo-50 dark:bg-indigo-500/18 border-indigo-300 dark:border-indigo-400/45 text-indigo-700 dark:text-indigo-200'
                            : 'bg-slate-50 dark:bg-white/[0.03] border-slate-200 dark:border-white/[0.08] text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200 hover:border-slate-300 dark:hover:border-white/[0.16] hover:bg-slate-100 dark:hover:bg-white/[0.06]'
                          }`}
            >
              {suggestion}
            </button>
          )
        })}
      </div>
    </div>
  )
}
