import { RouterProvider } from 'react-router-dom'
import { ErrorBoundary } from '@/components/common/ErrorBoundary'
import { Providers } from '@/app/providers'
import { router } from '@/app/router'
export default function App() {
  return <ErrorBoundary><Providers><RouterProvider router={router} /></Providers></ErrorBoundary>
}
