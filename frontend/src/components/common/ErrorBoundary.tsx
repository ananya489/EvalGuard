import { Component, type ErrorInfo, type ReactNode } from 'react'
import { ErrorState } from './states'
export class ErrorBoundary extends Component<{ children: ReactNode }, { error?: Error }> {
  state: { error?: Error } = {}
  static getDerivedStateFromError(error: Error) { return { error } }
  componentDidCatch(error: Error, info: ErrorInfo) { console.error('UI error', error, info.componentStack) }
  render() { return this.state.error ? <div className="p-6"><ErrorState message={this.state.error.message} onRetry={() => this.setState({ error: undefined })} /></div> : this.props.children }
}
