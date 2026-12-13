import { useEffect, useState } from 'react'
import { fetchHealth } from '../api/jokeApi'

export default function DeviceBadge() {
  const [info, setInfo] = useState(null)

  useEffect(() => {
    fetchHealth()
      .then((data) => setInfo(data))
      .catch(() => setInfo({ status: 'error' }))
  }, [])

  if (!info) {
    return (
      <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full text-[11px] font-mono
                      border border-slate-200 dark:border-white/[0.08]
                      bg-slate-50 dark:bg-white/[0.03] text-slate-500 dark:text-slate-400">
        <span className="w-1.5 h-1.5 rounded-full bg-slate-400 animate-pulse" />
        <span>Checking...</span>
      </div>
    )
  }

  const isError = info.status === 'error'
  const deviceLabel = info.device || 'CPU'

  return (
    <div
      className={`inline-flex items-center gap-2 px-2.5 py-1 rounded-full text-[11px] font-mono border
                  ${isError
                    ? 'border-rose-200 dark:border-rose-500/30 bg-rose-50 dark:bg-rose-500/10 text-rose-700 dark:text-rose-200'
                    : 'border-emerald-200 dark:border-emerald-500/25 bg-emerald-50 dark:bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                  }`}
      title={info.model || 'Backend health'}
    >
      <span
        className={`w-1.5 h-1.5 rounded-full ${
          isError ? 'bg-rose-500' : 'bg-emerald-500 dark:bg-emerald-400'
        }`}
      />
      <span>{isError ? 'Offline' : `Online · ${deviceLabel}`}</span>
    </div>
  )
}
