import hashlib
import json
import math
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import yaml
from PIL import Image, ImageOps


ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "raw" / "construction-ppe"
REPORTS = ROOT / "reports"

REPORTS.mkdir(exist_ok=True)

EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}

# Load original class definitions
with (DATASET / "data.yaml").open(encoding="utf-8-sig") as f:
    config = yaml.safe_load(f)

names = config["names"]

if isinstance(names, list):
    names = dict(enumerate(names))
else:
    names = {int(k): v for k, v in names.items()}

print("\n=== DATASET CONFIGURATION ===")
for class_id, name in sorted(names.items()):
    print(f"{class_id}: {name}")

# Verify licensing and metadata
license_text = (DATASET / "LICENSE.txt").read_text(
    encoding="utf-8-sig"
)

readme = (DATASET / "README.md").read_text(
    encoding="utf-8-sig"
)

print("\n=== LICENSE ===")
print("\n".join(license_text.splitlines()[:8]))

with (DATASET / "manifest.jsonl").open(encoding="utf-8-sig") as f:
    manifest = [json.loads(line) for line in f if line.strip()]

print(f"\nManifest records: {len(manifest)}")

if manifest:
    print("Manifest sample:")
    print(json.dumps(manifest[0], indent=2, ensure_ascii=True))

# Initialize audit records
class_counts = defaultdict(Counter)
split_stats = {}
issues = []
image_records = []
hash_groups = defaultdict(list)


def perceptual_hash(image):
    """Compute a 64-bit difference hash for near-duplicate detection."""
    gray = image.convert("L").resize(
        (9, 8), Image.Resampling.LANCZOS
    )

    pixels = list(gray.getdata())

    result = 0

    for row in range(8):
        for col in range(8):
            index = row * 9 + col
            result = (result << 1) | int(
                pixels[index] > pixels[index + 1]
            )

    return result


print("\n=== ANALYZING DATASET ===")

for split in ("train", "val", "test"):

    image_dir = DATASET / "images" / split
    label_dir = DATASET / "labels" / split

    if not image_dir.exists():
        print(f"{split}: Not found")
        continue

    images = sorted(
        p for p in image_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in EXTENSIONS
    )

    labels = set(label_dir.rglob("*.txt"))
    expected_labels = set()

    stats = Counter()
    stats["images"] = len(images)
    stats["labels"] = len(labels)

    for image_path in images:

        relative_path = image_path.relative_to(image_dir)

        label_path = label_dir / relative_path.with_suffix(".txt")
        expected_labels.add(label_path)

        filename = image_path.relative_to(DATASET).as_posix()

        # Check image readability and hashes
        try:
            with image_path.open("rb") as f:
                sha256 = hashlib.file_digest(f, "sha256").hexdigest()

            with Image.open(image_path) as image:
                image = ImageOps.exif_transpose(image)
                image.load()
                width, height = image.size
                dhash = perceptual_hash(image)

        except Exception as error:
            stats["corrupt_images"] += 1
            issues.append(f"Unreadable image: {filename}: {error}")
            continue

        hash_groups[sha256].append(filename)

        record = {
            "image": filename,
            "split": split,
            "width": width,
            "height": height,
            "sha256": sha256,
            "dhash": dhash,
            "boxes": [],
        }

        image_records.append(record)

        if not label_path.exists():
            stats["missing_labels"] += 1
            issues.append(f"Missing label: {filename}")
            continue

        lines = label_path.read_text(
            encoding="utf-8-sig"
        ).splitlines()

        lines = [line.strip() for line in lines if line.strip()]

        if not lines:
            stats["empty_labels"] += 1

        seen_boxes = set()

        for line_number, line in enumerate(lines, start=1):

            try:
                parts = line.split()

                if len(parts) != 5:
                    raise ValueError("Expected five values")

                class_id = int(parts[0])
                x, y, w, h = map(float, parts[1:])

                if class_id not in names:
                    raise ValueError("Unknown class ID")

                if not all(math.isfinite(v) for v in (x, y, w, h)):
                    raise ValueError("Non-finite coordinates")

                if not (0 <= x <= 1 and 0 <= y <= 1):
                    raise ValueError("Invalid box center")

                if not (0 < w <= 1 and 0 < h <= 1):
                    raise ValueError("Invalid box dimensions")

                box = (class_id, x, y, w, h)

                if box in seen_boxes:
                    stats["duplicate_annotations"] += 1
                    issues.append(
                        f"Duplicate annotation: {filename}:{line_number}"
                    )
                    continue

                seen_boxes.add(box)

                if (
                    x - w / 2 < -0.000001
                    or y - h / 2 < -0.000001
                    or x + w / 2 > 1.000001
                    or y + h / 2 > 1.000001
                ):
                    stats["out_of_bounds_boxes"] += 1
                    issues.append(
                        f"Out-of-bounds box: {filename}:{line_number}"
                    )

                class_counts[split][class_id] += 1
                stats["valid_annotations"] += 1
                record["boxes"].append(box)

            except ValueError as error:
                stats["invalid_annotations"] += 1
                issues.append(
                    f"{filename}:{line_number}: {error}"
                )

    orphan_labels = labels - expected_labels
    stats["orphan_labels"] = len(orphan_labels)

    for label in sorted(orphan_labels):
        issues.append(f"Orphan label: {label.relative_to(DATASET)}")

    split_stats[split] = dict(stats)

    print(f"\n--- {split.upper()} ---")

    for key, value in stats.items():
        print(f"{key}: {value}")


