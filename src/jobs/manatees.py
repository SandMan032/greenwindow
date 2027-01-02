"""A small job for the queue: how many boat accidents can a herd of manatees survive?

The numbers are made up. Run:  PYTHONPATH=src python -m jobs.manatees 0.05
"""

import random
import sys

YEARS = 100
ROOM = 200  # the most manatees that fit around the spring


def how_many(herd, chance):
    """For how many of the herd does something with this chance happen?"""
    return sum(random.random() < chance for _ in range(herd))


def survives(boats):
    """Play out one future. True if the herd is still there after 100 years."""
    herd = 50
    for _ in range(YEARS):
        born = how_many(herd, 0.10)
        died = how_many(herd, 0.05 + boats)
        herd = min(herd + born - died, ROOM)
    return herd > 0


if __name__ == "__main__":
    boats = float(sys.argv[1])
    alive = sum(survives(boats) for _ in range(300))
    print(f"Boats kill {boats:.0%} a year: the herd survives in {alive} of 300 futures")
