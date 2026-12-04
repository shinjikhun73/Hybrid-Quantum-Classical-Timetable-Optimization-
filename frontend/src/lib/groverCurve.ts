/**
 * Textbook Grover success probability after `k` iterations with `marked` of `total` states
 * marked. Used only to draw the reference curve next to the measured histogram; the real
 * success probability of a run always comes from the backend.
 */
export const theoreticalSuccess = (marked: number, total: number, k: number) =>
  marked === 0 ? 0 : Math.sin((2 * k + 1) * Math.asin(Math.sqrt(marked / total))) ** 2
