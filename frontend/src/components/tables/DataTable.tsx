import { flexRender, getCoreRowModel, getFilteredRowModel, getPaginationRowModel, getSortedRowModel, useReactTable, type ColumnDef, type SortingState } from '@tanstack/react-table'
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Search } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/form'
import { EmptyState } from '@/components/common/states'
import { cn } from '@/lib/cn'
interface Props<T> { data: T[]; columns: ColumnDef<T>[]; searchPlaceholder?: string; pageSize?: number; onRowClick?: (r: T) => void; toolbar?: ReactNode; emptyTitle?: string; initialSort?: SortingState; noSearch?: boolean }
export function DataTable<T>({ data, columns, searchPlaceholder = 'Search...', pageSize = 10, onRowClick, toolbar, emptyTitle = 'No results', initialSort = [], noSearch }: Props<T>) {
  const [sorting, setSorting] = useState<SortingState>(initialSort)
  const [filter, setFilter] = useState('')
  const t = useReactTable({ data, columns, state: { sorting, globalFilter: filter }, onSortingChange: setSorting, onGlobalFilterChange: setFilter, getCoreRowModel: getCoreRowModel(), getSortedRowModel: getSortedRowModel(), getFilteredRowModel: getFilteredRowModel(), getPaginationRowModel: getPaginationRowModel(), initialState: { pagination: { pageSize } } })
  const rows = t.getRowModel().rows
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        {!noSearch && <div className="relative w-full max-w-xs"><Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted" aria-hidden /><Input aria-label="Search table" className="pl-8" placeholder={searchPlaceholder} value={filter} onChange={(e) => setFilter(e.target.value)} /></div>}
        {toolbar}
      </div>
      <div className="overflow-x-auto rounded-lg border bg-surface">
        <table className="w-full text-left text-sm">
          <thead className="border-b bg-elevated/50 text-xs text-muted">
            {t.getHeaderGroups().map((hg) => (<tr key={hg.id}>{hg.headers.map((h) => {
              const dir = h.column.getIsSorted()
              return (<th key={h.id} scope="col" aria-sort={dir === 'asc' ? 'ascending' : dir === 'desc' ? 'descending' : undefined} className="whitespace-nowrap px-3 py-2 font-medium">
                {h.column.getCanSort() ? <button type="button" className="inline-flex items-center gap-1 hover:text-fg" onClick={h.column.getToggleSortingHandler()}>{flexRender(h.column.columnDef.header, h.getContext())}{dir === 'asc' ? <ArrowUp className="h-3 w-3" aria-hidden /> : dir === 'desc' ? <ArrowDown className="h-3 w-3" aria-hidden /> : null}</button> : flexRender(h.column.columnDef.header, h.getContext())}
              </th>)
            })}</tr>))}
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} tabIndex={onRowClick ? 0 : undefined} onClick={() => onRowClick?.(r.original)} onKeyDown={(e) => e.key === 'Enter' && onRowClick?.(r.original)} className={cn('border-b last:border-0', onRowClick && 'cursor-pointer hover:bg-elevated/60')}>
                {r.getVisibleCells().map((c) => <td key={c.id} className="px-3 py-2.5 align-middle">{flexRender(c.column.columnDef.cell, c.getContext())}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
        {rows.length === 0 && <div className="p-4"><EmptyState title={emptyTitle} description={filter ? 'Try adjusting your search or filters.' : undefined} /></div>}
      </div>
      <div className="flex items-center justify-between text-xs text-muted">
        <span>{t.getFilteredRowModel().rows.length} row{t.getFilteredRowModel().rows.length === 1 ? '' : 's'}</span>
        <div className="flex items-center gap-2">
          <Button size="icon" variant="ghost" aria-label="Previous page" disabled={!t.getCanPreviousPage()} onClick={() => t.previousPage()}><ChevronLeft className="h-4 w-4" /></Button>
          <span>Page {t.getState().pagination.pageIndex + 1} of {Math.max(1, t.getPageCount())}</span>
          <Button size="icon" variant="ghost" aria-label="Next page" disabled={!t.getCanNextPage()} onClick={() => t.nextPage()}><ChevronRight className="h-4 w-4" /></Button>
        </div>
      </div>
    </div>
  )
}
