import { cva, type VariantProps } from 'class-variance-authority'
import { forwardRef, type ButtonHTMLAttributes } from 'react'
import { cn } from '@/lib/cn'
const v = cva('inline-flex shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-md text-sm font-medium transition-colors disabled:pointer-events-none disabled:opacity-50', {
  variants: {
    variant: { primary: 'bg-primary text-primary-fg hover:opacity-90', outline: 'border bg-surface hover:bg-elevated', ghost: 'hover:bg-elevated', danger: 'bg-danger text-white hover:opacity-90' },
    size: { sm: 'h-8 px-2.5', md: 'h-9 px-3.5', icon: 'h-8 w-8' },
  },
  defaultVariants: { variant: 'outline', size: 'md' },
})
export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof v> {}
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(({ className, variant, size, type = 'button', ...p }, ref) => (
  <button ref={ref} type={type} className={cn(v({ variant, size }), className)} {...p} />
))
Button.displayName = 'Button'
