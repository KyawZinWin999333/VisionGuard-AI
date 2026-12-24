import hashlib
import json
import math
import random
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw" / "construction-ppe"
DEST = ROOT / "data" / "processed" / "construction-ppe-v1"
REPORTS = ROOT / "reports"

SEED = 42
MAX_OVERFLOW = 0.01

TARGET_NAMES = ["Person", "helmet", "vest", "no_helmet", "no_vest"]

with (REPORTS / "dataset_audit.json").open(encoding="utf-8") as f:
    audit = json.load(f)

original_names = {
    int(k): v for k, v in audit["class_names"].items()
}

mapping = {
    old_id: TARGET_NAMES.index(name)
    for old_id, name in original_names.items()
    if name in TARGET_NAMES
}

assert len(mapping) == 5, "Incorrect class mapping"

if DEST.exists():
    raise FileExistsError(f"Processed dataset already exists: {DEST}")

# Verify the original manifest
with (RAW / "manifest.jsonl").open(encoding="utf-8-sig") as f:
    manifest = [json.loads(line) for line in f if line.strip()]

manifest_by_image = {
    f"images/{row['split']}/{row['file']}": row
    for row in manifest
}

if len(manifest_by_image) != len(manifest):
    raise ValueError("Duplicate manifest entries")

records = {}
quarantined = []
repairs = Counter()

print("\n=== CLEANING ANNOTATIONS ===")

for record in audit["images"]:

    relative = record["image"]
    image_path = RAW / relative

    label_path = RAW / relative.replace(
        "images/", "labels/", 1
    )

    label_path = label_path.with_suffix(".txt")

    entry = manifest_by_image.get(relative)

    if entry is None:
        raise ValueError(f"Missing manifest record: {relative}")

    with image_path.open("rb") as f:
        actual_hash = hashlib.file_digest(f, "sha256").hexdigest()

    if actual_hash != entry["sha256"]:
        raise ValueError(f"Manifest hash mismatch: {relative}")

    if actual_hash != record["sha256"]:
        raise ValueError(f"Image changed after audit: {relative}")

    lines = []

    if label_path.exists():
        lines = [
            line.strip()
            for line in label_path.read_text(
                encoding="utf-8-sig"
            ).splitlines()
            if line.strip()
        ]

    if len(lines) != int(entry["annotations"]):
        quarantined.append({
            "image": relative,
            "reason": "Manifest annotation count mismatch"
        })
        continue

    boxes = []
    seen = set()
    local_repairs = Counter()

    try:
        for line in lines:

            parts = line.split()

            if len(parts) != 5:
                raise ValueError("Malformed annotation")

            old_id = int(parts[0])

            if old_id not in original_names:
                raise ValueError("Unknown class ID")

            # Ignore non-priority classes for Version 1
            if old_id not in mapping:
                local_repairs["ignored_other_classes"] += 1
                continue

            x, y, w, h = map(float, parts[1:])

            if not all(math.isfinite(v) for v in (x, y, w, h)):
                raise ValueError("Non-finite coordinates")

            if not (0 <= x <= 1 and 0 <= y <= 1
                    and 0 < w <= 1 and 0 < h <= 1):
                raise ValueError("Invalid bounding box")

            x1, y1 = x - w / 2, y - h / 2
            x2, y2 = x + w / 2, y + h / 2

            overflow = max(
                0, -x1, -y1, x2 - 1, y2 - 1
            )

            # Reject substantial annotation errors
            if overflow > MAX_OVERFLOW:
                raise ValueError("Bounding box overflow exceeds 1%")

            # Clip small overflows
            if overflow > 0:
                x1 = max(0, x1)
                y1 = max(0, y1)
                x2 = min(1, x2)
                y2 = min(1, y2)

                if x2 <= x1 or y2 <= y1:
                    raise ValueError("Empty bounding box")

                x = (x1 + x2) / 2
                y = (y1 + y2) / 2
                w = x2 - x1
                h = y2 - y1

                local_repairs["clipped_boxes"] += 1

            box = (
                mapping[old_id],
                round(x, 8),
                round(y, 8),
                round(w, 8),
                round(h, 8),
            )

            if box in seen:
                local_repairs["removed_duplicate_boxes"] += 1
                continue

            seen.add(box)
            boxes.append(box)

    except ValueError as error:

        quarantined.append({
            "image": relative,
            "reason": str(error)
        })
        continue

    repairs.update(local_repairs)

    records[relative] = {
        "image": relative,
        "original_split": record["split"],
        "boxes": boxes,
    }

