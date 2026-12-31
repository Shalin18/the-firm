"""Example data for screens.py: every list has something in it, and some work is waiting."""


def fill(t):
    t.make(t.u(t.MAKER), 1, "A long title that a real person could type, W" + "w" * 24 + " and a garage")
    for _ in range(3):
        t.new()
    t.approved()
