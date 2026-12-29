import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { Kpi } from '../components/Kpi'

describe('Kpi', () => {
  it('shows label, value and hint', () => {
    render(
      <MemoryRouter>
        <Kpi label="Revenue" value="1,234.50" hint="after discounts" />
      </MemoryRouter>,
    )
    expect(screen.getByText('Revenue')).toBeInTheDocument()
    expect(screen.getByText('1,234.50')).toBeInTheDocument()
    expect(screen.getByText('after discounts')).toBeInTheDocument()
  })

  it('renders a link when `to` is given', () => {
    render(
      <MemoryRouter>
        <Kpi label="At risk" value="3" to="/inventory" />
      </MemoryRouter>,
    )
    expect(screen.getByRole('link')).toHaveAttribute('href', '/inventory')
  })
})
