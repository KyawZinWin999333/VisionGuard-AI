import shutil
from pathlib import Path
from collections import Counter
import yaml

ROOT = Path(__file__).resolve().parents[1]

SRC = ROOT / "data/processed/construction-ppe-v1"
DEST = ROOT / "data/processed/construction-ppe-v2"

if DEST.exists():
    raise FileExistsError(f"Dataset already exists: {DEST}")

# Preserve the original dataset and exclude cached labels
shutil.copytree(
    SRC,
    DEST,
    ignore=shutil.ignore_patterns("*.cache")
)

image_dir = DEST / "images/train"
label_dir = DEST / "labels/train"

before = Counter()
after = Counter()

added = 0

extensions = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}

images = sorted(
    p for p in image_dir.iterdir()
    if p.is_file() and p.suffix.lower() in extensions
)

for image in images:

    label = label_dir / f"{image.stem}.txt"

    classes = [
        int(line.split()[0])
        for line in label.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    before.update(classes)
    after.update(classes)

    # Oversample images containing no_helmet or no_vest
    if 3 in classes or 4 in classes:

        new_image = image_dir / f"oversample_{image.name}"
        new_label = label_dir / f"oversample_{label.name}"

        shutil.copy2(image, new_image)
        shutil.copy2(label, new_label)

        after.update(classes)
        added += 1

# Update dataset configuration
with (DEST / "data.yaml").open(encoding="utf-8") as f:
    config = yaml.safe_load(f)

config["path"] = DEST.as_posix()

with (DEST / "data.yaml").open("w", encoding="utf-8") as f:
    yaml.safe_dump(config, f, sort_keys=False)

with (DEST / "README.md").open("a", encoding="utf-8") as f:
    f.write(
        "\nV2-B experiment: targeted training-only oversampling. "
        "No new unique images added. Validation and test unchanged.\n"
    )

names = ["Person", "helmet", "vest", "no_helmet", "no_vest"]

print("\n=== DATASET V2 SUMMARY ===")
print(f"Original training images: {len(images)}")
print(f"Additional training copies: {added}")
print(f"Total training images: {len(images) + added}")

for i, name in enumerate(names):
    print(f"{name}: {before[i]} -> {after[i]}")

print(f"\nDataset saved to: {DEST}")
print("DATASET V2 PREPARATION COMPLETED")