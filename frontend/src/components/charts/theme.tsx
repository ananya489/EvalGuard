import type { ReactNode } from 'react'
import { ResponsiveContainer } from 'recharts'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
export const COLORS = ['#818cf8', '#34d399', '#fbbf24', '#f87171', '#38bdf8', '#c084fc', '#fb923c']
export const axis = { tick: { fill: 'hsl(var(--muted))', fontSize: 11 }, stroke: 'hsl(var(--border))' }
export const grid = { stroke: 'hsl(var(--border))', strokeDasharray: '3 3' }
export const tooltipStyle = { contentStyle: { background: 'hsl(var(--elevated))', border: '1px solid hsl(var(--border))', borderRadius: 6, fontSize: 12, color: 'hsl(var(--fg))' }, labelStyle: { color: 'hsl(var(--fg))' }, itemStyle: { color: 'hsl(var(--fg))' } }
export const ChartCard = ({ title, description, height = 240, children, action }: { title: string; description?: string; height?: number; children: ReactNode; action?: ReactNode }) => (
  <Card><CardHeader title={title} description={description} action={action} /><CardBody><div style={{ height }}><ResponsiveContainer width="100%" height="100%">{children as React.ReactElement}</ResponsiveContainer></div></CardBody></Card>
)
