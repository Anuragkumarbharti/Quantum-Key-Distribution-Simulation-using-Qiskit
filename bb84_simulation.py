"""
BB84 Quantum Key Distribution Protocol — Simulation with Qiskit
================================================================
Simulates the full BB84 protocol:
  1. Alice prepares qubits in random bases with random bit values.
  2. (Optional) Eve performs an intercept-resend attack.
  3. Bob measures each qubit in a randomly chosen basis.
  4. Alice & Bob sift keys by discarding mismatched-basis rounds.
  5. QBER is evaluated on a sacrificed subset to detect eavesdropping.

Two scenarios are compared:
  • No eavesdropper  → QBER ≈ 0 %
  • With eavesdropper → QBER ≈ 25 %
"""

from __future__ import annotations

import numpy as np
import matplotlib.pyplot as plt

from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def random_bits(n: int, rng: np.random.Generator) -> np.ndarray:
    """Return an array of *n* random bits (0 or 1)."""
    return rng.integers(0, 2, size=n)


def prepare_qubit(bit: int, basis: int) -> QuantumCircuit:
    """Return a 1-qubit circuit encoding *bit* in the given *basis*.

    basis=0  →  Z-basis (rectilinear):  |0⟩ or |1⟩
    basis=1  →  X-basis (diagonal):     |+⟩ or |−⟩
    """
    qc = QuantumCircuit(1, 1)
    if bit == 1:
        qc.x(0)                             # flip to |1⟩
    if basis == 1:
        qc.h(0)                             # rotate into X-basis
    qc.barrier()
    return qc


def measure_qubit(qc: QuantumCircuit, basis: int) -> QuantumCircuit:
    """Append measurement in the chosen *basis* to circuit *qc*."""
    if basis == 1:
        qc.h(0)                             # rotate back from X-basis
    qc.measure(0, 0)
    return qc


def eve_intercept_resend(qc: QuantumCircuit, eve_basis: int) -> QuantumCircuit:
    """Eve measures the qubit and re-prepares it (intercept-resend attack).

    She chooses *eve_basis* randomly; if it differs from Alice's basis the
    qubit state is disturbed, introducing errors that Alice & Bob can detect.
    """
    # --- Eve's measurement ---
    if eve_basis == 1:
        qc.h(0)
    qc.measure(0, 0)

    # --- Eve re-prepares based on her outcome ---
    # Reset qubit to |0⟩ deterministically using the classical bit:
    #   if measurement gave 1 → flip back to |0⟩ then re-encode
    qc.reset(0)
    # Re-encode with Eve's basis (she doesn't know Alice's basis)
    # Because Qiskit reset gives |0⟩, we conditionally apply X if her
    # measurement was 1, then apply H if she used the X-basis.
    with qc.if_test((qc.clbits[0], 1)):    # conditionally set |1⟩
        qc.x(0)
    if eve_basis == 1:
        qc.h(0)                             # rotate back into X-basis
    qc.barrier()
    return qc


# ---------------------------------------------------------------------------
# Core BB84 simulation
# ---------------------------------------------------------------------------

def run_bb84(
    num_qubits: int = 256,
    eavesdrop: bool = False,
    seed: int | None = None,
) -> dict:
    """Simulate one round of the BB84 protocol.

    Parameters
    ----------
    num_qubits : int
        Number of qubits Alice transmits.
    eavesdrop : bool
        If *True*, Eve intercepts every qubit (worst-case attack).
    seed : int | None
        RNG seed for reproducibility.

    Returns
    -------
    dict with keys:
        alice_bits, alice_bases, bob_bases, bob_results,
        sifted_alice, sifted_bob, qber, matching_indices
    """
    rng = np.random.default_rng(seed)
    backend = AerSimulator()

    # --- Step 1: random choices -----------------------------------------
    alice_bits   = random_bits(num_qubits, rng)
    alice_bases  = random_bits(num_qubits, rng)
    bob_bases    = random_bits(num_qubits, rng)
    eve_bases    = random_bits(num_qubits, rng) if eavesdrop else None

    # --- Step 2: prepare → (eavesdrop) → measure -----------------------
    bob_results = np.zeros(num_qubits, dtype=int)

    for i in range(num_qubits):
        qc = prepare_qubit(int(alice_bits[i]), int(alice_bases[i]))

        if eavesdrop:
            qc = eve_intercept_resend(qc, int(eve_bases[i]))

        qc = measure_qubit(qc, int(bob_bases[i]))

        job = backend.run(qc, shots=1, memory=True)
        result = job.result()
        measured_bit = int(result.get_memory()[0])
        bob_results[i] = measured_bit

    # --- Step 3: sifting ------------------------------------------------
    matching_idx = np.where(alice_bases == bob_bases)[0]
    sifted_alice = alice_bits[matching_idx]
    sifted_bob   = bob_results[matching_idx]

    # --- Step 4: QBER estimation ----------------------------------------
    if len(sifted_alice) > 0:
        errors = np.sum(sifted_alice != sifted_bob)
        qber = errors / len(sifted_alice)
    else:
        qber = float("nan")

    return {
        "alice_bits":       alice_bits,
        "alice_bases":      alice_bases,
        "bob_bases":        bob_bases,
        "bob_results":      bob_results,
        "eve_bases":        eve_bases,
        "sifted_alice":     sifted_alice,
        "sifted_bob":       sifted_bob,
        "matching_indices": matching_idx,
        "qber":             qber,
        "eavesdrop":        eavesdrop,
    }


