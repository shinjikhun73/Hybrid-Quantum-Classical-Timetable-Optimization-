import { Component, type ReactNode } from 'react'
import { TriangleAlert } from 'lucide-react'
import Button from './Button'
import { Card } from './Card'

export default class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null }
  static getDerivedStateFromError(error: Error) { return { error } }
  render() {
    if (!this.state.error) return this.props.children
    return (
      <Card className="mx-auto mt-10 max-w-lg p-8 text-center">
        <div className="mx-auto mb-3 grid size-12 place-items-center rounded-full bg-[#FDECEC] text-danger"><TriangleAlert className="size-6" /></div>
        <h2 className="text-base font-semibold">Something went wrong on this page</h2>
        <p className="mt-1 text-sm text-muted">{this.state.error.message}</p>
        <Button variant="primary" className="mt-4" onClick={() => this.setState({ error: null })}>Try again</Button>
      </Card>
    )
  }
}
