
import csv
import json

from pathlib import Path
from html import escape


ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "experimental_results.csv"
OUTPUT_DIR = ROOT / "analysis"


def load_results():

    with CSV_PATH.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        rows = list(csv.DictReader(file))

    integer_fields = (
        "expected",
        "matched",
        "additional",
        "missed",
        "total_detected",
        "architecture",
        "quality",
        "security",
        "verification_cycles"
    )

    for row in rows:

        for field in integer_fields:
            row[field] = int(row[field])

        value = row["execution_time_seconds"]

        row["execution_time_seconds"] = (
            float(value) if value.strip() else None
        )

        if any(row[field] < 0 for field in integer_fields):
            raise ValueError("Negative experimental count")

        if row["expected"] != row["matched"] + row["missed"]:
            raise ValueError(
                f"Invalid expected count: {row['experiment']}"
            )

        if row["total_detected"] != (
            row["matched"] + row["additional"]
        ):
            raise ValueError(
                f"Invalid detected count: {row['experiment']}"
            )

        if row["total_detected"] != (
            row["architecture"]
            + row["quality"]
            + row["security"]
        ):
            raise ValueError(
                f"Invalid category count: {row['experiment']}"
            )

    return rows


def calculate_metrics(matched, additional, missed):

    precision = (
        matched / (matched + additional)
        if matched + additional
        else None
    )

    recall = (
        matched / (matched + missed)
        if matched + missed
        else None
    )

    denominator = 2 * matched + additional + missed

    f1 = (
        2 * matched / denominator
        if denominator
        else None
    )

    return {
        "precision": precision,
        "recall": recall,
        "f1_score": f1
    }


def summarize(rows):

    matched = sum(row["matched"] for row in rows)
    additional = sum(row["additional"] for row in rows)
    missed = sum(row["missed"] for row in rows)

    return {
        "experiments": len(rows),
        "expected": sum(row["expected"] for row in rows),
        "matched": matched,
        "additional": additional,
        "missed": missed,
        "total_detected": sum(
            row["total_detected"] for row in rows
        ),
        "categories": {
            category: sum(row[category] for row in rows)
            for category in (
                "architecture",
                "quality",
                "security"
            )
        },
        "metrics": calculate_metrics(
            matched, additional, missed
        ),
        "experiments_details": [
            {
                **row,
                "metrics": calculate_metrics(
                    row["matched"],
                    row["additional"],
                    row["missed"]
                )
            }
            for row in rows
        ]
    }


def generate_detection_chart(rows):

    width = 760
    height = 340

    maximum = max(
        1,
        max(row["total_detected"] for row in rows)
    )

    scale = 230 / maximum

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="Arial" fill="#1e293b">',
        '<text x="380" y="28" text-anchor="middle" '
        'font-size="20">Experimental findings</text>',
        '<line x1="55" y1="270" x2="720" y2="270" '
        'stroke="#64748b"/>'
    ]

    for index, row in enumerate(rows):

        x = 85 + index * 130

        matched_height = row["matched"] * scale
        additional_height = row["additional"] * scale

        total_height = matched_height + additional_height

        parts.extend([
            f'<rect x="{x}" '
            f'y="{270 - matched_height}" '
            f'width="65" height="{matched_height}" '
            f'fill="#16a34a"/>',

            f'<rect x="{x}" '
            f'y="{270 - total_height}" '
            f'width="65" height="{additional_height}" '
            f'fill="#f59e0b"/>',

            f'<text x="{x + 32}" '
            f'y="{255 - total_height}" '
            f'text-anchor="middle">'
            f'{row["total_detected"]}</text>',

            f'<text x="{x + 32}" y="292" '
            f'text-anchor="middle">'
            f'{escape(row["experiment"])}</text>'
        ])

    parts.extend([
        '<rect x="240" y="312" width="14" height="14" '
        'fill="#16a34a"/>',
        '<text x="260" y="324">Matched</text>',
        '<rect x="390" y="312" width="14" height="14" '
        'fill="#f59e0b"/>',
        '<text x="410" y="324">Additional</text>',
        '</g></svg>'
    ])

    path = OUTPUT_DIR / "detection_comparison.svg"

    path.write_text(
        "\n".join(parts),
        encoding="utf-8"
    )


def generate_metrics_chart(metrics):

    labels = {
        "precision": "Precision",
        "recall": "Recall",
        "f1_score": "F1-score"
    }

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'width="700" height="260" viewBox="0 0 700 260">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<g font-family="Arial" fill="#1e293b">',
        '<text x="350" y="30" text-anchor="middle" '
        'font-size="20">Global evaluation metrics</text>'
    ]

    for index, (key, label) in enumerate(labels.items()):

        value = metrics[key]
        y = 65 + index * 60

        percentage = (
            f"{value:.2%}" if value is not None else "N/A"
        )

        bar_width = 430 * value if value is not None else 0

        parts.extend([
            f'<text x="20" y="{y + 21}">{label}</text>',

            f'<rect x="130" y="{y}" width="430" '
            f'height="30" rx="5" fill="#e2e8f0"/>',

            f'<rect x="130" y="{y}" width="{bar_width}" '
            f'height="30" rx="5" fill="#2563eb"/>',

            f'<text x="575" y="{y + 21}">'
            f'{percentage}</text>'
        ])

    parts.append('</g></svg>')

    path = OUTPUT_DIR / "evaluation_metrics.svg"

    path.write_text(
        "\n".join(parts),
        encoding="utf-8"
    )


def main():

    rows = load_results()

    summary = summarize(rows)

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = OUTPUT_DIR / "summary.json"

    output_path.write_text(
        json.dumps(
            summary,
            indent=4,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    generate_detection_chart(rows)
    generate_metrics_chart(summary["metrics"])

    print("=" * 60)
    print("EXPERIMENTAL EVALUATION SUMMARY")
    print("=" * 60)

    print("Experiments:", summary["experiments"])
    print("Expected findings:", summary["expected"])
    print("Matched findings:", summary["matched"])
    print("Additional findings:", summary["additional"])
    print("Missed findings:", summary["missed"])
    print("Total detected:", summary["total_detected"])

    print("\nGLOBAL METRICS")

    for name, value in summary["metrics"].items():

        formatted = (
            f"{value:.2%}" if value is not None else "N/A"
        )

        print(f"{name}: {formatted}")

    print("\nGenerated files:")

    for path in sorted(OUTPUT_DIR.iterdir()):
        print("-", path.name)

    print("\nOverall validation: SUCCESS")


if __name__ == "__main__":
    main()