# Record manifest images omitted by the image audit
audited_images = {r["image"] for r in audit["images"]}

for relative in sorted(set(manifest_by_image) - audited_images):
    quarantined.append({
        "image": relative,
        "reason": "Missing or unreadable image in audit"
    })

# Group related images to reduce leakage
parent = {name: name for name in audited_images}


def find(name):
    while parent[name] != name:
        parent[name] = parent[parent[name]]
        name = parent[name]
    return name


def union(a, b):
    root_a, root_b = find(a), find(b)
    if root_a != root_b:
        parent[max(root_a, root_b)] = min(root_a, root_b)


for group in audit["exact_duplicates"]:
    for name in group[1:]:
        union(group[0], name)

for pair in audit["near_duplicate_candidates"]:
    union(pair["image_a"], pair["image_b"])

groups = defaultdict(list)

for name, record in records.items():
    groups[find(name)].append(record)

# Original validation remains held out for testing
test_groups = {
    find(name)
    for name in audited_images
    if name.split("/")[1] in ("val", "test")
}

test = []
pool = []

for group_id, members in sorted(groups.items()):
    if group_id in test_groups:
        test.extend(members)
    else:
        pool.append(members)


def class_counts(items):
    return Counter(
        box[0]
        for record in items
        for box in record["boxes"]
    )


# Choose a reproducible, approximately balanced validation split
rng = random.Random(SEED)

pool_images = [record for group in pool for record in group]
total_counts = class_counts(pool_images)

target_val = round(len(pool_images) * 0.20)

best_score = float("inf")
best_train = None
best_val = None

for _ in range(200):

    shuffled = pool.copy()
    rng.shuffle(shuffled)

    candidate_train = []
    candidate_val = []

    for group in shuffled:
        if len(candidate_val) < target_val:
            candidate_val.extend(group)
        else:
            candidate_train.extend(group)

    val_counts = class_counts(candidate_val)
    train_counts = class_counts(candidate_train)

    score = abs(len(candidate_val) - target_val) / max(target_val, 1)

    for class_id in range(len(TARGET_NAMES)):

        target = total_counts[class_id] * 0.20

        score += abs(val_counts[class_id] - target) / max(target, 1)

        if not val_counts[class_id] or not train_counts[class_id]:
            score += 100

    if score < best_score:
        best_score = score
        best_train = candidate_train
        best_val = candidate_val

splits = {
    "train": best_train,
    "val": best_val,
    "test": test
}

# Confirm all classes appear in every split
for split, items in splits.items():

    counts = class_counts(items)

    if not items or any(counts[i] == 0 for i in range(5)):
        raise ValueError(f"Missing images or target classes in {split}")

# Confirm identified duplicate groups do not cross splits
assignment = {
    record["image"]: split
    for split, items in splits.items()
    for record in items
}

for members in groups.values():

    member_splits = {
        assignment[record["image"]]
        for record in members
    }

    if len(member_splits) > 1:
        raise ValueError("Duplicate group crosses dataset splits")

# Write the processed dataset
print("\n=== CREATING PROCESSED DATASET ===")

summary = {}

