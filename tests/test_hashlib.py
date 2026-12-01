"""Exercise the real C library against an independent complete SHA-256 hash."""

import hashlib
import random
import subprocess
import sys


def main():
    driver = sys.argv[1]
    rng = random.Random(256)
    # Exhaust every padding position, then exercise longer messages/chaining.
    lengths = list(range(130)) + [255, 256, 257, 511, 512, 513, 4095, 4096, 4097]
    lengths += [rng.randrange(16385) for _ in range(64)]
    messages = [bytes(rng.randrange(256) for _ in range(n)) for n in lengths]
    messages += [bytes(range(256)), bytes([0xFF]) * 64, bytes(1000)]
    for message in messages:
        result = subprocess.run([driver], input=message, capture_output=True, check=True)
        actual = result.stdout.decode("ascii").strip()
        expected = hashlib.sha256(message).hexdigest()
        if actual != expected:
            raise AssertionError(
                f"SHA-256 mismatch for {len(message)} bytes: {actual} != {expected}"
            )
    print(f"hashlib cross-check passed: {len(messages)} binary messages (seed=256)")


if __name__ == "__main__":
    main()
