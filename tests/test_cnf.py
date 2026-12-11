"""Check generated formulas against truth tables, the C trace, and optional Kissat."""

from collections import Counter
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from encoder.__main__ import write_batch
from encoder.cnf import CNF, equal
from encoder.collision import encode_collision

REGISTERS = "abcdefgh"
DRIVER = os.environ.get("CNF_TRACE_DRIVER", "build/cnf_trace_driver")
KISSAT = os.environ.get("CNF_TEST_KISSAT")


def bit(literal, model):
    return model[abs(literal)] == (literal > 0)


def word(literals, model):
    return sum(bit(literal, model) << i for i, literal in enumerate(literals))


def pin_word(literals, value):
    return {variable: bool((value >> i) & 1) for i, variable in enumerate(literals)}


def pin_block(mapping, block):
    result = {}
    for w, literals in enumerate(mapping["W"][:16]):
        result.update(pin_word(literals, int.from_bytes(block[4*w:4*w+4], "big")))
    return result


def propagate(clauses, pins):
    """Evaluate in emitter order by unit propagation and independently check every clause."""
    model = dict(pins)
    for clause in clauses:
        if any(abs(lit) in model and bit(lit, model) for lit in clause):
            continue
        undecided = {lit for lit in clause if abs(lit) not in model}
        if len(undecided) == 1:
            literal = undecided.pop()
            model[abs(literal)] = literal > 0
    if not all(any(bit(lit, model) for lit in clause) for clause in clauses):
        raise AssertionError("unit-propagated model violates CNF")
    return model


def c_trace(block):
    result = subprocess.run([DRIVER], input=block, capture_output=True, check=True)
    rows = [tuple(int(item, 16) for item in line.split()) for line in result.stdout.splitlines()]
    schedule, initial, *states, output = rows
    return schedule, initial, states, output


def rotr(value, shift):
    return (value >> shift) | ((value << (32 - shift)) & 0xffffffff)


def big_sigma(value, shifts):
    a, b, c = (rotr(value, shift) for shift in shifts)
    return a ^ b ^ c


class PrimitiveTests(unittest.TestCase):
    def test_gate_truth_tables(self):
        cases = [
            ("and2", 2, lambda a, b: a and b),
            ("xor2", 2, lambda a, b: a ^ b),
            ("xor3", 3, lambda a, b, c: a ^ b ^ c),
            ("majority", 3, lambda a, b, c: sum((a, b, c)) >= 2),
            ("choose", 3, lambda a, b, c: b if a else c),
        ]
        for name, arity, op in cases:
            cnf = CNF()
            args = cnf.variables(arity)
            out = getattr(cnf, name)(*args)
            for inputs in product((False, True), repeat=arity):
                for output in (False, True):
                    model = {1: True, **dict(zip(args, inputs)), out: output}
                    accepted = all(any(bit(lit, model) for lit in row) for row in cnf.clauses)
                    self.assertEqual(accepted, output == op(*inputs), (name, inputs, output))

    def test_signed_equality_truth_table(self):
        for inverted, x, y in product((False, True), repeat=3):
            model = {2: x, 3: y}
            clauses = equal(2, -3 if inverted else 3)
            self.assertEqual(all(any(bit(lit, model) for lit in row) for row in clauses), (x ^ y) == inverted)

    def test_modular_add(self):
        rng = random.Random(256)
        for width in (1, 2, 3, 4, 32):
            cnf = CNF()
            left, right = cnf.variables(width), cnf.variables(width)
            out = cnf.add(left, right)
            cases = product(range(1 << width), repeat=2) if width <= 4 else [
                (0xffffffff, 1), (0x7fffffff, 1), (0xffffffff, 0xffffffff),
                *((rng.getrandbits(32), rng.getrandbits(32)) for _ in range(12)),
            ]
            for x, y in cases:
                actual = propagate(cnf.clauses, pin_word(left, x) | pin_word(right, y))
                self.assertEqual(word(out, actual), (x + y) % (1 << width), (width, x, y))


class EncodingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.root = Path(scratch.name)
        cls.batch = cls.root / "batch"
        subprocess.run([sys.executable, "-m", "encoder", str(cls.batch)], check=True)
        cls.mapping_bytes = (cls.batch / "mapping.json").read_bytes()
        cls.mapping = json.loads(cls.mapping_bytes)
        cls.messages = list(cls.mapping["messages"].values())
        cls.files = {f"{i:03b}": cls.batch / f"abc-{i:03b}.cnf" for i in range(8)}
        cls.vectors = [
            bytes.fromhex(line) for line in subprocess.check_output([DRIVER, "--pairs"], text=True).splitlines()
        ]
        cls.traces = {block: c_trace(block) for block in cls.vectors}

    def read_formula(self, mask):
        lines = self.files[mask].read_bytes().splitlines(keepends=True)
        comments = [
            f"c abc {mask}\n".encode(),
            f"c mapping_sha256 {sha256(self.mapping_bytes).hexdigest()}\n".encode(),
        ]
        self.assertEqual(lines[:2], comments)
        _, _, nvars, count = lines[2].split()
        self.assertEqual(int(nvars), self.mapping["nvars"])
        self.assertEqual(len(lines) - 3, int(count))
        return lines[3:]

    def verify_message(self, mapping, model, block, trace):
        schedule, initial, states, output = trace
        self.assertEqual([word(bits, model) for bits in mapping["W"]], list(schedule))
        self.assertEqual(b"".join(word(bits, model).to_bytes(4, "big") for bits in mapping["W"][:16]), block)
        for t, state in enumerate(states):
            actual = tuple(word(mapping["after_step"][t][register], model) for register in REGISTERS)
            self.assertEqual(actual, state, t)
            before = initial if t == 0 else states[t-1]
            self.assertEqual(word(mapping["Sigma0"][t], model), big_sigma(before[0], (2, 13, 22)), t)
            self.assertEqual(word(mapping["Sigma1"][t], model), big_sigma(before[4], (6, 11, 25)), t)
        expected = (states[7][7] + big_sigma(states[7][4], (6, 11, 25))) & 0xffffffff
        self.assertEqual(word(mapping["step8_h_plus_sigma1"], model), expected)
        self.assertEqual(tuple((x + y) & 0xffffffff for x, y in zip(initial, states[-1])), output)

    def pairs(self):
        return zip(self.vectors[::2], self.vectors[1::2])

    def pins(self, pair):
        return pin_block(self.messages[0], pair[0]) | pin_block(self.messages[1], pair[1])

    def test_artifact_contract(self):
        base = self.read_formula("000")
        self.assertEqual(sha256(b"".join(base)).hexdigest(), self.mapping["base_body_sha256"])
        deltas = {}
        for mask, count in [("100", 1152), ("010", 2304), ("001", 114)]:
            delta = self.read_formula(mask)[len(base):]
            self.assertEqual(len(delta), count)
            deltas[mask] = delta
        for mask in self.files:
            lines = self.read_formula(mask)
            expected = base + [
                row for i, flag in enumerate(deltas) if mask[i] == "1" for row in deltas[flag]
            ]
            self.assertEqual(lines, expected)
            for line in lines:
                *lits, zero = map(int, line.split())
                self.assertEqual(zero, 0)
                self.assertTrue(all(0 < abs(lit) <= self.mapping["nvars"] for lit in lits))
        again = self.root / "again"
        command = [sys.executable, "-m", "encoder", str(again)]
        subprocess.run(command, check=True)
        self.assertEqual({p.name for p in again.iterdir()}, {p.name for p in self.batch.iterdir()})
        for path in again.iterdir():
            self.assertEqual(path.read_bytes(), (self.batch / path.name).read_bytes())
        self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
        self.assertEqual((again / "mapping.json").read_bytes(), self.mapping_bytes)

    def test_output_directory_created_during_encoding_is_preserved(self):
        output = self.root / "created-by-another-process"

        def competing_creator():
            output.mkdir()
            return encode_collision()

        with patch("encoder.__main__.encode_collision", side_effect=competing_creator):
            with self.assertRaises(FileExistsError):
                write_batch(output)
        self.assertEqual(list(output.iterdir()), [])

    def test_all_configurations_have_both_literature_witnesses(self):
        lines = self.read_formula("111")
        clauses = [tuple(map(int, row.split()[:-1])) for row in lines]
        for pair in self.pairs():
            self.assertNotEqual(*pair)
            self.assertEqual(self.traces[pair[0]][2][-1], self.traces[pair[1]][2][-1])
            self.assertEqual(self.traces[pair[0]][-1], self.traces[pair[1]][-1])
            model = propagate(clauses, self.pins(pair))
            self.assertEqual(len(model), self.mapping["nvars"])
            for trace_map, block in zip(self.messages, pair):
                self.verify_message(trace_map, model, block, self.traces[block])

    def test_exact_group_predicates(self):
        """Compare every selected literal and polarity against independent evidence."""
        base_count = len(self.read_formula("000"))

        def delta(mask):
            return Counter(frozenset(map(int, line.split()[:-1]))
                           for line in self.read_formula(mask)[base_count:])

        def predicate(left, right):
            return [frozenset((-left, right)), frozenset((left, -right))]

        # The existing C tests establish that these trace differences are Table 1.
        left, right = self.messages
        x, y = (self.traces[block] for block in self.vectors[:2])
        group_a, group_b = Counter(), Counter()
        for t in range(18):
            for i in range(32):
                invert = ((x[0][t] ^ y[0][t]) >> i) & 1
                a, b = left["W"][t][i], right["W"][t][i]
                group_a.update(predicate(a, -b if invert else b))
                for register, column in (("a", 0), ("e", 4)):
                    invert = ((x[2][t][column] ^ y[2][t][column]) >> i) & 1
                    a = left["after_step"][t][register][i]
                    b = right["after_step"][t][register][i]
                    group_b.update(predicate(a, -b if invert else b))

        # Table 2 original rows with four SATISFIED results in the C audit.
        group_c = Counter()
        for message in self.messages:
            w, s = message["W"], message["after_step"]
            relations = (
                (s[3]["b"], s[3]["c"], (31,), 1),
                (s[3]["f"], s[3]["g"], (31,), 1),
                (w[4], message["Sigma0"][4], (9, 18, 29), -1),
                (w[4], message["Sigma1"][4], (6, 20, 25), -1),
                (s[4]["a"], s[4]["c"], (31,), -1),
                (s[3]["e"], s[3]["f"], (9, 18, 29), 1),
                (w[5], message["Sigma1"][5], (3, 4, 7, 12, 16, 18, 23, 25, 30), -1),
                (s[5]["a"], s[5]["b"], (31,), 1),
                (w[8], message["step8_h_plus_sigma1"], (6, 9, 18), -1),
            )
            for left_word, right_word, indices, sign in relations:
                for i in indices:
                    group_c.update(predicate(left_word[i], sign * right_word[i]))
            for t, indices in ((4, (31,)), (6, (9, 18, 29, 31)), (8, (31,)), (9, (31,))):
                group_c.update(frozenset((s[t]["e"][i],)) for i in indices)

        for mask, expected in (("100", group_a), ("010", group_b), ("001", group_c)):
            self.assertEqual(delta(mask), expected, mask)

    @unittest.skipUnless(KISSAT, "run make test-cnf-kissat to exercise the solver")
    def test_kissat(self):
        def solve(nvars, lines, pins, extra=b"", expected=10, comments=b""):
            units = [f"{var if value else -var} 0\n".encode() for var, value in pins.items()]
            instance = self.root / "fixed.cnf"
            header = f"p cnf {nvars} {len(lines) + len(units) + bool(extra)}\n".encode()
            instance.write_bytes(comments + header + b"".join(lines + units) + extra)
            result = subprocess.run([KISSAT, str(instance)], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
            self.assertIn("s " + ("SATISFIABLE" if expected == 10 else "UNSATISFIABLE"), result.stdout.splitlines())
            model = {}
            for line in result.stdout.splitlines():
                if line.startswith("v "):
                    for token in line.split()[1:]:
                        literal = int(token)
                        if literal:
                            old = model.setdefault(abs(literal), literal > 0)
                            self.assertEqual(old, literal > 0)
            return model

        nvars = self.mapping["nvars"]
        for mask in self.files:
            lines = self.read_formula(mask)
            comments = b"".join(self.files[mask].read_bytes().splitlines(keepends=True)[:2])
            for pair in self.pairs():
                with self.subTest(mask=mask, prefix=pair[0][:4].hex()):
                    model = solve(nvars, lines, self.pins(pair), comments=comments)
                    for trace_map, block in zip(self.messages, pair):
                        self.verify_message(trace_map, model, block, self.traces[block])

        base = self.read_formula("000")
        solve(nvars, base, self.pins((self.vectors[0], self.vectors[0])), expected=20)
        zero = bytes(64)
        zero_trace = c_trace(zero)
        self.assertNotEqual(zero_trace[2][-1], self.traces[self.vectors[0]][2][-1])
        solve(nvars, base, self.pins((zero, self.vectors[0])), expected=20)

        # End the base before distinctness and equality to test both circuits in isolation.
        # 512 four-clause XORs, a 512-literal OR, and 256 two-clause equalities follow.
        circuits = base[:-(512 * 4 + 1 + 256 * 2)]
        rng = random.Random(18)
        random_block = bytes(rng.randrange(256) for _ in range(64))
        for pair in [(zero, bytes(range(64))), (random_block, self.vectors[0]), tuple(self.vectors[2:])]:
            pins = self.pins(pair)
            model = solve(nvars, circuits, pins)
            observable = set()
            for trace_map, block in zip(self.messages, pair):
                self.verify_message(trace_map, model, block, c_trace(block))
                for key in ("W", "Sigma0", "Sigma1"):
                    observable.update(lit for row in trace_map[key] for lit in row)
                for state in trace_map["after_step"]:
                    observable.update(lit for register in REGISTERS for lit in state[register])
                observable.update(trace_map["step8_h_plus_sigma1"])
            opposite = [str(-lit if bit(lit, model) else lit) for lit in sorted(observable)]
            solve(nvars, circuits, pins, extra=(" ".join(opposite) + " 0\n").encode(), expected=20)
