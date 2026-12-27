class Smooth:
    """How an animation moves from start to end over its time (SAMMI's "Smooth": None, In, Out, In/Out, in plain
    words, plus two that go past the end). at(name, t): how far along it is (0 = start, 1 = end) when t of its
    time has gone by; every one is exactly 0 at t = 0 and exactly 1 at t = 1."""

    # the names are what the box shows and what the API takes, so they are plain words (rule 15)
    CHOICES = ("slow start and end", "steady", "slow start", "slow end", "overshoot", "bounce")
    MEANS = {"slow start and end": "slow start, faster in the middle, slow end: looks the most natural",
             "steady": "the same speed all the way",
             "slow start": "starts slow, ends fast",
             "slow end": "starts fast, ends slow",
             "overshoot": "goes a bit past the end, then back",
             "bounce": "bounces at the end, smaller each time"}

    @staticmethod
    def at(name: str, t: float) -> float:
        t = min(max(float(t), 0.0), 1.0)
        if t in (0.0, 1.0) and name in Smooth.CHOICES:
            return t  # exactly where it starts and ends, whatever rounding the curve has
        if name == "steady":
            return t
        if name == "slow start":
            return t ** 3
        if name == "slow end":
            return 1 - (1 - t) ** 3
        if name == "slow start and end":
            return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2
        if name == "overshoot":
            back = 1.70158
            return 1 + (back + 1) * (t - 1) ** 3 + back * (t - 1) ** 2
        if name == "bounce":
            return Smooth._bounce(t)
        raise ValueError(f"unknown smooth {name!r}; use one of {', '.join(Smooth.CHOICES)}")

    @staticmethod
    def _bounce(t: float) -> float:
        """Falls to the end and bounces three times, smaller each time (the usual "ease out bounce")."""
        n, d = 7.5625, 2.75
        if t < 1 / d:
            return n * t * t
        if t < 2 / d:
            t -= 1.5 / d
            return n * t * t + 0.75
        if t < 2.5 / d:
            t -= 2.25 / d
            return n * t * t + 0.9375
        t -= 2.625 / d
        return n * t * t + 0.984375
