import { z } from 'zod'
export const detailsSchema = z.object({ name: z.string().trim().min(3, 'Name must be at least 3 characters').max(100), projectId: z.string().min(1, 'Select a project'), description: z.string().max(500).optional() })
export const settingsSchema = z.object({
  concurrency: z.number().int().min(1, 'Min 1').max(32, 'Max 32'), maxRetries: z.number().int().min(0).max(5, 'Max 5'),
  timeoutSec: z.number().int().min(1).max(600, 'Max 600'), budgetUsd: z.number().positive('Must be positive').optional(),
})
