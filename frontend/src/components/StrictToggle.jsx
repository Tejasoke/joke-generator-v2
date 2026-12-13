export default function StrictToggle({ checked, onChange, disabled, isAdultStyle }) {
  const bypassed = checked && isAdultStyle

  return (
    <div className="mb-6">
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className="w-full flex items-center justify-between text-left
                   bg-slate-50/70 dark:bg-[#0c0e13] hover:bg-slate-100/80 dark:hover:bg-white/[0.04]
                   border border-slate-200 dark:border-white/[0.08]
                   hover:border-slate-300 dark:hover:border-white/[0.15]
                   rounded-xl px-4 py-3 transition-colors cursor-pointer
                   disabled:opacity-50 disabled:cursor-not-allowed"
      >
        <div className="min-w-0 pr-3">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-slate-800 dark:text-slate-200 text-xs font-semibold">
              Safe content filter
            </span>
            <span
              className={`text-[10px] font-mono px-1.5 py-0.5 rounded-md border
                          ${bypassed
                            ? 'bg-amber-50 dark:bg-amber-500/12 border-amber-200 dark:border-amber-400/30 text-amber-700 dark:text-amber-300'
                            : checked
                              ? 'bg-emerald-50 dark:bg-emerald-500/12 border-emerald-200 dark:border-emerald-400/30 text-emerald-700 dark:text-emerald-300'
                              : 'bg-white dark:bg-white/[0.05] border-slate-200 dark:border-white/[0.1] text-slate-600 dark:text-slate-400'
                          }`}
            >
              {bypassed ? 'Bypassed (18+)' : checked ? 'Enabled' : 'Off'}
            </span>
          </div>
          <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
            {bypassed
              ? 'Uncensored style allows explicit topics while filter is enabled'
              : checked
                ? 'Filters explicit sexual and offensive keywords'
                : 'Unfiltered model output'}
          </p>
        </div>

        <span
          aria-hidden="true"
          className={`relative inline-flex items-center w-10 h-5.5 rounded-full shrink-0
                      transition-colors duration-150
                      ${checked ? 'bg-indigo-600' : 'bg-slate-300 dark:bg-slate-700'}`}
        >
          <span
            className={`w-4 h-4 rounded-full bg-white shadow-xs transition-transform duration-150
                        ${checked ? 'translate-x-5' : 'translate-x-1'}`}
          />
        </span>
      </button>
    </div>
  )
}
