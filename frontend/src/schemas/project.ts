import { z } from 'zod'
export const projectSchema = z.object({
  name: z.string().trim().min(2, 'Name must be at least 2 characters').max(80, 'Name must be 80 characters or fewer'),
  description: z.string().trim().max(300, 'Description must be 300 characters or fewer'),
  status: z.enum(['active', 'archived']),
})
export type ProjectForm = z.infer<typeof projectSchema>
