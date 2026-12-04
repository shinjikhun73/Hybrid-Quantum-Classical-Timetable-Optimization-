import { useQuery } from '@tanstack/react-query'
import { apiErrorMessage, runBruteForce } from '@/services/schedulingService'
import type { ProblemConfiguration } from '@/types'

/**
 * How many timetables satisfy every enabled constraint, counted by the backend's brute-force
 * solver. It enumerates the whole search space, so it runs only when `count()` is called, and
 * the backend answers HTTP 422 above 2^20 timetables. The result is cached per configuration,
 * which is why both the dashboard and the configuration summary share one request.
 */
export function useValidScheduleCount(cfg: ProblemConfiguration) {
  const query = useQuery({
    queryKey: ['valid-schedule-count', JSON.stringify(cfg)],
    queryFn: () => runBruteForce(cfg),
    enabled: false,
    retry: false,
    staleTime: Infinity,
  })
  return {
    value: query.data?.validSchedules ?? null,
    running: query.isFetching,
    error: query.error ? apiErrorMessage(query.error, 'The backend could not count the valid schedules.') : null,
    count: () => { void query.refetch() },
  }
}
