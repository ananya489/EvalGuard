import { lazy } from 'react'
import { createBrowserRouter, Navigate, Link, type RouteObject } from 'react-router-dom'
import { AppShell } from '@/components/layout/AppShell'
import { EmptyState } from '@/components/common/states'
const L = <T extends { default: React.ComponentType }>(f: () => Promise<T>) => lazy(f)
const Overview = L(() => import('@/features/overview/OverviewPage'))
const Projects = L(() => import('@/features/projects/ProjectsPage'))
const ProjectDetail = L(() => import('@/features/projects/ProjectDetailPage'))
const Datasets = L(() => import('@/features/datasets/DatasetsPage'))
const DatasetUpload = L(() => import('@/features/datasets/DatasetUploadPage'))
const DatasetDetail = L(() => import('@/features/datasets/DatasetDetailPage'))
const Models = L(() => import('@/features/models/ModelsPage'))
const Experiments = L(() => import('@/features/experiments/ExperimentsPage'))
const Wizard = L(() => import('@/features/experiments/ExperimentWizardPage'))
const Results = L(() => import('@/features/experiments/ExperimentResultsPage'))
const Live = L(() => import('@/features/evaluation/LivePage'))
const Comparison = L(() => import('@/features/comparison/ComparisonPage'))
const Regressions = L(() => import('@/features/regressions/RegressionsPage'))
const Gates = L(() => import('@/features/quality-gates/QualityGatesPage'))
const Activity = L(() => import('@/features/activity/ActivityPage'))
const Settings = L(() => import('@/features/settings/SettingsPage'))
const NotFound = () => <EmptyState title="Page not found" description="The page you requested does not exist." action={<Link className="text-primary" to="/overview">Go to overview</Link>} />
export const routes: RouteObject[] = [{ path: '/', element: <AppShell />, children: [
  { index: true, element: <Navigate to="/overview" replace /> }, { path: 'overview', element: <Overview /> },
  { path: 'projects', element: <Projects /> }, { path: 'projects/:projectId', element: <ProjectDetail /> },
  { path: 'datasets', element: <Datasets /> }, { path: 'datasets/new', element: <DatasetUpload /> }, { path: 'datasets/:datasetId', element: <DatasetDetail /> },
  { path: 'models', element: <Models /> },
  { path: 'experiments', element: <Experiments /> }, { path: 'experiments/new', element: <Wizard /> }, { path: 'experiments/:experimentId', element: <Results /> }, { path: 'experiments/:experimentId/live', element: <Live /> },
  { path: 'comparison', element: <Comparison /> }, { path: 'regressions', element: <Regressions /> }, { path: 'quality-gates', element: <Gates /> },
  { path: 'activity', element: <Activity /> }, { path: 'settings', element: <Settings /> }, { path: '*', element: <NotFound /> },
] }]
export const router = createBrowserRouter(routes)
