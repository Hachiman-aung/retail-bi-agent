import { useRef, useState, type FormEvent } from 'react'
import { api } from '../api/client'
import { FilterBar } from '../components/FilterBar'
import { ResultTable } from '../components/ResultTable'
import { ErrorBox } from '../components/StateViews'
import { useReadyFilters } from '../context/FiltersContext'
import type { AskResponse } from '../types'

const SUGGESTIONS = [
  'Show the top five products by revenue in the selected period.',
  'Summarize sales compared with the previous period.',
  'Compare branch sales for the selected period.',
  'Which products are at reorder risk?',
]

interface Turn {
  id: number
  question: string
  pending: boolean
  response?: AskResponse
  error?: string
}

export default function Assistant() {
  const { filters } = useReadyFilters()
  const [input, setInput] = useState('')
  const [turns, setTurns] = useState<Turn[]>([])
  const nextId = useRef(1)
  const busy = turns.some((t) => t.pending)

  const ask = async (question: string) => {
    const q = question.trim()
    if (q.length < 3 || busy) return
    const id = nextId.current++
    setInput('')
    setTurns((t) => [...t, { id, question: q, pending: true }])
    try {
      const response = await api.ask(q, filters)
      setTurns((t) => t.map((x) => (x.id === id ? { ...x, pending: false, response } : x)))
    } catch (e) {
      const message = e instanceof Error ? e.message : 'Something went wrong.'
      setTurns((t) => t.map((x) => (x.id === id ? { ...x, pending: false, error: message } : x)))
    }
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    void ask(input)
  }

  return (
    <>
      <header className="page-head">
        <h1>Ask the data</h1>
      </header>
      <p className="lead">
        Ask in plain English. Questions use the filters below unless you name a period, such as “last month”.
        The assistant only reads from approved reports. It can’t change data or place orders.
      </p>
      <FilterBar />

      <div className="suggestions" aria-label="Example questions">
        {SUGGESTIONS.map((s) => (
          <button key={s} type="button" className="chip" onClick={() => void ask(s)} disabled={busy}>
            {s}
          </button>
        ))}
      </div>

      <div className="thread" aria-live="polite">
        {turns.map((t) => (
          <article key={t.id} className="turn">
            <p className="q">{t.question}</p>
            {t.pending && <p className="state" role="status">Working on it…</p>}
            {t.error && <ErrorBox title="Could not answer that." message={t.error} />}
            {t.response && <Answer r={t.response} />}
          </article>
        ))}
      </div>

      <form className="ask" onSubmit={onSubmit}>
        <label className="sr-only" htmlFor="question">
          Your question
        </label>
        <input
          id="question"
          value={input}
          maxLength={500}
          placeholder="For example: Which branch sold the most last month?"
          onChange={(e) => setInput(e.target.value)}
        />
        <button type="submit" className="btn btn-primary" disabled={busy || input.trim().length < 3}>
          Ask
        </button>
      </form>
    </>
  )
}

function Answer({ r }: { r: AskResponse }) {
  return (
    <div className="answer">
      <p>{r.answer}</p>
      <p className="meta-line">
        {r.explanation_source === 'ai' ? 'AI-written explanation of the computed numbers' : 'Basic summary of the computed numbers'}
        {r.period && ` · ${r.period.start_date} to ${r.period.end_date}`}
        {r.tool_used && ` · report: ${r.tool_used}`}
      </p>
      <ResultTable rows={r.result} />
      {r.caveats.length > 0 && (
        <details className="rules">
          <summary>Caveats and assumptions</summary>
          <ul>
            {r.caveats.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
        </details>
      )}
      {r.request_id && <p className="req">Request ID: {r.request_id}</p>}
    </div>
  )
}
