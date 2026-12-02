"""Transpiled size of the Grover circuits (depth, CX count). Run: python -m backend.experiments.circuit_stats seed unitime"""
import time, sys
from qiskit import transpile
from backend.app.services.configuration import load_configuration
from backend.app.algorithms.grover import simulate_grover
from backend.app.quantum.grover import build_grover_circuit
for ds in sys.argv[1:]:
    cfg = load_configuration(ds)
    r = simulate_grover(cfg, 64, None, "aer_simulator")
    marked = {t.bitstring for t in r.timetables} 
    # rebuild marked set fully
    from backend.app.engine.encoder import decode
    from backend.app.engine.allocate import allocate_rooms
    from backend.app.engine.validator import validate
    n = r.result.qubits; marked=set()
    for s in range(1<<n):
        b=format(s,f"0{n}b"); sl=decode(cfg,b)
        if sl is None: continue
        a=allocate_rooms(cfg,sl)
        if a and validate(cfg,a).valid: marked.add(b)
    for k in (1, r.result.iterations):
        qc = build_grover_circuit(n, marked, k)
        t=time.time()
        tq = transpile(qc, basis_gates=["cx","rz","sx","x"], optimization_level=1)
        ops = tq.count_ops()
        print(f"{ds}: n={n} M={len(marked)} iterations={k} logical_ops={dict(qc.decompose(reps=0).count_ops())} -> transpiled depth={tq.depth()} cx={ops.get('cx',0)} total={sum(ops.values())} ({time.time()-t:.1f}s)", flush=True)
