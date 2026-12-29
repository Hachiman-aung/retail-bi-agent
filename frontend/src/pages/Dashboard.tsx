import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, ApiError } from '../api/client'
import { EmptyState, ErrorBox, Loading } from '../components/StateViews'
import { FilterBar } from '../components/FilterBar'
import { Kpi } from '../components/Kpi'
import { useReadyFilters } from '../context/FiltersContext'
import { fmtInt, fmtMoney } from '../format'
import { useAsync } from '../hooks/useAsync'

const TEAL = '#0d6e6e'
const SLATE = '#5b7b86'

export default function Dashboard() {
  const { filters } = useReadyFilters()
  const { data, error, loading, retry } = useAsync(() => api.summary(filters), [filters])
  const [exportError, setExportError] = useState<string | null>(null)

  const exportCsv = async () => {
    setExportError(null)
    try {
      await api.downloadCsv('sales', filters)
    } catch (e) {
      setExportError(e instanceof ApiError ? e.message : 'Export failed.')
    }
  }

  return (
    <>
      <header className="page-head">
        <h1>Sales overview</h1>
        <button type="button" className="btn" onClick={exportCsv}>
          Download sales CSV
        </button>
      </header>
      <FilterBar />
      {exportError && <ErrorBox title="Could not export" message={exportError} />}

      {loading && !data && <Loading />}
      {error && <ErrorBox title="Could not load the dashboard." message={error} onRetry={retry} />}

      {data && !error && (
        <>
          <section className="kpis" aria-label="Key figures">
            <Kpi label="Revenue" value={fmtMoney(data.kpis.revenue)} hint="after discounts" />
            <Kpi label="Orders" value={fmtInt(data.kpis.orders)} />
            <Kpi label="Units sold" value={fmtInt(data.kpis.units)} />
            <Kpi label="Gross profit" value={fmtMoney(data.kpis.gross_profit)} hint="revenue minus product cost" />
            <Kpi
              label="Products at reorder risk"
              value={fmtInt(data.kpis.products_at_risk)}
              hint="see inventory"
              to="/inventory"
              tone={data.kpis.products_at_risk > 0 ? 'warn' : 'default'}
            />
          </section>

          {data.kpis.orders === 0 ? (
            <EmptyState title="No sales match these filters." hint="Widen the date range or clear the branch and category filters." />
          ) : (
            <>
              <section className="panel">
                <h2>Revenue by day</h2>
                <ResponsiveContainer width="100%" height={260}>
                  <LineChart data={data.revenue_trend} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                    <CartesianGrid stroke="#e3e8e6" vertical={false} />
                    <XAxis dataKey="period" tickFormatter={(d: string) => d.slice(5)} minTickGap={24} tick={{ fontSize: 12 }} />
                    <YAxis tickFormatter={(v: number) => fmtInt(Math.round(v))} width={64} tick={{ fontSize: 12 }} />
                    <Tooltip formatter={(v) => fmtMoney(Number(v))} labelFormatter={(l) => String(l)} />
                    <Line type="monotone" dataKey="revenue" name="Revenue" stroke={TEAL} strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </section>

              <div className="two-col">
                <section className="panel">
                  <h2>Top 10 products by revenue</h2>
                  <ResponsiveContainer width="100%" height={320}>
                    <BarChart data={data.top_products} layout="vertical" margin={{ top: 4, right: 16, left: 8, bottom: 0 }}>
                      <CartesianGrid stroke="#e3e8e6" horizontal={false} />
                      <XAxis type="number" tickFormatter={(v: number) => fmtInt(Math.round(v))} tick={{ fontSize: 12 }} />
                      <YAxis type="category" dataKey="product" width={150} tick={{ fontSize: 12 }} />
                      <Tooltip formatter={(v) => fmtMoney(Number(v))} />
                      <Bar dataKey="revenue" name="Revenue" fill={TEAL} radius={[0, 3, 3, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </section>
                <section className="panel">
                  <h2>Revenue by branch</h2>
                  <ResponsiveContainer width="100%" height={320}>
                    <BarChart data={data.branch_revenue} margin={{ top: 4, right: 16, left: 0, bottom: 0 }}>
                      <CartesianGrid stroke="#e3e8e6" vertical={false} />
                      <XAxis dataKey="branch" tick={{ fontSize: 12 }} />
                      <YAxis tickFormatter={(v: number) => fmtInt(Math.round(v))} width={64} tick={{ fontSize: 12 }} />
                      <Tooltip formatter={(v) => fmtMoney(Number(v))} />
                      <Bar dataKey="revenue" name="Revenue" fill={SLATE} radius={[3, 3, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </section>
              </div>
            </>
          )}
        </>
      )}
    </>
  )
}
