import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { Button } from '@/components/ui/button'
import { Modal } from '@/components/ui/dialog'
import { Field, Input, Select, Textarea } from '@/components/ui/form'
import { projectSchema, type ProjectForm } from '@/schemas/project'
import type { Project } from '@/types'
export function ProjectFormDialog({ open, onOpenChange, project, onSubmit }: { open: boolean; onOpenChange: (o: boolean) => void; project?: Project; onSubmit: (v: ProjectForm) => void }) {
  const f = useForm<ProjectForm>({ resolver: zodResolver(projectSchema), defaultValues: { name: '', description: '', status: 'active' } })
  useEffect(() => { if (open) f.reset(project ? { name: project.name, description: project.description, status: project.status } : { name: '', description: '', status: 'active' }) }, [open, project, f])
  const e = f.formState.errors
  return (
    <Modal open={open} onOpenChange={onOpenChange} title={project ? 'Edit project' : 'Create project'} footer={<><Button onClick={() => onOpenChange(false)}>Cancel</Button><Button variant="primary" onClick={f.handleSubmit((v) => { onSubmit(v); onOpenChange(false) })}>{project ? 'Save changes' : 'Create project'}</Button></>}>
      <form className="space-y-4" onSubmit={(ev) => ev.preventDefault()}>
        <Field label="Name" htmlFor="p-name" error={e.name?.message}><Input id="p-name" {...f.register('name')} /></Field>
        <Field label="Description" htmlFor="p-desc" error={e.description?.message}><Textarea id="p-desc" {...f.register('description')} /></Field>
        <Field label="Status" htmlFor="p-status"><Select id="p-status" {...f.register('status')}><option value="active">Active</option><option value="archived">Archived</option></Select></Field>
      </form>
    </Modal>
  )
}
