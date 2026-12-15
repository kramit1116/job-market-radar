"""Synthetic postings for the demo and the browser tests. They are generated from templates and say so: company names are
invented, and nothing here is real data or measures anything about the job market."""

from __future__ import annotations

import random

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


def synthetic_postings(n: int = 240, seed: int = 7) -> list[RawPosting]:
    rng = random.Random(seed)
    out: list[RawPosting] = []
    for i in range(n):
        role, pool = ROLES[rng.randrange(len(ROLES))]
        level = rng.choice(LEVELS)
        skills = rng.sample(pool, k=min(len(pool), rng.randint(3, len(pool))))
        month = rng.choice(["2026-08", "2026-09", "2026-10", "2026-11"] * 3 + ["2026-12"])
        place = rng.choice(PLACES)
        text = f"{level}{role} at Demo Company {i % 40}. We use {', '.join(skills)}. " + " ".join(f"item{rng.randrange(10**5)}" for _ in range(30)) + f" {place}."
        out.append(RawPosting("demo", f"d:{i}", f"{level}{role}", f"Demo Company {i % 40}", text, f"https://example.invalid/demo/{i}", f"{month}-15", place, {}))
    return out
