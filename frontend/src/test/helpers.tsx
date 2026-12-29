import { render } from '@testing-library/react'
import type { ReactElement } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { FiltersProvider, useFilters } from '../context/FiltersContext'
import type { Meta } from '../types'

export const META: Meta = {
  app_env: 'demo',
  llm_provider: 'mock',
  inventory_window_days: 30,
  branches: [
    { id: 1, name: 'Downtown', city: 'Yangon' },
    { id: 2, name: 'Central', city: 'Mandalay' },
  ],
  categories: ['Beverages', 'Grocery'],
  data_start: '2026-05-01',
  data_end: '2026-09-30',
  refreshed_at: '2026-10-01T00:00:00+00:00',
  data_source: 'synthetic',
}

// Pages assume filters are loaded (the real Layout guarantees it), so wait for them here too.
function Gate({ children }: { children: ReactElement }) {
  const { filters } = useFilters()
  return filters ? children : null
}

export function renderWithProviders(ui: ReactElement) {
  return render(
    <MemoryRouter>
      <FiltersProvider>
        <Gate>{ui}</Gate>
      </FiltersProvider>
    </MemoryRouter>,
  )
}