# ---------------------------------------------------------------------------
# QBER-vs-interception-fraction sweep
# ---------------------------------------------------------------------------

def qber_vs_interception(
    num_qubits: int = 512,
    fractions: np.ndarray | None = None,
    trials: int = 5,
    seed: int = 99,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute average QBER for different eavesdropping interception rates.

    *fractions* ∈ [0, 1] controls the probability that Eve intercepts each
    individual qubit (partial intercept-resend attack).

    Returns (fractions, mean_qbers).
    """
    if fractions is None:
        fractions = np.linspace(0, 1, 11)

    rng = np.random.default_rng(seed)
    backend = AerSimulator()
    mean_qbers: list[float] = []

    for frac in fractions:
        trial_qbers: list[float] = []
        for t in range(trials):
            s = int(rng.integers(0, 2**31))
            inner_rng = np.random.default_rng(s)

            alice_bits  = random_bits(num_qubits, inner_rng)
            alice_bases = random_bits(num_qubits, inner_rng)
            bob_bases   = random_bits(num_qubits, inner_rng)
            eve_bases   = random_bits(num_qubits, inner_rng)
            # Decide which qubits Eve intercepts
            intercept_mask = inner_rng.random(num_qubits) < frac

            bob_results = np.zeros(num_qubits, dtype=int)
            for i in range(num_qubits):
                qc = prepare_qubit(int(alice_bits[i]), int(alice_bases[i]))
                if intercept_mask[i]:
                    qc = eve_intercept_resend(qc, int(eve_bases[i]))
                qc = measure_qubit(qc, int(bob_bases[i]))
                job = backend.run(qc, shots=1, memory=True)
                bob_results[i] = int(job.result().get_memory()[0])

            match = alice_bases == bob_bases
            sifted_a = alice_bits[match]
            sifted_b = bob_results[match]
            if len(sifted_a) > 0:
                trial_qbers.append(np.sum(sifted_a != sifted_b) / len(sifted_a))
        mean_qbers.append(float(np.mean(trial_qbers)))

    return fractions, np.array(mean_qbers)


# ---------------------------------------------------------------------------
# Visualisation helpers
# ---------------------------------------------------------------------------

def plot_basis_comparison(result: dict, title_extra: str = "") -> plt.Figure:
    """Bar chart comparing Alice's and Bob's bases + highlight matches."""
    n = min(40, len(result["alice_bases"]))       # show first 40 qubits
    indices = np.arange(n)

    fig, ax = plt.subplots(figsize=(14, 3))
    width = 0.35
    ax.bar(indices - width / 2, result["alice_bases"][:n], width,
           label="Alice basis", color="#6C63FF", alpha=0.8)
    ax.bar(indices + width / 2, result["bob_bases"][:n], width,
           label="Bob basis", color="#FF6584", alpha=0.8)

    # shade matching bases
    matches = result["alice_bases"][:n] == result["bob_bases"][:n]
    for idx in indices[matches]:
        ax.axvspan(idx - 0.45, idx + 0.45, color="green", alpha=0.08)

    ax.set_xlabel("Qubit index")
    ax.set_ylabel("Basis (0=Z, 1=X)")
    ax.set_title(f"Basis comparison (first {n} qubits) {title_extra}")
    ax.set_yticks([0, 1])
    ax.legend(loc="upper right")
    fig.tight_layout()
    return fig


def plot_key_comparison(result: dict, title_extra: str = "") -> plt.Figure:
    """Compare sifted key bits side by side."""
    n = min(60, len(result["sifted_alice"]))
    indices = np.arange(n)

    fig, ax = plt.subplots(figsize=(14, 3))
    width = 0.35
    ax.bar(indices - width / 2, result["sifted_alice"][:n], width,
           label="Alice key", color="#6C63FF")
    ax.bar(indices + width / 2, result["sifted_bob"][:n], width,
           label="Bob key", color="#FF6584")

    # highlight mismatches
    mismatches = result["sifted_alice"][:n] != result["sifted_bob"][:n]
    for idx in indices[mismatches]:
        ax.axvspan(idx - 0.45, idx + 0.45, color="red", alpha=0.15)

    ax.set_xlabel("Sifted key index")
    ax.set_ylabel("Bit value")
    ax.set_title(f"Sifted key comparison (first {n} bits) {title_extra}")
    ax.set_yticks([0, 1])
    ax.legend(loc="upper right")
    fig.tight_layout()
    return fig


def plot_qber_comparison(qber_no_eve: float, qber_eve: float) -> plt.Figure:
    """Simple bar chart of QBER with and without Eve."""
    fig, ax = plt.subplots(figsize=(6, 4))
    bars = ax.bar(
        ["No eavesdropper", "With eavesdropper (Eve)"],
        [qber_no_eve * 100, qber_eve * 100],
        color=["#43AA8B", "#F94144"],
        edgecolor="black",
    )
    ax.axhline(y=11, color="orange", linestyle="--", linewidth=1.2,
               label="Security threshold (11 %)")
    ax.set_ylabel("QBER (%)")
    ax.set_title("Quantum Bit Error Rate — BB84 Protocol")
    ax.set_ylim(0, max(qber_eve * 100 + 10, 40))
    ax.legend()
    for bar, val in zip(bars, [qber_no_eve, qber_eve]):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1,
                f"{val * 100:.1f} %", ha="center", fontweight="bold")
    fig.tight_layout()
    return fig


def plot_qber_vs_interception(fractions: np.ndarray,
                              mean_qbers: np.ndarray) -> plt.Figure:
    """Line plot of QBER as a function of Eve's interception rate."""
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(fractions * 100, mean_qbers * 100, "o-", color="#6C63FF",
            linewidth=2, markersize=6, label="Measured QBER")
    ax.axhline(y=25, color="gray", linestyle=":", label="Theoretical max (25 %)")
    ax.axhline(y=11, color="orange", linestyle="--", label="Security threshold (11 %)")
    ax.fill_between(fractions * 100, 0, 11, color="green", alpha=0.07,
                    label="Secure region")
    ax.fill_between(fractions * 100, 11, 35, color="red", alpha=0.06,
                    label="Insecure region")
    ax.set_xlabel("Eve interception rate (%)")
    ax.set_ylabel("QBER (%)")
    ax.set_title("QBER vs. Eavesdropper Interception Rate")
    ax.legend(loc="lower right", fontsize=8)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 35)
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# Pretty-print helpers
# ---------------------------------------------------------------------------

