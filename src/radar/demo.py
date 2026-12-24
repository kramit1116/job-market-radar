"""Synthetic postings for the demo and the browser tests. They are generated from templates and say so: company names are
invented, and nothing here is real data or measures anything about the job market."""

from __future__ import annotations

import random
from datetime import date

from radar.model import RawPosting

ROLES = [
    ("Backend Engineer", ["Python", "PostgreSQL", "Docker", "Kubernetes", "AWS"]),
    ("Data Engineer", ["Python", "SQL", "Spark", "Airflow", "dbt", "Kafka"]),
    ("Frontend Engineer", ["TypeScript", "React", "JavaScript", "CSS"]),
    ("Machine Learning Engineer", ["Python", "PyTorch", "Machine learning", "Docker", "AWS"]),
    ("Platform Engineer", ["Kubernetes", "Terraform", "Go", "Docker", "Linux"]),
    ("Data Scientist", ["Python", "SQL", "pandas", "scikit-learn", "Machine learning"]),
]
LEVELS = ["", "Senior ", "Junior ", "Staff "]
PLACES = ["Berlin, Germany", "Remote", "London, United Kingdom", "Bengaluru, India", "Austin, TX, United States"]


MONTHS = ["2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]


def months_until(today: date, n: int = 5) -> list[str]:
    """The last `n` months as YYYY-MM, oldest first, ending with the month of `today`."""
    last = today.year * 12 + today.month - 1
    return [f"{m // 12}-{m % 12 + 1:02d}" for m in range(last - n + 1, last + 1)]


def synthetic_postings(n: int = 240, seed: int = 7, today: date | None = None) -> list[RawPosting]:
    """The same postings for the same seed. With `today`, only their months move, so that the newest month is the current one."""
    rng = random.Random(seed)
    *full, latest = months_until(today) if today else MONTHS
    out: list[RawPosting] = []
    for i in range(n):
        role, pool = ROLES[rng.randrange(len(ROLES))]
        level = rng.choice(LEVELS)
        skills = rng.sample(pool, k=min(len(pool), rng.randint(3, len(pool))))
        month = rng.choice(full * 3 + [latest])
        place = rng.choice(PLACES)
        text = f"{level}{role} at Demo Company {i % 40}. We use {', '.join(skills)}. " + " ".join(f"item{rng.randrange(10**5)}" for _ in range(30)) + f" {place}."
        out.append(
            RawPosting(
                "demo",
                f"d:{i}",
                f"{level}{role}",
                f"Demo Company {i % 40}",
                text,
                f"https://example.invalid/demo/{i}",
                f"{month}-{'01' if today and month == latest else '15'}",
                place,
                {},
            )
        )
    return out
