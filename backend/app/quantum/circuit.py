
from qiskit import QuantumCircuit


def create_diffusion_operator(num_qubits: int) -> QuantumCircuit:
    """Create Grover's reflection about the uniform superposition."""
    if num_qubits < 1:
        raise ValueError("num_qubits must be at least 1")

    diffuser = QuantumCircuit(num_qubits, name="diffusion")
    if num_qubits == 1:
        diffuser.h(0)
        diffuser.z(0)
        diffuser.h(0)
        return diffuser

    diffuser.h(range(num_qubits))
    diffuser.x(range(num_qubits))
    diffuser.h(num_qubits - 1)
    diffuser.mcx(list(range(num_qubits - 1)), num_qubits - 1)
    diffuser.h(num_qubits - 1)
    diffuser.x(range(num_qubits))
    diffuser.h(range(num_qubits))

    return diffuser