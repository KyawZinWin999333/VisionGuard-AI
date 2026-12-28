# Third-party licenses and attribution

**Review date · 28 December 2026**
The portfolio documents a local prototype. This inventory records known sources and outstanding checks. No repository-wide license or authorization to redistribute trained weights is granted here.

## Data credits

| Source and license shown by publisher | Use and modifications |
| --- | --- |
| [Ultralytics Construction-PPE Dataset](https://docs.ultralytics.com/datasets/detect/construction-ppe/), Ultralytics team, November 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | The [training record](../reports/day2_checkpoint.md) identifies the 1,000-image release. The project mapped labels to five classes, checked bounding boxes, grouped duplicate candidates and created a 638/160/202 split. V1 supplied the initial weights for V2-A. |
| [Construction Site Safety v30](https://universe.roboflow.com/roboflow-universe-projects/construction-site-safety/dataset/30), Roboflow Universe Projects, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | The [preparation report](../reports/dataset_preparation_v3.json) records 217 selected external training images, remapped classes and excluded duplicate candidates. This expansion belongs to the V2-C experiment. The recorded V2-A training path uses the original data. |

The primary dataset page also describes later additions. Keep the November release distinct. The local primary export carried a CC BY 4.0 notice. The Day 8 review of the 717-image Roboflow export dated 2024-10-02 found no explicit license or URL in `README.roboflow.txt`. The publisher listing and preparation report provide supporting attribution. Confirm archive identity, local notices including `README.dataset.txt`, source history and any additional rights before distribution. Retain creator credits, links, license notices and changes.

## Software, weights and media

| Item | Evidence and outstanding work |
| --- | --- |
| Ultralytics and YOLO11n | Review [Ultralytics licensing](https://www.ultralytics.com/license) and the exact package terms, including AGPL-3.0 and any applicable enterprise agreement. Establish source availability and notice obligations for the intended use. |
| Selected V2-A checkpoint | Confirm provenance of the initial and fine-tuned weights and applicable model terms separately. A file hash identifies bytes only. Keep weights and training assets outside Git. |
| Python and GPU runtime | Reconcile the [AI lock](../requirements-ai-lock.txt), [backend requirements](../requirements-backend.txt) and private inventory against distributed packages. Review PyTorch, torchvision, OpenCV, tracker dependencies, CUDA components and transitive notices. |
| Browser bundle | The [npm lockfile](../frontend/package-lock.json) has 280 non-root entries including build and optional dependencies. For example, it declares ISC for lucide-react and CC-BY-4.0 for caniuse-lite. Check the actual shipped bundle and original notice files before distributing compiled assets. |
| Images, icons and recordings | Keep evidence of rights to the logo, icons, frontend imagery, plots, demo clips, stills, screenshots, narration and soundtrack. Review identifiable people and third-party material separately from dataset licensing. |

## Distribution decision

Keep raw and processed data, model files, private audit reports, databases and source footage out of the repository. Before any wider distribution, record the exact files, versions, applicable licenses, notices, permissions and outstanding objections. Resolve gaps with the rights holders. Review the [security limits](SECURITY.md) independently.
