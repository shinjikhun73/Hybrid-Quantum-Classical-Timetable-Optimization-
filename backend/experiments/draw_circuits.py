"""Render the Grover circuit figures in docs/figures (needs pylatexenc). Run: python -m backend.experiments.draw_circuits"""
import matplotlib; matplotlib.use("Agg")
from pathlib import Path
from qiskit import QuantumCircuit
from backend.app.services.configuration import load_configuration
from backend.app.engine.encoder import decode
from backend.app.engine.allocate import allocate_rooms
from backend.app.engine.validator import validate
from backend.app.quantum.oracle import create_phase_oracle
from backend.app.quantum.circuit import create_diffusion_operator
out = Path("docs/figures"); out.mkdir(parents=True, exist_ok=True)

def marked_for(ds):
    cfg = load_configuration(ds); n = len(cfg.courses) * 2; m = set()
    for s in range(1 << n):
        b = format(s, f"0{n}b"); sl = decode(cfg, b)
        if sl is None: continue
        a = allocate_rooms(cfg, sl)
        if a and validate(cfg, a).valid: m.add(b)
    return n, sorted(m)

def block(n, marked, k, name, title):
    qc = QuantumCircuit(n, n)
    qc.h(range(n)); qc.barrier()
    o = create_phase_oracle(n, marked).to_gate(label=f"Oracle\n({len(marked)} marked)")
    d = create_diffusion_operator(n).to_gate(label="Diffuser")
    for _ in range(k):
        qc.append(o, range(n)); qc.append(d, range(n)); qc.barrier()
    qc.measure(range(n), range(n))
    fig = qc.draw("mpl", fold=-1, style="bw"); fig.suptitle(title, fontsize=13); fig.savefig(out / name, dpi=150, bbox_inches="tight")
    print("wrote", name)



def main() -> None:
    n8, m8 = marked_for("seed")
    block(n8, m8, 2, "grover_seed_8q.png", "Grover circuit, seed dataset: 8 qubits, 24 marked states, 2 iterations")
    n16, m16 = marked_for("unitime")
    block(n16, m16, 1, "grover_unitime_16q_one_iteration.png", "Grover circuit, UniTime dataset: 16 qubits, 288 marked states (one of 11 iterations shown)")

    d = create_diffusion_operator(n8); fig = d.draw("mpl", style="bw"); fig.suptitle("Diffuser (8 qubits): reflection about the uniform superposition", fontsize=12); fig.savefig(out / "diffuser_8q.png", dpi=150, bbox_inches="tight"); print("wrote diffuser")
    one = m8[0]
    o = create_phase_oracle(n8, {one}); fig = o.draw("mpl", style="bw"); fig.suptitle(f"Oracle term for one valid timetable |{one}>: X gates, multi-controlled Z, X gates", fontsize=12); fig.savefig(out / "oracle_one_state_8q.png", dpi=150, bbox_inches="tight"); print("wrote oracle", one)

    full = create_phase_oracle(n8, set(m8))
    fig = full.draw("mpl", style="bw", fold=60)
    fig.suptitle(f"Complete oracle, seed dataset: one X / multi-controlled-Z / X block per valid timetable ({len(m8)} blocks)", fontsize=12)
    fig.savefig(out / "oracle_full_seed_8q.png", dpi=110, bbox_inches="tight"); print("wrote full oracle")


if __name__ == "__main__":
    main()
