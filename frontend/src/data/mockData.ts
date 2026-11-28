import type { Experiment, ProblemConfiguration } from '@/types'
import { countValidSchedules } from '@/lib/scheduling'

/** Demonstration dataset — not confirmed final project data. */
export const sampleConfiguration: ProblemConfiguration = {
  timeSlots: [
    { id: 'S1', label: 'Slot 1', day: 'Monday', start: '08:00', end: '10:00' },
    { id: 'S2', label: 'Slot 2', day: 'Monday', start: '10:00', end: '12:00' },
    { id: 'S3', label: 'Slot 3', day: 'Monday', start: '13:00', end: '15:00' },
    { id: 'S4', label: 'Slot 4', day: 'Monday', start: '15:00', end: '17:00' },
  ],
  lecturers: [
    { id: 'L01', name: 'Lecturer L01', availableSlots: ['S1', 'S2', 'S3', 'S4'] },
    { id: 'L02', name: 'Lecturer L02', availableSlots: ['S1', 'S2', 'S3', 'S4'] },
    { id: 'L03', name: 'Lecturer L03', availableSlots: ['S1', 'S2', 'S3', 'S4'] },
  ],
  classrooms: [
    { id: 'R01', name: 'Room R01', capacity: 40, availableSlots: ['S1', 'S2', 'S3', 'S4'] },
    { id: 'R02', name: 'Room R02', capacity: 30, availableSlots: ['S1', 'S2', 'S3', 'S4'] },
  ],
  courses: [
    { id: 'C01', name: 'Mathematics', lecturerId: 'L01', duration: 2, availableSlots: ['S1', 'S2', 'S3', 'S4'] },
    { id: 'C02', name: 'Physics', lecturerId: 'L02', duration: 2, availableSlots: ['S1', 'S2', 'S3', 'S4'] },
    { id: 'C03', name: 'Programming', lecturerId: 'L03', duration: 2, availableSlots: ['S1', 'S2', 'S3', 'S4'] },
    { id: 'C04', name: 'Database', lecturerId: 'L01', duration: 2, availableSlots: ['S1', 'S2', 'S3', 'S4'] },
  ],
  constraints: [
    { id: 'lecturer_conflict', label: 'Lecturer conflict', description: 'A lecturer cannot teach two courses in the same slot.', enabled: true },
    { id: 'classroom_conflict', label: 'Classroom conflict', description: 'A classroom cannot host two courses in the same slot.', enabled: true },
    { id: 'one_slot_per_course', label: 'Exactly one slot per course', description: 'Every course is assigned to exactly one time slot.', enabled: true },
    { id: 'lecturer_availability', label: 'Lecturer availability', description: 'Courses only run in slots their lecturer is available.', enabled: true },
  ],
}

const VALID = countValidSchedules(sampleConfiguration)

/** Illustrative history for UI demonstration only. Not produced by any solver run. */
export const demoExperiments: Experiment[] = [
  {
    id: 'DEMO-003', createdAt: '2025-01-14T10:42:00Z', origin: 'demo', label: 'Grover, 12 iterations', courses: 4, slots: 4, searchSpace: 256,
    results: [
      { algorithm: 'brute-force', validSchedules: VALID, executionMs: 4.1, effort: 256, effortUnit: 'candidate evaluations' },
      { algorithm: 'backtracking', validSchedules: VALID, executionMs: 1.2, effort: 61, effortUnit: 'search nodes' },
      { algorithm: 'grover', validSchedules: VALID, executionMs: 38.5, effort: 12, effortUnit: 'oracle queries', iterations: 12, successProbability: 0.91 },
    ],
  },
  {
    id: 'DEMO-002', createdAt: '2025-01-13T15:10:00Z', origin: 'demo', label: 'Grover, 6 iterations', courses: 4, slots: 4, searchSpace: 256,
    results: [
      { algorithm: 'brute-force', validSchedules: VALID, executionMs: 3.8, effort: 256, effortUnit: 'candidate evaluations' },
      { algorithm: 'backtracking', validSchedules: VALID, executionMs: 1.1, effort: 61, effortUnit: 'search nodes' },
      { algorithm: 'grover', validSchedules: VALID, executionMs: 22.4, effort: 6, effortUnit: 'oracle queries', iterations: 6, successProbability: 0.52 },
    ],
  },
  {
    id: 'DEMO-001', createdAt: '2025-01-12T09:05:00Z', origin: 'demo', label: 'Baseline comparison', courses: 4, slots: 4, searchSpace: 256,
    results: [
      { algorithm: 'brute-force', validSchedules: VALID, executionMs: 4.4, effort: 256, effortUnit: 'candidate evaluations' },
      { algorithm: 'backtracking', validSchedules: VALID, executionMs: 1.4, effort: 61, effortUnit: 'search nodes' },
      { algorithm: 'grover', validSchedules: VALID, executionMs: 30.0, effort: 8, effortUnit: 'oracle queries', iterations: 8, successProbability: 0.78 },
    ],
  },
]
