import { JOKE_STYLES, getStyleMeta } from '../constants/styles'

export default function StylePicker({ selected, onChange, disabled }) {
  const activeStyle = getStyleMeta(selected)

  return (
    <div className="mb-6">
      <div className="flex items-center justify-between mb-2">
        <label className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
          Style
        </label>
        <span className="text-xs text-slate-500 dark:text-slate-400">
          {activeStyle.desc}
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5" role="group" aria-label="Joke style">
        {JOKE_STYLES.map(({ key, label, desc, Icon }) => {
          const isSelected = selected === key
          return (
            <button
              key={key}
              type="button"
              onClick={() => !disabled && onChange(key)}
              disabled={disabled}
              aria-pressed={isSelected}
              className={`flex items-center gap-3 px-3.5 py-2.5 rounded-xl border text-left
                          transition-all duration-150 cursor-pointer
                          disabled:opacity-50 disabled:cursor-not-allowed
                          ${isSelected
                            ? 'bg-indigo-50/90 dark:bg-indigo-500/14 border-indigo-500 dark:border-indigo-400/55 ring-2 ring-indigo-500/15 shadow-xs'
                            : 'bg-slate-50/70 dark:bg-[#0c0e13] border-slate-200 dark:border-white/[0.08] hover:border-slate-300 dark:hover:border-white/[0.16] hover:bg-slate-100/70 dark:hover:bg-white/[0.04]'
                          }`}
            >
              <div
                className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 transition-colors
                            ${isSelected
                              ? 'bg-indigo-600 text-white shadow-xs'
                              : 'bg-white dark:bg-white/[0.05] border border-slate-200 dark:border-white/[0.08] text-slate-500 dark:text-slate-400'
                            }`}
              >
                <Icon className="w-4 h-4" />
              </div>

              <div className="min-w-0">
                <span className={`block text-xs font-semibold leading-tight ${isSelected ? 'text-indigo-950 dark:text-white' : 'text-slate-800 dark:text-slate-200'}`}>
                  {label}
                </span>
                <span className={`block text-[11px] leading-tight mt-0.5 ${isSelected ? 'text-indigo-700/90 dark:text-indigo-200/80' : 'text-slate-500 dark:text-slate-400'}`}>
                  {desc}
                </span>
              </div>
            </button>
          )
        })}
      </div>
    </div>
  )
}
