import { Loader2, ArrowRight } from 'lucide-react'

export default function GenerateButton({ onClick, isLoading }) {
  return (
    <button
      id="generate-btn"
      type="button"
      onClick={onClick}
      disabled={isLoading}
      className="group w-full py-3 px-4 rounded-xl font-semibold text-sm text-white
                 bg-indigo-600 hover:bg-indigo-700 active:bg-indigo-800
                 dark:bg-indigo-600 dark:hover:bg-indigo-500
                 shadow-md shadow-indigo-600/20
                 transition-all duration-150 cursor-pointer
                 disabled:opacity-60 disabled:cursor-not-allowed
                 flex items-center justify-center gap-2"
    >
      {isLoading ? (
        <>
          <Loader2 className="w-4 h-4 animate-spin text-white" />
          <span>Generating joke...</span>
        </>
      ) : (
        <>
          <span>Generate Joke</span>
          <ArrowRight className="w-4 h-4 text-indigo-100 transition-transform duration-150 group-hover:translate-x-0.5" />
        </>
      )}
    </button>
  )
}
