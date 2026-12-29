import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api } from '../api/client'
import { addDays } from '../format'
import type { Filters, Meta } from '../types'

interface Ctx {
  meta: Meta | null
  error: string | null
  filters: Filters | null
  setFilters: (f: Filters) => void
}

const FiltersContext = createContext<Ctx | null>(null)

export function FiltersProvider({ children }: { children: ReactNode }) {
  const [meta, setMeta] = useState<Meta | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [filters, setFilters] = useState<Filters | null>(null)

  useEffect(() => {
    let cancelled = false
    api
      .meta()
      .then((m) => {
        if (cancelled) return
        setMeta(m)
        if (!m.data_end || !m.data_start) {
          setError('The database has no sales data yet. Run the seed script, then reload.')
          return
        }
        const start = addDays(m.data_end, -29)
        setFilters({
          start_date: start < m.data_start ? m.data_start : start,
          end_date: m.data_end,
          branch_id: null,
          category: null,
        })
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof Error ? e.message : 'Could not load settings.')
      })
    return () => {
      cancelled = true
    }
  }, [])

  return <FiltersContext.Provider value={{ meta, error, filters, setFilters }}>{children}</FiltersContext.Provider>
}

export function useFilters(): Ctx {
  const ctx = useContext(FiltersContext)
  if (!ctx) throw new Error('useFilters must be used inside <FiltersProvider>')
  return ctx
}

/** For pages rendered only after the layout has confirmed filters are loaded. */
export function useReadyFilters(): { meta: Meta; filters: Filters; setFilters: (f: Filters) => void } {
  const { meta, filters, setFilters } = useFilters()
  if (!meta || !filters) throw new Error('Filters are not ready')
  return { meta, filters, setFilters }
}
