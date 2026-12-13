"""Calculate success rates from Table 3 of docs/references/paper5.pdf."""

SEEDS_PER_SETTING = 10

# Successful runs at each step count, in the three columns of the output.
# These are published counts, not individual sample results.
COUNTS = (
    (20, 10, 10, 10),
    (21, 10, 10, 10),
    (22, 10, 10, 10),
    (23, 10, 10, 10),
    (24, 10, 10, 10),
    (25, 10, 10, 10),
    (26, 8, 10, 10),
    (27, 5, 10, 10),
    (28, 7, 10, 10),
    (29, 0, 6, 6),
    (30, 0, 9, 7),
    (31, 0, 8, 7),
    (32, 0, 4, 4),
    (33, 0, 2, 2),
    (34, 0, 3, 5),
    (35, 0, 1, 0),
    (36, 0, 4, 4),
    (37, 0, 7, 4),
    (38, 0, 3, 4),
)


def main():
    print("Table 3 — successful runs / runs (success rate)")
    print("Steps | CaDiCaL | CaDiCaL/P | CaDiCaL/P+IB")
    for steps, *successes in COUNTS:
        cells = [f"{n}/{SEEDS_PER_SETTING} ({n / SEEDS_PER_SETTING:.0%})" for n in successes]
        print(" | ".join([str(steps), *cells]))

    attempts_per_solver = len(COUNTS) * SEEDS_PER_SETTING
    _, *successes_by_solver = zip(*COUNTS)
    totals = [f"{sum(counts)}/{attempts_per_solver} ({sum(counts) / attempts_per_solver:.1%})"
              for counts in successes_by_solver]
    print(" | ".join(["All step counts", *totals]))

    blocking_changes = [with_blocking - propagation for _, _, propagation, with_blocking in COUNTS]
    higher = sum(change > 0 for change in blocking_changes)
    lower = sum(change < 0 for change in blocking_changes)
    unchanged = blocking_changes.count(0)
    print(f"Blocking raises / lowers / ties the success count at {higher} / {lower} / {unchanged} step counts.")


if __name__ == "__main__":
    main()
