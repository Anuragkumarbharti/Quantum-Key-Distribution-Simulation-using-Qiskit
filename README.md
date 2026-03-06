# BB84 Quantum Key Distribution (QKD) Simulation

> A full, working simulation of the **BB84 protocol** — the world's first quantum key distribution scheme — built with IBM's **Qiskit** quantum computing framework and the **Aer** statevector/QASM simulator.

---

## Table of Contents

1. [Why This Project?](#why-this-project)
2. [What Is Quantum Key Distribution?](#what-is-quantum-key-distribution)
3. [The BB84 Protocol — Step by Step](#the-bb84-protocol--step-by-step)
4. [How Eavesdropping Is Detected](#how-eavesdropping-is-detected)
5. [Project Architecture & Code Walkthrough](#project-architecture--code-walkthrough)
6. [Output & Generated Plots](#output--generated-plots)
7. [Sample Output](#sample-output)
8. [Requirements](#requirements)
9. [Installation & Usage](#installation--usage)
10. [Configuration](#configuration)
11. [Key Results & Interpretation](#key-results--interpretation)
12. [Limitations & Future Work](#limitations--future-work)
13. [References](#references)
14. [License](#license)

---

## Why This Project?

Classical encryption (RSA, AES) relies on **computational hardness** — problems that are difficult but not impossible to solve. A sufficiently powerful quantum computer running Shor's algorithm could break RSA in polynomial time. Quantum Key Distribution offers an alternative whose security is guaranteed by the **laws of physics**, not mathematical assumptions.

This project demonstrates:

- How quantum mechanics enables provably secure key exchange.
- How the **No-Cloning Theorem** and **measurement disturbance** make eavesdropping detectable.
- How to use **Qiskit** to build, simulate, and measure real quantum circuits.
- How to quantify channel security through **Quantum Bit Error Rate (QBER)** analysis.

---

## What Is Quantum Key Distribution?

**Quantum Key Distribution (QKD)** is a method that allows two parties — traditionally called **Alice** (sender) and **Bob** (receiver) — to produce a shared, secret random key using a quantum channel and an authenticated classical channel.

The critical advantage over classical key exchange:

| Property | Classical (e.g. Diffie-Hellman) | Quantum (BB84) |
|---|---|---|
| Security basis | Computational hardness | Laws of quantum physics |
| Vulnerable to quantum computers? | Yes (Shor's algorithm) | No |
| Eavesdropping detectable? | Not inherently | Yes — always |
| Information-theoretic security | No | Yes (with one-time pad) |

**BB84**, proposed by Charles Bennett and Gilles Brassard in **1984**, was the first QKD protocol and remains the most studied and widely implemented.

---

## The BB84 Protocol — Step by Step

### Participants

| Party | Role |
|-------|------|
| **Alice** | Prepares and sends qubits |
| **Bob** | Receives and measures qubits |
| **Eve** | Eavesdropper (optional — tries to intercept) |

### Step 1 — Qubit Preparation (Alice)

Alice generates two random binary strings of length *n*:
- **Bit string** — the actual data bits (`0` or `1`)
- **Basis string** — which quantum basis to encode each bit in

She encodes each bit into a qubit using one of **two conjugate bases**:

| Basis | Name | Bit = 0 | Bit = 1 | Gate applied |
|-------|------|---------|---------|--------------|
| **0** | Z-basis (rectilinear) | \|0⟩ | \|1⟩ | X if bit=1 |
| **1** | X-basis (diagonal) | \|+⟩ = (1/√2)(\|0⟩+\|1⟩) | \|−⟩ = (1/√2)(\|0⟩−\|1⟩) | X if bit=1, then H |

In the code, this is handled by `prepare_qubit(bit, basis)`:

```python
qc = QuantumCircuit(1, 1)
if bit == 1:
    qc.x(0)          # flip to |1⟩
if basis == 1:
    qc.h(0)          # rotate into X-basis (Hadamard gate)
```

### Step 2 — Quantum Transmission

Alice sends each qubit to Bob over a **quantum channel** (e.g. a fiber-optic cable carrying single photons). This is where eavesdropping may occur.

### Step 3 — Measurement (Bob)

Bob independently and randomly chooses a measurement basis (Z or X) for each qubit. He measures and records the outcome.

- If Bob's basis **matches** Alice's → he gets the correct bit with **100 % probability**.
- If Bob's basis **differs** → the result is **completely random** (50/50).

```python
if basis == 1:
    qc.h(0)          # rotate from X-basis back to Z before measurement
qc.measure(0, 0)
```

### Step 4 — Sifting (Public Classical Channel)

Alice and Bob publicly announce **only their basis choices** (not the bit values). They **discard** all rounds where their bases disagreed. The remaining bits form the **sifted key**.

Since each party chose randomly between 2 bases, they agree roughly **50 %** of the time, so:

> **Sifted key length ≈ n / 2**

```python
matching_idx  = np.where(alice_bases == bob_bases)[0]
sifted_alice  = alice_bits[matching_idx]
sifted_bob    = bob_results[matching_idx]
```

### Step 5 — Error Estimation (QBER)

Alice and Bob sacrifice a random subset of the sifted key, publicly compare those bits, and compute the **Quantum Bit Error Rate**:

$$\text{QBER} = \frac{\text{Number of mismatched bits}}{\text{Total compared bits}}$$

- **QBER ≈ 0 %** → Channel is clean, no eavesdropper.
- **QBER > 11 %** → Eavesdropper is likely present; abort protocol.

The 11 % threshold comes from information-theoretic proofs showing that above this rate, Eve could have gained too much information for privacy amplification to succeed.

### Step 6 — Key Confirmation & Privacy Amplification

*(Not simulated — beyond scope of this simulation)*

In a real deployment, Alice and Bob would apply **error correction** and **privacy amplification** (universal hashing) to distill a shorter, perfectly secret key.

---

## How Eavesdropping Is Detected

### The Intercept-Resend Attack

This simulation implements the most common attack — **intercept-resend**:

1. **Eve intercepts** each qubit before it reaches Bob.
2. She **randomly picks a basis** and measures the qubit.
3. She **re-prepares** a new qubit based on her measured outcome and sends it to Bob.

**Why this introduces errors:**

Eve doesn't know Alice's encoding basis. When Eve's basis matches Alice's, she correctly reconstructs the qubit (no error). When they differ (50 % of the time), Eve's measurement collapses the qubit into the wrong basis, and her re-prepared qubit is random from Bob's perspective.

The probability chain:

| Eve basis = Alice basis? | Bob basis = Alice basis? (sifted) | Error? | Probability |
|---|---|---|---|
| Yes (50 %) | Yes (kept) | No | 50 % |
| No (50 %) | Yes (kept) | 50 % chance | 50 % × 50 % = 25 % |

**Expected QBER with full intercept-resend attack = 25 %**

In the code, Eve's attack is implemented in `eve_intercept_resend()`:

```python
# Eve measures in her chosen basis
if eve_basis == 1:
    qc.h(0)
qc.measure(0, 0)

# Eve re-prepares the qubit
qc.reset(0)
with qc.if_test((qc.clbits[0], 1)):   # conditional on her measurement
    qc.x(0)
if eve_basis == 1:
    qc.h(0)                            # re-encode in her basis
```

### The No-Cloning Theorem

The fundamental reason Eve cannot perfectly copy qubits is the **No-Cloning Theorem**: there is no quantum operation that can duplicate an arbitrary unknown quantum state. This forces Eve to measure (and thus disturb) qubits she intercepts, making her presence detectable.

---

## Project Architecture & Code Walkthrough

```
bb84_qkd/
├── bb84_simulation.py      # Main simulation script (all logic)
├── requirements.txt        # Python dependencies
├── README.md               # This file
└── *.png                   # Generated plots (after running)
```

### Key Functions

| Function | Purpose |
|----------|---------|
| `random_bits(n, rng)` | Generate *n* cryptographically random bits |
| `prepare_qubit(bit, basis)` | Build a 1-qubit Qiskit circuit encoding `bit` in `basis` |
| `measure_qubit(qc, basis)` | Append basis-rotation + measurement to a circuit |
| `eve_intercept_resend(qc, eve_basis)` | Simulate Eve's intercept-resend attack on a circuit |
| `run_bb84(num_qubits, eavesdrop, seed)` | **Core function** — run the full BB84 protocol and return all results |
| `qber_vs_interception(...)` | Sweep Eve's interception rate from 0 %→100 % and compute mean QBER |
| `plot_basis_comparison(result)` | Bar chart of Alice vs. Bob basis choices |
| `plot_key_comparison(result)` | Side-by-side sifted key with error highlighting |
| `plot_qber_comparison(...)` | QBER bar chart: no Eve vs. with Eve |
| `plot_qber_vs_interception(...)` | Line plot of QBER as a function of interception rate |

### Simulation Flow

```
main()
  │
  ├── run_bb84(eavesdrop=False)    ──→  Scenario 1: Secure channel
  │     ├── prepare_qubit() × n
  │     ├── measure_qubit() × n
  │     ├── Sift keys
  │     └── Compute QBER  →  ~0 %
  │
  ├── run_bb84(eavesdrop=True)     ──→  Scenario 2: Eve intercepts
  │     ├── prepare_qubit() × n
  │     ├── eve_intercept_resend() × n
  │     ├── measure_qubit() × n
  │     ├── Sift keys
  │     └── Compute QBER  →  ~25 %
  │
  ├── Generate 4 comparison plots
  │
  └── qber_vs_interception()       ──→  Sweep: partial eavesdropping
        └── Generate QBER-vs-interception plot
```

---

## Output & Generated Plots

After running the simulation, **5 PNG files** are saved to the project directory:

| File | Description |
|------|-------------|
| `basis_comparison_safe.png` | Alice's and Bob's basis choices side by side (first 40 qubits). Green shading marks matching bases. |
| `key_comparison_safe.png` | Sifted key comparison without eavesdropper — bits match perfectly. |
| `key_comparison_eve.png` | Sifted key comparison with Eve — red shading highlights bit errors caused by eavesdropping. |
| `qber_comparison.png` | Bar chart comparing QBER in both scenarios, with the 11 % security threshold marked. |
| `qber_vs_interception.png` | Line plot showing how QBER increases linearly with Eve's interception rate (0 %→25 %). Green/red regions mark secure vs. insecure zones. |

---

## Sample Output

```
╔══════════════════════════════════════════════════════════╗
║   BB84 Quantum Key Distribution — Qiskit Simulation    ║
╚══════════════════════════════════════════════════════════╝

============================================================
  Scenario 1 — No Eavesdropper
============================================================
  Qubits transmitted      : 128
  Matching-basis rounds    : 73  (57.0 % — expect ~50 %)
  Alice sifted key         : 0001111101011100001101110001010101010001…
  Bob   sifted key         : 0001111101011100001101110001010101010001…
  Bit errors in sifted key : 0
  QBER                     : 0.00 %
  ✓  QBER within safe threshold — channel appears secure.
============================================================

============================================================
  Scenario 2 — Eve Intercepts All Qubits
============================================================
  Qubits transmitted      : 128
  Matching-basis rounds    : 73  (57.0 % — expect ~50 %)
  Alice sifted key         : 0001111101011100001101110001010101010001…
  Bob   sifted key         : 0001101101011100001101111110010101010000…
  Bit errors in sifted key : 12
  QBER                     : 16.44 %
  ⚠  QBER exceeds 11 % — eavesdropper likely detected!
============================================================
```

---

## Requirements

| Package | Version | Purpose |
|---------|---------|---------|
| **Python** | ≥ 3.9 | Runtime |
| **qiskit** | ≥ 1.0 | Quantum circuit construction & transpilation |
| **qiskit-aer** | ≥ 0.13 | High-performance quantum circuit simulator |
| **matplotlib** | ≥ 3.7 | Plot generation |
| **numpy** | ≥ 1.24 | Numerical operations & random number generation |

---

## Installation & Usage

```bash
# 1. Clone or download this project
cd bb84_qkd

# 2. (Recommended) Create a virtual environment
python -m venv venv
source venv/bin/activate        # Linux/macOS
venv\Scripts\activate           # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the simulation
python bb84_simulation.py
```

The simulation takes approximately 30–60 seconds (depending on hardware) due to the QBER-vs-interception sweep which simulates thousands of individual quantum circuits.

---

## Configuration

You can tweak parameters at the top of the `main()` function in `bb84_simulation.py`:

| Parameter | Default | Effect |
|-----------|---------|--------|
| `NUM_QUBITS` | `128` | Number of qubits Alice sends per round. Higher = better statistics, slower runtime. |
| `SEED` | `42` | Random seed for reproducibility. Change to see different random runs. |

For the QBER sweep (`qber_vs_interception`):

| Parameter | Default | Effect |
|-----------|---------|--------|
| `num_qubits` | `256` | Qubits per sweep trial |
| `fractions` | `0.0, 0.1, … 1.0` | Eve's interception probabilities to test |
| `trials` | `3` | Repetitions averaged per interception rate |

---

## Key Results & Interpretation

### 1. Without Eavesdropper → QBER = 0 %

When Alice and Bob use matching bases, quantum mechanics guarantees identical measurement outcomes. The sifted keys are **perfectly correlated** — zero errors. This confirms the channel is secure and the key is usable for encryption (e.g. one-time pad).

### 2. With Full Eavesdropping → QBER ≈ 25 %

Eve's intercept-resend attack introduces a characteristic ~25 % error rate. The breakdown:

- Eve guesses Alice's basis correctly 50 % of the time → no disturbance.
- Eve guesses wrong 50 % of the time → Bob's measurement (when his basis matches Alice's) has a 50 % error rate.
- Combined: 50 % × 50 % = **25 % QBER**.

Our measured QBER of **16.44 %** (with only 128 qubits) is consistent with this — the small sample size causes statistical fluctuation. With more qubits, the measured value converges to 25 %.

### 3. QBER Scales Linearly with Interception Rate

The sweep plot confirms:

$$\text{QBER} \approx 0.25 \times p$$

where *p* is the fraction of qubits Eve intercepts. Even intercepting ~44 % of qubits pushes QBER above the 11 % security threshold.

---

## Limitations & Future Work

| Current Limitation | Possible Enhancement |
|--------------------|---------------------|
| Only intercept-resend attack | Add **beam-splitting**, **photon-number-splitting**, and **Trojan horse** attacks |
| No error correction | Implement **Cascade** or **LDPC** error correction protocol |
| No privacy amplification | Add **universal hashing** to distill final secure key |
| Ideal simulator (no noise) | Use Qiskit **noise models** to simulate realistic quantum channels (depolarizing, amplitude damping) |
| Sequential circuit execution | Batch circuits for faster simulation with `backend.run([list_of_circuits])` |
| BB84 only | Implement **E91** (entanglement-based), **B92**, or **SARG04** protocols |
| No GUI | Build an interactive dashboard with **Streamlit** or **Jupyter widgets** |

---

## References

1. **Bennett, C. H. & Brassard, G.** (1984). *"Quantum cryptography: Public key distribution and coin tossing."* Proceedings of IEEE International Conference on Computers, Systems, and Signal Processing, Bangalore, India, pp. 175–179.
2. **Shor, P. W. & Preskill, J.** (2000). *"Simple proof of security of the BB84 quantum key distribution protocol."* Physical Review Letters, 85(2), 441.
3. **Qiskit Documentation** — [qiskit.org/documentation](https://qiskit.org/documentation)
4. **Nielsen, M. A. & Chuang, I. L.** (2010). *Quantum Computation and Quantum Information.* Cambridge University Press.
5. **Scarani, V. et al.** (2009). *"The security of practical quantum key distribution."* Reviews of Modern Physics, 81(3), 1301.

---

## License

MIT — see [LICENSE](LICENSE) for details.
