export type SlotId = string

export interface Course {
  id: string
  name: string
  lecturerId: string
  /** Fixed room for this course; when absent the course may use any free room. */
  classroomId?: string | null
  duration: number
  availableSlots: SlotId[]
  timePrefs?: Record<SlotId, number>
  roomPref?: number
}
export interface Lecturer {
  id: string
  name: string
  availableSlots: SlotId[]
}
export interface Classroom {
  id: string
  name: string
  capacity?: number
  availableSlots: SlotId[]
}
export interface TimeSlot {
  id: SlotId
  label: string
  day: string
  start: string
  end: string
}
export type ConstraintType =
  | 'lecturer_conflict'
  | 'classroom_conflict'
  | 'one_slot_per_course'
  | 'lecturer_availability'
  | 'student_conflict'
export interface SchedulingConstraint {
  id: ConstraintType
  label: string
  description: string
  enabled: boolean
}
export interface ProblemConfiguration {
  courses: Course[]
  lecturers: Lecturer[]
  classrooms: Classroom[]
  timeSlots: TimeSlot[]
  constraints: SchedulingConstraint[]
  /** Courses attended by the same students: no two may share a slot (student_conflict). */
  studentGroups?: StudentGroup[]
}
export interface StudentGroup {
  id: string
  label: string
  courseIds: string[]
}
export interface ScheduleAssignment {
  courseId: string
  /** Absent means "take it from the course"; the backend validator fills both in. */
  lecturerId?: string | null
  classroomId?: string | null
  slotId: SlotId
}
export interface Timetable {
  id: string
  assignments: ScheduleAssignment[]
  valid: boolean
  conflicts: string[]
  conflictCourses?: string[]
  bitstring?: string
  /** Measurement count when the schedule came from a Grover measurement. */
  count?: number
}

export type AlgorithmKey = 'brute-force' | 'backtracking' | 'branch-and-bound' | 'grover' | 'gas' | 'qaoa'
export type DataOrigin = 'backend'

export interface AlgorithmResult {
  algorithm: AlgorithmKey
  validSchedules: number
  executionMs: number
  /** Unit differs per algorithm: candidate evaluations, search nodes, oracle queries, or circuit runs. */
  effort: number
  effortUnit: 'candidate evaluations' | 'search nodes' | 'oracle queries' | 'circuit runs'
  successProbability?: number
  iterations?: number
  /** Classical solvers: effort spent before the first valid schedule was found. */
  firstValidEffort?: number | null
  bestCost?: number | null
  optimal?: boolean | null
  bestBitstring?: string | null
  penalty?: number | null
}
export interface MeasurementResult {
  bitstring: string
  count: number
  probability: number
  valid: boolean
}
export interface QuantumResult extends AlgorithmResult {
  qubits: number
  shots: number
  simulator: string
  measurements: MeasurementResult[]
  markedStates?: number
  totalStates?: number
  optimalIterations?: number
  measuredSuccessRate?: number
  /** Circuit text exported by the backend (e.g. Qiskit drawing), when available. */
  circuitText?: string
  /** M / N: chance that one random timetable is valid (the baseline). */
  randomGuessProbability?: number
  /** CX gates after compiling to the CX + single-qubit basis real devices use. */
  cxCount?: number
  /** Circuit depth after compiling (close estimate). */
  circuitDepth?: number
  /** Present only for runs on the noisy simulator. */
  noise?: NoiseReport | null
}
export interface GasRoundResult {
  round: number
  threshold: number
  iterations: number
  bitstring: string
  cost: number
  improved: boolean
  oracleCalls: number
}
export interface GasResult extends AlgorithmResult {
  algorithm: 'gas'
  dataQubits: number
  costQubits: number
  circuitRuns: number
  rounds: GasRoundResult[]
}
export interface QaoaResult extends AlgorithmResult {
  algorithm: 'qaoa'
  layers: number
  qubits: number
  gammas: number[]
  betas: number[]
  expectedCost: number
  validRate: number
  shotsPerRun: number
  finalShots: number
}
export interface AlgorithmRunResponse {
  result: AlgorithmResult | QuantumResult | GasResult | QaoaResult
  timetables: Timetable[]
}
export interface GasRunResponse {
  result: GasResult
  timetables: Timetable[]
}
export interface QaoaRunResponse {
  result: QaoaResult
  timetables: Timetable[]
}
export interface NoiseReport {
  cxError: number
  readoutError: number
  idealSuccess: number
  noisySuccess: number
  mitigatedSuccess: number | null
  /** 1 = noise changed nothing, 0 = no better than random guessing. */
  advantageRetention: number | null
  hellingerFidelity: number
}
export type RunSource = 'backend'
export interface GeneratorRun {
  algorithm: AlgorithmKey
  result: AlgorithmResult | QuantumResult | GasResult | QaoaResult
  timetables: Timetable[]
  /** Total valid schedules found, which may exceed the stored list. */
  totalValid: number
  source: RunSource
  configSig: string
  finishedAt: string
  notes: string[]
}
export interface Experiment {
  id: string
  createdAt: string
  origin: DataOrigin
  label: string
  courses: number
  slots: number
  searchSpace: number
  results: AlgorithmResult[]
}
export interface HealthStatus {
  status: 'ok' | 'down'
  mode: 'backend'
}
