import { Link } from 'react-router-dom'

interface Props {
  label: string
  value: string
  hint?: string
  to?: string
  tone?: 'default' | 'warn'
}

export function Kpi({ label, value, hint, to, tone = 'default' }: Props) {
  const body = (
    <>
      <span className="kpi-label">{label}</span>
      <span className={`kpi-value${tone === 'warn' ? ' kpi-warn' : ''}`}>{value}</span>
      {hint && <span className="kpi-hint">{hint}</span>}
    </>
  )
  return to ? (
    <Link to={to} className="kpi kpi-link">
      {body}
    </Link>
  ) : (
    <div className="kpi">{body}</div>
  )
}