def bits_to_str(arr: np.ndarray, limit: int = 64) -> str:
    return "".join(str(b) for b in arr[:limit]) + ("…" if len(arr) > limit else "")


def print_results(res: dict, scenario: str) -> None:
    n = len(res["alice_bits"])
    sifted_len = len(res["sifted_alice"])
    print(f"\n{'='*60}")
    print(f"  {scenario}")
    print(f"{'='*60}")
    print(f"  Qubits transmitted      : {n}")
    print(f"  Matching-basis rounds    : {sifted_len}  "
          f"({sifted_len/n*100:.1f} % — expect ~50 %)")
    print(f"  Alice sifted key         : {bits_to_str(res['sifted_alice'])}")
    print(f"  Bob   sifted key         : {bits_to_str(res['sifted_bob'])}")
    errors = int(np.sum(res["sifted_alice"] != res["sifted_bob"]))
    print(f"  Bit errors in sifted key : {errors}")
    print(f"  QBER                     : {res['qber']*100:.2f} %")
    if res["qber"] > 0.11:
        print("  ⚠  QBER exceeds 11 % — eavesdropper likely detected!")
    else:
        print("  ✓  QBER within safe threshold — channel appears secure.")
    print(f"{'='*60}\n")


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def main() -> None:
    NUM_QUBITS = 128        # keep small for speed; raise for better statistics
    SEED = 42

    print("╔══════════════════════════════════════════════════════════╗")
    print("║   BB84 Quantum Key Distribution — Qiskit Simulation    ║")
    print("╚══════════════════════════════════════════════════════════╝")

    # --- Scenario 1: No eavesdropper ------------------------------------
    res_safe = run_bb84(num_qubits=NUM_QUBITS, eavesdrop=False, seed=SEED)
    print_results(res_safe, "Scenario 1 — No Eavesdropper")

    # --- Scenario 2: Eve intercepts every qubit -------------------------
    res_eve = run_bb84(num_qubits=NUM_QUBITS, eavesdrop=True, seed=SEED)
    print_results(res_eve, "Scenario 2 — Eve Intercepts All Qubits")

    # --- Plots ----------------------------------------------------------
    fig1 = plot_basis_comparison(res_safe, "(no Eve)")
    fig1.savefig("basis_comparison_safe.png", dpi=150)

    fig2 = plot_key_comparison(res_safe, "(no Eve)")
    fig2.savefig("key_comparison_safe.png", dpi=150)

    fig3 = plot_key_comparison(res_eve, "(with Eve)")
    fig3.savefig("key_comparison_eve.png", dpi=150)

    fig4 = plot_qber_comparison(res_safe["qber"], res_eve["qber"])
    fig4.savefig("qber_comparison.png", dpi=150)

    print("Running QBER-vs-interception sweep (this may take a moment)…")
    fracs, qbers = qber_vs_interception(
        num_qubits=256, fractions=np.linspace(0, 1, 11), trials=3, seed=77,
    )
    fig5 = plot_qber_vs_interception(fracs, qbers)
    fig5.savefig("qber_vs_interception.png", dpi=150)

    print("Plots saved:")
    print("  • basis_comparison_safe.png")
    print("  • key_comparison_safe.png")
    print("  • key_comparison_eve.png")
    print("  • qber_comparison.png")
    print("  • qber_vs_interception.png")

    plt.show()
    print("\nDone ✓")


if __name__ == "__main__":
    main()
