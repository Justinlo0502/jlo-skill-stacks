"""Draw one eligible RTL exercise by past outcome. No project files are needed."""

import argparse
import random


WEIGHTS = {"missed": 4, "guided": 3, "new": 2, "independent": 1}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, help="integer for replaying a draw")
    parser.add_argument("outcomes", nargs="+", choices=WEIGHTS,
                        help="one outcome per candidate, in pool order")
    args = parser.parse_args()
    weights = [WEIGHTS[outcome] for outcome in args.outcomes]
    indices = range(1, len(weights) + 1)
    print(random.Random(args.seed).choices(indices, weights=weights)[0])


if __name__ == "__main__":
    main()
