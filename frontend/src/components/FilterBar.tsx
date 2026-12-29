import { useState } from 'react'
import { useReadyFilters } from '../context/FiltersContext'

export function FilterBar({ showDates = true }: { showDates?: boolean }) {
  const { meta, filters, setFilters } = useReadyFilters()
  const [warning, setWarning] = useState<string | null>(null)

  const changeDate = (key: 'start_date' | 'end_date', value: string) => {
    if (!value) return
    const next = { ...filters, [key]: value }
    if (next.start_date > next.end_date) {
      setWarning('Start date must be on or before the end date.')
      return
    }
    setWarning(null)
    setFilters(next)
  }

  return (
    <div className="filters" role="group" aria-label="Filters">
      {showDates && (
        <>
          <label>
            Start date
            <input
              type="date"
              value={filters.start_date}
              min={meta.data_start ?? undefined}
              max={meta.data_end ?? undefined}
              onChange={(e) => changeDate('start_date', e.target.value)}
            />
          </label>
          <label>
            End date
            <input
              type="date"
              value={filters.end_date}
              min={meta.data_start ?? undefined}
              max={meta.data_end ?? undefined}
              onChange={(e) => changeDate('end_date', e.target.value)}
            />
          </label>
        </>
      )}
      <label>
        Branch
        <select
          value={filters.branch_id ?? ''}
          onChange={(e) => setFilters({ ...filters, branch_id: e.target.value ? Number(e.target.value) : null })}
        >
          <option value="">All branches</option>
          {meta.branches.map((b) => (
            <option key={b.id} value={b.id}>
              {b.name} ({b.city})
            </option>
          ))}
        </select>
      </label>
      <label>
        Category
        <select
          value={filters.category ?? ''}
          onChange={(e) => setFilters({ ...filters, category: e.target.value || null })}
        >
          <option value="">All categories</option>
          {meta.categories.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </label>
      {warning && (
        <p className="filter-warning" role="alert">
          {warning}
        </p>
      )}
    </div>
  )
}
