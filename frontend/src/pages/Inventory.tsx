import { useEffect, useState } from 'react'
import { api, ApiError } from '../api/client'
import { FilterBar } from '../components/FilterBar'
import { EmptyState, ErrorBox, Loading } from '../components/StateViews'
import { useReadyFilters } from '../context/FiltersContext'
import { fmtInt, STATUS_LABEL } from '../format'
import { useAsync } from '../hooks/useAsync'
import type { InventoryStatus } from '../types'

const PAGE_SIZE = 25
const STATUSES: InventoryStatus[] = ['STOCKOUT_RISK', 'REORDER_SOON', 'INSUFFICIENT_DATA', 'OK']

export default function Inventory() {
  const { filters } = useReadyFilters()
  const [status, setStatus] = useState<InventoryStatus | ''>('')
  const [page, setPage] = useState(0)
  const [exportError, setExportError] = useState<string | null>(null)

  useEffect(() => setPage(0), [filters.branch_id, filters.category, status])

  const { data, error, loading, retry } = useAsync(
    () =>
      api.inventory({
        branch_id: filters.branch_id,
        category: filters.category,
        status,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
    [filters.branch_id, filters.category, status, page],
  )

  const exportCsv = async () => {
    setExportError(null)
    try {
      await api.downloadCsv('inventory', filters)
    } catch (e) {
      setExportError(e instanceof ApiError ? e.message : 'Export failed.')
    }
  }

  const lastPage = data ? Math.max(0, Math.ceil(data.total / PAGE_SIZE) - 1) : 0

  return (
    <>
      <header className="page-head">
        <h1>Inventory risk</h1>
        <button type="button" className="btn" onClick={exportCsv}>
          Download inventory CSV
        </button>
      </header>
      <FilterBar showDates={false} />
      {exportError && <ErrorBox title="Could not export" message={exportError} />}

      {loading && !data && <Loading />}
      {error && <ErrorBox title="Could not load inventory." message={error} onRetry={retry} />}

      {data && !error && (
        <>
          <div className="chips" aria-label="Status summary">
            {STATUSES.map((s) => (
              <button
                key={s}
                type="button"
                className={`chip pill-${s}${status === s ? ' chip-on' : ''}`}
                onClick={() => setStatus(status === s ? '' : s)}
                aria-pressed={status === s}
              >
                {fmtInt(data.status_counts[s] ?? 0)} {STATUS_LABEL[s].toLowerCase()}
              </button>
            ))}
          </div>
          <details className="rules">
            <summary>How risk is calculated</summary>
            <p>{data.rule_description}</p>
          </details>

          {data.items.length === 0 ? (
            <EmptyState title="No stock lines match these filters." hint="Clear the status, branch or category filter." />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Status</th>
                    <th scope="col">Product</th>
                    <th scope="col">Branch</th>
                    <th scope="col" className="num">On hand</th>
                    <th scope="col" className="num">Avg/day</th>
                    <th scope="col" className="num">Lead time (d)</th>
                    <th scope="col" className="num">Reorder point</th>
                    <th scope="col" className="num">Days of cover</th>
                    <th scope="col">Why</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((i) => (
                    <tr key={`${i.branch}-${i.sku}`}>
                      <td>
                        <span className={`pill pill-${i.status}`}>{STATUS_LABEL[i.status]}</span>
                      </td>
                      <td>
                        {i.product}
                        <span className="sub">{i.sku}</span>
                      </td>
                      <td>{i.branch}</td>
                      <td className="num">{fmtInt(i.stock_on_hand)}</td>
                      <td className="num">{i.avg_daily_units.toFixed(2)}</td>
                      <td className="num">{i.lead_time_days}</td>
                      <td className="num">{fmtInt(i.reorder_point)}</td>
                      <td className="num">{i.days_of_cover === null ? 'n/a' : i.days_of_cover.toFixed(1)}</td>
                      <td className="why">{i.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="pager">
            <span>
              {data.total === 0 ? 0 : page * PAGE_SIZE + 1}–{Math.min((page + 1) * PAGE_SIZE, data.total)} of {fmtInt(data.total)}
            </span>
            <button type="button" className="btn" disabled={page === 0} onClick={() => setPage((p) => p - 1)}>
              Previous
            </button>
            <button type="button" className="btn" disabled={page >= lastPage} onClick={() => setPage((p) => p + 1)}>
              Next
            </button>
          </div>
        </>
      )}
    </>
  )
}
