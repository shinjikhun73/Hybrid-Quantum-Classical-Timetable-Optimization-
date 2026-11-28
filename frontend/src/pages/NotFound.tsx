import { Link } from 'react-router-dom'
import { Compass } from 'lucide-react'
import { Card } from '@/components/shared/Card'
import EmptyState from '@/components/shared/EmptyState'

export default function NotFound() {
  return (
    <Card className="mx-auto mt-6 max-w-xl">
      <EmptyState icon={Compass} title="Page not found" text="This address does not match any page in Quantum Scheduler." />
      <div className="pb-8 text-center"><Link to="/" className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-[#2850cc]">Back to Dashboard</Link></div>
    </Card>
  )
}
