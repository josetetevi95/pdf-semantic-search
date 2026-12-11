import { CircleAlert, FileSearch } from 'lucide-react'
import type { ReactNode } from 'react'

export type StatusMessageVariant = 'info' | 'empty' | 'error'

export interface StatusMessageProps {
  variant: StatusMessageVariant
  title: string
  message: string
  action?: ReactNode
}

export function StatusMessage({ variant, title, message, action }: StatusMessageProps) {
  const Icon = variant === 'error' ? CircleAlert : FileSearch

  return (
    <div className={`status-card status-${variant}`}>
      <Icon aria-hidden="true" className="size-6 shrink-0" />
      <div>
        <div role={variant === 'error' ? 'alert' : undefined}>
          <h2>{title}</h2>
          <p>{message}</p>
        </div>
        {action}
      </div>
    </div>
  )
}
