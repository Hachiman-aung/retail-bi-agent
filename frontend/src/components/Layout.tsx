import { NavLink, Outlet } from 'react-router-dom'
import { useFilters } from '../context/FiltersContext'
import { ErrorBox, Loading } from './StateViews'

const links = [
  { to: '/', label: 'Overview', end: true },
  { to: '/assistant', label: 'Ask the data' },
  { to: '/inventory', label: 'Inventory risk' },
  { to: '/about', label: 'About this demo' },
]

export function Layout() {
  const { meta, filters, error } = useFilters()
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">Retail BI Agent</div>
        <nav aria-label="Main">
          {links.map((l) => (
            <NavLink key={l.to} to={l.to} end={l.end} className={({ isActive }) => (isActive ? 'active' : undefined)}>
              {l.label}
            </NavLink>
          ))}
        </nav>
        <div className="demo-badge">Demo mode</div>
      </aside>
      <main>
        <p className="banner" role="note">
          Demo data only. Every figure here is synthetic and does not describe a real business.
          {meta && meta.llm_provider === 'mock' && ' The assistant is running without an AI key (basic mode).'}
        </p>
        {error ? (
          <ErrorBox title="Could not start the app" message={error} onRetry={() => window.location.reload()} />
        ) : !filters ? (
          <Loading label="Loading filters…" />
        ) : (
          <Outlet />
        )}
      </main>
    </div>
  )
}
