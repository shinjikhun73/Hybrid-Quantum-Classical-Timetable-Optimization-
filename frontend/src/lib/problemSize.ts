import type { ProblemConfiguration } from '@/types'

/** Data qubits the quantum endpoints accept; above this the backend answers HTTP 422. */
export const MAX_DATA_QUBITS = 16

/** Qubits that encode one course's time slot. Mirrors `bits_per_course` in the backend encoder. */
export const bitsPerCourse = (cfg: ProblemConfiguration) =>
  Math.max(1, Math.ceil(Math.log2(Math.max(2, cfg.timeSlots.length))))

/** Search space = (#slots)^(#courses): every course may take any slot. */
export const searchSpaceSize = (cfg: ProblemConfiguration) =>
  Math.pow(cfg.timeSlots.length, cfg.courses.length)

/** Data qubits for the whole problem: one block of `bitsPerCourse` qubits per course. */
export const qubitsNeeded = (cfg: ProblemConfiguration) => cfg.courses.length * bitsPerCourse(cfg)
