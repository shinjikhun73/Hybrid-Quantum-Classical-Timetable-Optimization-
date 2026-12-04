import type { ProblemConfiguration } from '@/types'
import { bitsPerCourse } from '@/lib/problemSize'

export type CircuitStep = 'h' | 'oracle' | 'diffusion' | 'repeat' | 'measure'

const ROW = 38, TOP = 44, LEFT = 120

/** Schematic of the Grover circuit structure derived from the configuration (not an exported Qiskit circuit). */
export default function CircuitDiagram({ config, qubits, iterations, active }: { config: ProblemConfiguration; qubits: number; iterations: number; active: CircuitStep | null }) {
  const b = bitsPerCourse(config)
  type Row = { kind: 'q'; i: number } | { kind: 'gap' }
  let rows: Row[] = Array.from({ length: qubits }, (_, i) => ({ kind: 'q', i }))
  if (qubits > 8) rows = [0, 1, 2, 3].map((i) => ({ kind: 'q', i }) as Row).concat([{ kind: 'gap' }], [qubits - 2, qubits - 1].map((i) => ({ kind: 'q', i }) as Row))
  const y = (r: number) => TOP + r * ROW
  const height = TOP + rows.length * ROW + 44
  const hasLoop = iterations > 0
  const xH = LEFT + 20
  const xLoop = xH + 60
  const xOracle = xLoop + 16, xDiff = xOracle + 96
  const xLoopEnd = xDiff + 110
  const xMeasure = (hasLoop ? xLoopEnd : xH + 60) + 30
  const width = xMeasure + 70
  const dim = (s: CircuitStep) => (active && active !== s ? 0.3 : 1)
  const bodyTop = y(0) - 20, bodyH = (rows.length - 1) * ROW + 40
  const label = (i: number) => {
    const c = config.courses[Math.floor(i / b)]
    return `q${i}${c ? ` · ${c.id}[${b - 1 - (i % b)}]` : ''}`
  }
  return (
    <div className="overflow-x-auto">
      <svg viewBox={`0 0 ${width} ${height}`} className="h-auto w-full min-w-[560px]" role="img" aria-label={`Grover circuit on ${qubits} qubits with ${iterations} iterations`}>
        {rows.map((r, ri) => r.kind === 'gap' ? (
          <text key="gap" x={LEFT - 14} y={y(ri) + 6} textAnchor="end" fontSize="16" fill="#64748B">⋮</text>
        ) : (
          <g key={r.i}>
            <text x={LEFT - 14} y={y(ri) + 4} textAnchor="end" fontSize="11" fill="#172033" fontFamily="ui-monospace, monospace">{label(r.i)}</text>
            <text x={LEFT - 100} y={y(ri) + 4} fontSize="10" fill="#64748B" fontFamily="ui-monospace, monospace">|0⟩</text>
            <line x1={LEFT - 8} x2={width - 16} y1={y(ri)} y2={y(ri)} stroke="#C9D3E6" />
          </g>
        ))}
        {/* Hadamards */}
        <g opacity={dim('h')}>
          {rows.map((r, ri) => r.kind === 'q' && (
            <g key={r.i}><rect x={xH} y={y(ri) - 14} width="28" height="28" rx="5" fill="#315FE8" /><text x={xH + 14} y={y(ri) + 5} textAnchor="middle" fontSize="13" fontWeight="600" fill="#fff">H</text></g>
          ))}
          <text x={xH + 14} y={TOP - 28} textAnchor="middle" fontSize="10" fill="#64748B">Superposition</text>
        </g>
        {hasLoop ? (
          <>
            <g opacity={dim('repeat')}>
              <rect x={xLoop} y={bodyTop} width={xLoopEnd - xLoop} height={bodyH} rx="8" fill="none" stroke="#8065E8" strokeDasharray="5 4" />
              <text x={xLoop + 8} y={bodyTop - 6} fontSize="11" fontWeight="600" fill="#8065E8">Grover iteration × {iterations}</text>
            </g>
            <g opacity={dim('oracle')}>
              <rect x={xOracle} y={bodyTop + 10} width="80" height={bodyH - 20} rx="6" fill="#8065E8" />
              <text x={xOracle + 40} y={bodyTop + bodyH / 2 - 4} textAnchor="middle" fontSize="12" fontWeight="600" fill="#fff">Oracle</text>
              <text x={xOracle + 40} y={bodyTop + bodyH / 2 + 12} textAnchor="middle" fontSize="10" fill="#E5DEFC">U_f</text>
            </g>
            <g opacity={dim('diffusion')}>
              <rect x={xDiff} y={bodyTop + 10} width="94" height={bodyH - 20} rx="6" fill="#2F9BCF" />
              <text x={xDiff + 47} y={bodyTop + bodyH / 2 - 4} textAnchor="middle" fontSize="12" fontWeight="600" fill="#fff">Diffusion</text>
              <text x={xDiff + 47} y={bodyTop + bodyH / 2 + 12} textAnchor="middle" fontSize="10" fill="#DDF1FA">2|s⟩⟨s| − I</text>
            </g>
          </>
        ) : (
          <text x={xH + 80} y={y(0) - 20} fontSize="11" fill="#64748B">0 iterations: the uniform superposition is measured directly</text>
        )}
        {/* Measurements */}
        <g opacity={dim('measure')}>
          {rows.map((r, ri) => r.kind === 'q' && (
            <g key={r.i}>
              <rect x={xMeasure} y={y(ri) - 14} width="30" height="28" rx="5" fill="#fff" stroke="#172033" />
              <path d={`M ${xMeasure + 6} ${y(ri) + 6} A 9 9 0 0 1 ${xMeasure + 24} ${y(ri) + 6}`} fill="none" stroke="#172033" />
              <line x1={xMeasure + 15} y1={y(ri) + 6} x2={xMeasure + 22} y2={y(ri) - 6} stroke="#172033" />
            </g>
          ))}
          <line x1={xMeasure - 4} x2={width - 16} y1={height - 24} y2={height - 24} stroke="#172033" />
          <line x1={xMeasure - 4} x2={width - 16} y1={height - 20} y2={height - 20} stroke="#172033" />
          <text x={LEFT - 14} y={height - 19} textAnchor="end" fontSize="11" fill="#172033" fontFamily="ui-monospace, monospace">c[{qubits}]</text>
        </g>
      </svg>
    </div>
  )
}
