import type { AskResponse, DashboardSummary, Filters, InventoryPage, InventoryStatus, Meta } from '../types'

const BASE = '/api/v1'

export class ApiError extends Error {
  code: string
  status: number
  requestId?: string
  constructor(code: string, message: string, status: number, requestId?: string) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
    this.requestId = requestId
  }
}

type Params = Record<string, string | number | null | undefined>

function qs(params: Params): string {
  const u = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') u.set(k, String(v))
  }
  return u.toString()
}

const filterParams = (f: Filters): Params => ({
  start_date: f.start_date,
  end_date: f.end_date,
  branch_id: f.branch_id,
  category: f.category,
})

async function toApiError(res: Response): Promise<ApiError> {
  let body: { error?: { code?: string; message?: string; request_id?: string } } | null = null
  try {
    body = await res.json()
  } catch {
    /* non-JSON error body */
  }
  return new ApiError(
    body?.error?.code ?? 'http_error',
    body?.error?.message ?? `Request failed (${res.status})`,
    res.status,
    body?.error?.request_id,
  )
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(BASE + path, init)
  } catch {
    throw new ApiError('network_error', 'Cannot reach the server. Check that the backend is running.', 0)
  }
  if (!res.ok) throw await toApiError(res)
  return (await res.json()) as T
}

export interface InventoryQuery {
  branch_id: number | null
  category: string | null
  status: InventoryStatus | ''
  limit: number
  offset: number
}

export const api = {
  meta: () => request<Meta>('/meta'),

  summary: (f: Filters) => request<DashboardSummary>(`/dashboard/summary?${qs(filterParams(f))}`),

  inventory: (q: InventoryQuery) => request<InventoryPage>(`/inventory/risks?${qs({ ...q })}`),

  ask: (question: string, f: Filters) =>
    request<AskResponse>('/assistant/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, filters: filterParams(f) }),
    }),

  async downloadCsv(kind: 'sales' | 'inventory', f: Filters): Promise<void> {
    const path =
      kind === 'sales'
        ? `/reports/sales.csv?${qs(filterParams(f))}`
        : `/reports/inventory.csv?${qs({ branch_id: f.branch_id, category: f.category })}`
    let res: Response
    try {
      res = await fetch(BASE + path)
    } catch {
      throw new ApiError('network_error', 'Cannot reach the server. Check that the backend is running.', 0)
    }
    if (!res.ok) throw await toApiError(res)
    const match = /filename="([^"]+)"/.exec(res.headers.get('Content-Disposition') ?? '')
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = match?.[1] ?? `${kind}.csv`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  },
}
