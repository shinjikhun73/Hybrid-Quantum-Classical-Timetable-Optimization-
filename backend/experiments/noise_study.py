"""Noise study on the 8-qubit seed Grover circuit: success vs CX error and readout error, with readout mitigation.
Run: python -m backend.experiments.noise_study   (about 25 minutes; noisy runs simulate every gate per shot)
"""
import time, itertools
import numpy as np
from qiskit import transpile
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, depolarizing_error, ReadoutError
from qiskit.quantum_info import hellinger_fidelity
from backend.app.services.configuration import load_configuration
from backend.app.engine.encoder import decode
from backend.app.engine.allocate import allocate_rooms
from backend.app.engine.validator import validate
from backend.app.quantum.grover import build_grover_circuit

cfg = load_configuration("seed"); n = 8; N = 1 << n
marked = set()
for s in range(N):
    b = format(s, f"0{n}b"); sl = decode(cfg, b)
    if sl is None: continue
    a = allocate_rooms(cfg, sl)
    if a and validate(cfg, a).valid: marked.add(b)
M = len(marked); SHOTS = 4000
print(f"N={N} M={M} random-guess baseline={M/N:.4f}")

def noise_model(p2, ro):
    nm = NoiseModel()
    if p2:
        nm.add_all_qubit_quantum_error(depolarizing_error(p2/10, 1), ["sx", "x", "rz"])
        nm.add_all_qubit_quantum_error(depolarizing_error(p2, 2), ["cx"])
    if ro:
        nm.add_all_qubit_readout_error(ReadoutError([[1-ro, ro], [ro, 1-ro]]))
    return nm

def run(k, p2, ro, seed=7):
    qc = transpile(build_grover_circuit(n, marked, k), basis_gates=["cx", "rz", "sx", "x"], optimization_level=1)
    sim = AerSimulator(method="statevector", noise_model=noise_model(p2, ro), seed_simulator=seed)
    return sim.run(qc, shots=SHOTS).result().get_counts()

def success(c): return sum(v for b, v in c.items() if b in marked) / SHOTS

def mitigate_readout(counts, ro):
    """Tensored readout mitigation: invert the same 2x2 confusion matrix on every qubit."""
    inv = np.linalg.inv(np.array([[1-ro, ro], [ro, 1-ro]]))
    vec = np.zeros(N)
    for b, v in counts.items(): vec[int(b, 2)] = v / SHOTS
    t = vec.reshape([2]*n)
    for ax in range(n): t = np.moveaxis(np.tensordot(inv, t, axes=([1], [ax])), 0, ax)
    q = np.clip(t.reshape(N), 0, None); q /= q.sum()
    return sum(q[int(b, 2)] for b in marked)

if __name__ == "__main__":
    ideal = {k: run(k, 0, 0) for k in (1, 2)}
    for k in (1, 2):
        print(f"ideal k={k}: success={success(ideal[k]):.3f}")
    print("\np2(cx)   ro    k  success  vs_baseline  hellinger_vs_ideal  ro_mitigated")
    for p2, ro in [(1e-5, 0), (1e-4, 0), (1e-3, 0), (0, 0.02), (1e-5, 0.02)]:
        for k in (1, 2):
            t = time.time(); c = run(k, p2, ro)
            s = success(c); h = hellinger_fidelity(c, ideal[k])
            mit = f"{mitigate_readout(c, ro):.3f}" if ro else "-"
            print(f"{p2:<8g} {ro:<5g} {k}  {s:.3f}    x{s/(M/N):5.2f}       {h:.3f}              {mit}   ({time.time()-t:.0f}s)", flush=True)