for split, items in splits.items():

    image_dir = DEST / "images" / split
    label_dir = DEST / "labels" / split

    image_dir.mkdir(parents=True, exist_ok=True)
    label_dir.mkdir(parents=True, exist_ok=True)

    used_names = set()

    for record in items:

        source = RAW / record["image"]

        filename = f"{record['original_split']}_{source.name}"

        if filename in used_names:
            raise ValueError(f"Filename collision: {filename}")

        used_names.add(filename)

        shutil.copy2(source, image_dir / filename)

        label_name = Path(filename).with_suffix(".txt")

        content = "\n".join(
            f"{c} {x:.8f} {y:.8f} {w:.8f} {h:.8f}"
            for c, x, y, w, h in record["boxes"]
        )

        (label_dir / label_name).write_text(
            content, encoding="utf-8"
        )

        record["processed_image"] = f"images/{split}/{filename}"

    counts = class_counts(items)

    summary[split] = {
        "images": len(items),
        "class_counts": {
            TARGET_NAMES[i]: counts[i] for i in range(5)
        }
    }

    print(f"\n{split.upper()}: {len(items)} images")

    for name, count in summary[split]["class_counts"].items():
        print(f"  {name}: {count}")

# Create YOLO dataset configuration
config = {
    "path": DEST.as_posix(),
    "train": "images/train",
    "val": "images/val",
    "test": "images/test",
    "nc": len(TARGET_NAMES),
    "names": dict(enumerate(TARGET_NAMES)),
}

with (DEST / "data.yaml").open("w", encoding="utf-8") as f:
    yaml.safe_dump(config, f, sort_keys=False)

# Preserve attribution
shutil.copy2(RAW / "LICENSE.txt", DEST / "LICENSE.txt")
shutil.copy2(RAW / "README.md", DEST / "SOURCE_README.md")

(DEST / "README.md").write_text(
    "# VisionGuard PPE Dataset V1\n\n"
    "Adapted from Ultralytics Construction-PPE, November 2026.\n"
    "Creator: Ultralytics team.\n"
    "Source: https://docs.ultralytics.com/datasets/detect/construction-ppe\n"
    "License: CC BY 4.0 https://creativecommons.org/licenses/by/4.0/\n\n"
    "Changes: five-class filtering, class remapping, minor box clipping, "
    "quality exclusions and grouped train/validation/test splitting.\n",
    encoding="utf-8"
)

# Create a visual annotation preview from training images
preview_items = random.Random(SEED).sample(
    splits["train"], min(6, len(splits["train"]))
)

canvas = Image.new("RGB", (1280, 1350), "#202020")
draw = ImageDraw.Draw(canvas)

colors = ["white", "lime", "cyan", "red", "orange"]

for index, record in enumerate(preview_items):

    with Image.open(DEST / record["processed_image"]) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")

    image.thumbnail((620, 410))

    offset_x = (index % 2) * 640 + 10
    offset_y = (index // 2) * 450 + 30

    canvas.paste(image, (offset_x, offset_y))

    draw.text(
        (offset_x, offset_y - 20),
        f"Training sample {index + 1}",
        fill="white"
    )

    for class_id, x, y, w, h in record["boxes"]:

        left = offset_x + (x - w / 2) * image.width
        top = offset_y + (y - h / 2) * image.height
        right = offset_x + (x + w / 2) * image.width
        bottom = offset_y + (y + h / 2) * image.height

        draw.rectangle(
            (left, top, right, bottom),
            outline=colors[class_id],
            width=2
        )

        draw.text(
            (left, max(offset_y, top - 12)),
            TARGET_NAMES[class_id],
            fill=colors[class_id]
        )

canvas.save(REPORTS / "annotation_preview.jpg")

# Save final preparation report
report = {
    "seed": SEED,
    "max_overflow": MAX_OVERFLOW,
    "class_mapping": mapping,
    "summary": summary,
    "repairs": dict(repairs),
    "quarantined": quarantined,
    "splits": splits,
    "identified_duplicate_groups_crossing_splits": 0,
}

with (REPORTS / "dataset_preparation.json").open(
    "w", encoding="utf-8"
) as f:
    json.dump(report, f, indent=2)

print("\n=== PREPARATION SUMMARY ===")
print(f"Processed images: {len(records)}")
print(f"Quarantined images: {len(quarantined)}")
print(f"Repairs: {dict(repairs)}")
print("Identified duplicate groups crossing splits: 0")
print(f"Dataset YAML: {DEST / 'data.yaml'}")
print("DATASET PREPARATION COMPLETED")