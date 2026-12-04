import { useQuery } from '@tanstack/react-query'
import { apiErrorMessage, validateSchedule } from '@/services/schedulingService'
import type { ProblemConfiguration, ScheduleAssignment, Timetable } from '@/types'

/** One assignment per course. The lecturer and the fixed room come from the course itself. */
function assignmentsFor(cfg: ProblemConfiguration, slotIds: string[]): ScheduleAssignment[] {
  return cfg.courses.map((course, i) => ({
    courseId: course.id,
    lecturerId: course.lecturerId,
    classroomId: course.classroomId ?? null,
    slotId: slotIds[i],
  }))
}

/**
 * Validates one course->slot pick through POST /api/scheduling/validate, so the five hard
 * constraints are checked by the backend validator and never re-implemented here.
 * Pass `slotIds = null` (for example when a bitstring decodes to no slot) to skip the request.
 */
export function useValidatedTimetable(cfg: ProblemConfiguration, slotIds: string[] | null, id: string) {
  const enabled = slotIds !== null && slotIds.length === cfg.courses.length && cfg.courses.length > 0
  const query = useQuery({
    queryKey: ['validate', JSON.stringify(cfg), slotIds],
    queryFn: () => validateSchedule(cfg, assignmentsFor(cfg, slotIds!)),
    enabled,
    retry: false,
    staleTime: Infinity,
  })
  return {
    timetable: query.data ? ({ ...query.data, id } as Timetable) : null,
    checking: query.isFetching,
    error: query.error ? apiErrorMessage(query.error, 'The backend could not validate this assignment.') : null,
  }
}
