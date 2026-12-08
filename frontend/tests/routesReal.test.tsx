import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { installFakeBackend } from './fakeBackend'

// Lazy routes compile on first use, so the first render can be slow.
// Real mode: the app talks to the (fake) FastAPI backend instead of mock data.
vi.mock('@/services/api/client', async (importOriginal) => ({ ...(await importOriginal<object>()), USE_MOCK_API: false }))

const { Providers } = await import('@/app/providers')
const { routes } = await import('@/app/router')

const PATHS: [string, RegExp][] = [
  ['/overview', /^Overview$/], ['/projects', /^Projects$/], ['/projects/p1', /Networking Evaluation/], ['/datasets', /^Datasets$/],
  ['/datasets/new', /Upload dataset/], ['/datasets/d1', /Networking QA/], ['/models', /Model Registry/], ['/experiments', /^Experiments$/],
  ['/experiments/new', /New experiment/], ['/experiments/e1', /Networking Benchmark/], ['/experiments/e1/live', /Networking Benchmark/],
  ['/comparison', /Model Comparison/], ['/regressions', /Regression Testing/], ['/quality-gates', /^Quality Gates$/], ['/activity', /Activity/], ['/settings', /^Settings$/],
]

beforeEach(() => { localStorage.clear(); installFakeBackend() })
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

const renderAt = (path: string) => render(<Providers><RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} /></Providers>)

describe('route smoke tests (real backend mode)', () => {
  for (const [path, title] of PATHS) {
    it(`renders ${path} against the backend without console errors`, async () => {
      const err = vi.spyOn(console, 'error').mockImplementation(() => {})
      renderAt(path)
      await waitFor(() => expect(screen.getAllByText(title).length).toBeGreaterThan(0), { timeout: 5000 })
      await new Promise((r) => setTimeout(r, 150))
      cleanup()
      const real = err.mock.calls.filter((c) => !String(c[0]).includes('not wrapped in act'))
      err.mockRestore()
      expect(real).toEqual([])
    }, 30000)
  }

  it('quality gates show backend rules and server-side results', async () => {
    renderAt('/quality-gates')
    await waitFor(() => expect(screen.getAllByText('Correctness floor').length).toBeGreaterThan(0))
    expect(screen.queryByText('Preview data')).not.toBeInTheDocument()
    expect(screen.getByText(/gate-check\?strict=true/)).toBeInTheDocument()
  })

  it('settings lets you save and test an API key', async () => {
    const { fireEvent } = await import('@testing-library/react')
    renderAt('/settings')
    const input = await screen.findByLabelText('New API key')
    fireEvent.change(input, { target: { value: 'eg_valid' } })
    fireEvent.click(screen.getByText('Save key'))
    await waitFor(() => expect(screen.getByText(/write · project/)).toBeInTheDocument())
    expect(localStorage.getItem('evalguard.apiKey')).toBe('eg_valid')
  })

  it('shows the Live API badge', async () => {
    renderAt('/overview')
    await waitFor(() => expect(screen.getByText('Live API')).toBeInTheDocument())
    expect(screen.queryByText('Mock data')).not.toBeInTheDocument()
  })

  it('model form does not ask for provider keys or URLs', async () => {
    const { fireEvent } = await import('@testing-library/react')
    renderAt('/models')
    fireEvent.click((await screen.findAllByRole('button', { name: /Add model/ }))[0])
    await waitFor(() => expect(screen.getByText(/Provider API keys are not entered here/)).toBeInTheDocument())
    expect(screen.queryByLabelText('Credential reference')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Base URL')).not.toBeInTheDocument()
    const providers = [...(screen.getByLabelText('Provider') as HTMLSelectElement).options].map((o) => o.value)
    expect(providers).toEqual(['gemini', 'groq', 'ollama'])
  })

  it('shows the real activity feed without a preview label', async () => {
    renderAt('/activity')
    await waitFor(() => expect(screen.getByText('Worker lease expired; job requeued')).toBeInTheDocument())
    expect(screen.queryByText('Preview data')).not.toBeInTheDocument()
  })

  it('shows real experiment data, not the simulation badge', async () => {
    renderAt('/experiments/e1')
    await waitFor(() => expect(screen.getAllByText(/Networking Benchmark/).length).toBeGreaterThan(0))
    expect(screen.queryByText('Simulated')).not.toBeInTheDocument()
  })

  it('live monitor reads job counts from the backend', async () => {
    renderAt('/experiments/e1/live')
    await waitFor(() => expect(screen.getByText(/Progress is read from the job queue/)).toBeInTheDocument())
    await waitFor(() => expect(screen.getByText(/1 \/ 1 \(100%\)/)).toBeInTheDocument())
    expect(screen.queryByText(/Worker activity/)).not.toBeInTheDocument()
  })
})
