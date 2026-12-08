import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Providers } from '@/app/providers'
import { routes } from '@/app/router'
import { resetDb } from '@/services/mock/db'

const PATHS: [string, RegExp][] = [
  ['/overview', /^Overview$/], ['/projects', /^Projects$/], ['/projects/prj_cs_tutor', /Computer Science AI Tutor/], ['/datasets', /^Datasets$/], ['/datasets/new', /Upload dataset/],
  ['/datasets/ds_cs_fundamentals', /CS Fundamentals/], ['/models', /Model Registry/], ['/experiments', /^Experiments$/], ['/experiments/new', /New experiment/],
  ['/experiments/exp_004', /prompt rewrite/], ['/experiments/exp_010/live', /Algorithms reasoning sweep/], ['/comparison', /Model Comparison/], ['/regressions', /Regression Testing/],
  ['/quality-gates', /^Quality Gates$/], ['/activity', /Activity/], ['/settings', /^Settings$/], ['/nope', /Page not found/],
]
beforeEach(() => { localStorage.clear(); resetDb() })
afterEach(cleanup)
describe('route smoke tests', () => {
  for (const [path, title] of PATHS) {
    it(`renders ${path} without console errors`, async () => {
      const err = vi.spyOn(console, 'error').mockImplementation(() => {})
      render(<Providers><RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} /></Providers>)
      await waitFor(() => expect(screen.getAllByText(title).length).toBeGreaterThan(0), { timeout: 5000 })
      cleanup()
      const real = err.mock.calls.filter((c) => !String(c[0]).includes('not wrapped in act'))
      err.mockRestore()
      expect(real).toEqual([])
    }, 30000) // lazy routes compile on first render
  }
})

describe('mock mode guidance', () => {
  it('labels mock data and explains how to connect the backend', async () => {
    render(<Providers><RouterProvider router={createMemoryRouter(routes, { initialEntries: ['/settings'] })} /></Providers>)
    await waitFor(() => expect(screen.getByText('Connect to the backend')).toBeInTheDocument())
    expect(screen.getByText('Mock data')).toBeInTheDocument()
    expect(screen.getByText('npm run dev:real')).toBeInTheDocument()
  })
})
