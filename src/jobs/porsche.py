"""A longer job for the queue: which setup gives a Porsche 911 its fastest lap?

It drives one lap with every setup, metre by metre. The car and the track are made up.
Grip is 1.0 on a dry track and less on a wet one. Run:  PYTHONPATH=src python -m jobs.porsche 0.8
"""

import sys

TRACK = [  # the kind of section and its length in metres
    ("straight", 900),
    ("corner", 200),
    ("straight", 500),
    ("corner", 300),
    ("straight", 1200),
    ("corner", 150),
    ("straight", 400),
    ("corner", 350),
]


def top_speed(section, wing, gear, grip):
    """The fastest the car can go here, in metres per second."""
    if section == "straight":
        return 90 - 0.4 * wing - 1.5 * gear  # a big wing slows the car down
    return (30 + 0.3 * wing) * grip  # a big wing presses it onto the road


def lap_time(wing, gear, grip):
    """Drive one lap with this setup. The answer is in seconds."""
    speed = 30
    seconds = 0
    for section, meters in TRACK:
        max_speed = top_speed(section, wing, gear, grip)
        for _ in range(meters):
            speed = min(speed + 0.01 * gear, max_speed)
            seconds += 1 / speed
    return seconds


def best_setup(grip):
    """Try every setup. Gives the fastest lap with its wing and gear."""
    best = (1000, 0, 0)
    for wing in range(101):
        for gear in range(1, 21):
            time = lap_time(wing, gear, grip)
            if time < best[0]:
                best = (time, wing, gear)
    return best


if __name__ == "__main__":
    grip = float(sys.argv[1])
    seconds, wing, gear = best_setup(grip)
    print(f"Grip {grip}: fastest lap {seconds:.1f} s, with wing {wing} and gear {gear}")
