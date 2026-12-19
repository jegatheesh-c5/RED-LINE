"""Red Line Demo — generate seeded synthetic attendance data.

Generates synthetic attendance data with edge cases (medical leaves,
on-duty, various status codes) for testing and demonstration purposes.
"""

from __future__ import annotations

import csv
import io
import random
from datetime import date, timedelta


def generate_demo_data(
    seed: int = 42,
    students: int = 20,
    days: int = 60,
) -> str:
    """Generate synthetic attendance data and return as CSV string.

    Args:
        seed: Random seed for deterministic output.
        students: Number of students to generate.
        days: Number of days of data (from start date).

    Returns:
        CSV string with attendance data.
    """
    random.seed(seed)

    start_date = date(2024, 9, 2)  # Start of term
    subjects = ["MATH101", "PHYS101", "CHEM101", "ENG101", "HIST101"]

    # Generate student IDs
    student_ids = [f"S{i:03d}" for i in range(1, students + 1)]
    student_names = [
        f"Student {i}" for i in range(1, students + 1)
    ]

    # Generate rows
    rows = []
    for day_offset in range(days):
        current_date = start_date + timedelta(days=day_offset)
        # Skip weekends for simplicity (or include them with no sessions)
        if current_date.weekday() >= 5:
            continue

        for student_id in student_ids:
            student_name = student_names[student_ids.index(student_id)]
            # Each student has 2-5 sessions per week on working days
            num_sessions = random.randint(1, 3)
            for _ in range(num_sessions):
                # Pick a subject
                subject_code = random.choice(subjects)
                subject_name = subject_codes_map.get(subject_code, subject_code)

                # Status: P (present), A (absent), OD (on-duty), ML (medical leave)
                status_weights = [0.6, 0.2, 0.1, 0.1]  # P, A, OD, ML
                status = random.choices(["P", "A", "OD", "ML"], weights=status_weights, k=1)[0]

                rows.append({
                    "student_id": student_id,
                    "student_name": student_name,
                    "date": current_date.isoformat(),
                    "period": f"Period {random.randint(1, 8)}",
                    "subject_code": subject_code,
                    "subject_name": subject_name,
                    "status": status,
                })

    # Write as CSV
    output = io.StringIO()
    if rows:
        writer = csv.DictWriter(
            output,
            fieldnames=[
                "student_id",
                "student_name",
                "date",
                "period",
                "subject_code",
                "subject_name",
                "status",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    return output.getvalue()


# Map subject codes to names (simple mapping)
subject_codes_map: dict[str, str] = {
    "MATH101": "Math",
    "PHYS101": "Physics",
    "CHEM101": "Chemistry",
    "ENG101": "English",
    "HIST101": "History",
}
