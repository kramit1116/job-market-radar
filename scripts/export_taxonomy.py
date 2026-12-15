"""Write the taxonomy as JSON for the browser matcher (web/lib/taxonomy.json) and the shared parity corpus."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from radar import skills

ROOT = Path(__file__).resolve().parents[1]

TEXTS = [
    "Senior Backend Engineer. Python, PostgreSQL and Kubernetes.",
    "We write services in Go and run them on Kubernetes with Docker.",
    "Time to go to market with our new product. No programming needed.",
    "R&D engineer, C and C++ for embedded firmware on Linux.",
    "Statistics, R and ggplot2 for analysis. Data science role.",
    "Our Series C funding round closed. Join us.",
    "Rust systems programming, memory safety, tokio and wasm.",
    "Swift and SwiftUI for iOS. Xcode and UIKit.",
    "React, TypeScript and Redux for the frontend. Next.js.",
    "We react quickly to customer feedback.",
    "Ruby on Rails with RSpec. Rails 7.",
    "JavaScript or Java? Not Java Script frameworks, plain Java and Spring Boot.",
    "NoSQL and SQL: MongoDB, MySQL, T-SQL, PL/SQL.",
    "Apache Spark with Scala, Databricks, Airflow and dbt for ETL pipelines.",
    "Spark joy in your workplace.",
    "pandas, NumPy and scikit-learn in Jupyter notebooks, Python 3.",
    "Pandas the animal lives in bamboo forests.",
    "AWS, Amazon Web Services, Terraform and Ansible. GCP or Azure.",
    "Node.js, nodejs, node js and Vue.js with Nuxt.",
    ".NET, ASP.NET and C# (csharp).",
    "Python3/Go/Rust engineer: C/C++ welcome.",
    "Experience with go, rust and r is a plus.",
    "GO DEVELOPER wanted for microservices",
    "Machine learning with PyTorch, TensorFlow and Kafka streaming.",
    "",
    "   ",
    "Résumé: développeur Python — expérience Kubernetes, Docker, café.",
    "Looking for a C-level executive. Level C. Class C.",
    "Vitamin C and Hepatitis C research.",
    "Embedded: C, firmware, RTOS and microcontrollers.",
    "Kafka, kafka, KAFKA; Postgres/PostgreSQL; MySQL & MariaDB.",
    "Docker-compose, docker; k8s and Kubernetes; Helm charts.",
    "Skilled in C++17, C#, F#, Objective-C and Haskell.",
    "Front-end: React hooks, components and UI; back-end: Django, Flask and FastAPI.",
    "Swift programming and the Swift suite of tools; fast like a swift.",
    "Join the R team: R for statistical modelling, SAS and SPSS.",
    "Plan C and option C are not skills; Rust never sleeps; the rust on the car.",
    "Profile: github.com/someone/repo and https://gitlab.com/x. Skills: Python.",
    "Portfolio www.example.com/python-projects; I know Docker.",
    "Backend: Go and TypeScript required; AI/ML experience a plus.",
    "Node.js and ASP.NET with next.js docs at nextjs.dev",
]


def build() -> dict[str, object]:
    tax = skills.default_taxonomy()
    return {"taxonomy_version": tax.version, "matcher_version": skills.MATCHER_VERSION, "cases": [{"text": t, "skills": skills.extract(t, tax)} for t in TEXTS]}


def main() -> None:
    import yaml as _y

    data = _y.safe_load(skills.TAXONOMY_PATH.read_text())
    (ROOT / "web/lib/taxonomy.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    (ROOT / "tests/fixtures").mkdir(exist_ok=True)
    (ROOT / "tests/fixtures/matcher_corpus.json").write_text(json.dumps(build(), ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    assert yaml
    main()