# Display class distributions
print("\n=== CLASS DISTRIBUTION ===")

print(f"{'Class':<18} {'Train':>8} {'Val':>8} {'Test':>8} {'Total':>8}")

for class_id, name in sorted(names.items()):

    train = class_counts["train"][class_id]
    val = class_counts["val"][class_id]
    test = class_counts["test"][class_id]

    print(
        f"{name:<18} {train:>8} {val:>8} "
        f"{test:>8} {train + val + test:>8}"
    )


# Exact duplicate detection
exact_duplicates = [
    group for group in hash_groups.values()
    if len(group) > 1
]

cross_split_exact = [
    group for group in exact_duplicates
    if len({path.split("/")[1] for path in group}) > 1
]


# Near-duplicate candidates using Hamming distance
near_duplicates = []

for first, second in combinations(image_records, 2):

    if first["sha256"] == second["sha256"]:
        continue

    distance = (first["dhash"] ^ second["dhash"]).bit_count()

    if distance <= 5:
        near_duplicates.append({
            "image_a": first["image"],
            "image_b": second["image"],
            "distance": distance,
            "cross_split": first["split"] != second["split"],
        })

cross_split_near = [
    pair for pair in near_duplicates
    if pair["cross_split"]
]

print("\n=== DUPLICATE ANALYSIS ===")
print(f"Exact duplicate groups: {len(exact_duplicates)}")
print(f"Cross-split exact duplicate groups: {len(cross_split_exact)}")
print(f"Near-duplicate candidate pairs: {len(near_duplicates)}")
print(f"Cross-split near-duplicate candidates: {len(cross_split_near)}")

print("\n=== AUDIT ISSUES ===")
print(f"Total issues: {len(issues)}")

for issue in issues[:10]:
    print(issue)


# Save reproducible audit report
report = {
    "dataset_config": config,
    "dataset_readme": readme,
    "license": license_text,
    "manifest_records": len(manifest),
    "manifest_sample": manifest[0] if manifest else None,
    "class_names": names,
    "split_statistics": split_stats,
    "class_distribution": {
        split: dict(counts)
        for split, counts in class_counts.items()
    },
    "exact_duplicates": exact_duplicates,
    "cross_split_exact_duplicates": cross_split_exact,
    "near_duplicate_candidates": near_duplicates,
    "cross_split_near_duplicate_candidates": cross_split_near,
    "issues": issues,
    "images": image_records,
}

report_path = REPORTS / "dataset_audit.json"

with report_path.open("w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False)

print(f"\nAudit report saved to: {report_path}")
print("DATASET AUDIT COMPLETED")