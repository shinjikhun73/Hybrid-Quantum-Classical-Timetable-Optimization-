import { useQuery } from '@tanstack/react-query'
import { getExperiments } from '@/services/schedulingService'
import { useExperimentStore } from '@/stores/experimentStore'
import type { Experiment } from '@/types'

/** Experiments recorded in this browser first, followed by backend history. */
export function useAllExperiments() {
  const recorded = useExperimentStore((s) => s.experiments)
  const { data = [], isLoading, isError } = useQuery({ queryKey: ['experiments'], queryFn: getExperiments })
  const experiments: Experiment[] = [...recorded, ...data]
  return { experiments, isLoading, isError }
}
