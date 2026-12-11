import { Component, type ReactNode } from 'react'
import { ErrorPage } from '@/features/errors/pages/ErrorPage'

interface AppErrorBoundaryProps {
  children: ReactNode
}

export class AppErrorBoundary extends Component<AppErrorBoundaryProps, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    return this.state.failed ? <ErrorPage kind="unexpected" /> : this.props.children
  }
}
