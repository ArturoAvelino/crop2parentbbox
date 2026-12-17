#!/usr/bin/env python3
"""Update COCO-style JSON files with border-relative bbox coordinates and remapped category."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

try:
    import yaml  # type: ignore[import-untyped]
except ImportError:  # pragma: no cover
    yaml = None


def transform_data(data: dict[str, Any], source_name: str) -> dict[str, Any]:
    images = data.get("images")
    if not isinstance(images, list) or not images:
        raise ValueError(f"{source_name}: missing or empty 'images' list.")

    # Map image_id -> (distance_left_border, distance_top_border)
    border_by_image_id: dict[Any, tuple[int, int]] = {}
    fallback_borders: tuple[int, int] | None = None

    for img in images:
        if not isinstance(img, dict):
            continue
        if "distance_left_border" in img and "distance_top_border" in img:
            borders = (
                int(img["distance_left_border"]),
                int(img["distance_top_border"]),
            )
            if fallback_borders is None:
                fallback_borders = borders
            if "id" in img:
                border_by_image_id[img["id"]] = borders

    if fallback_borders is None:
        raise ValueError(
            f"{source_name}: no image found with 'distance_left_border' and 'distance_top_border'."
        )

    annotations = data.get("annotations")
    if isinstance(annotations, list):
        for ann in annotations:
            if not isinstance(ann, dict):
                continue

            if ann.get("category_id") == 4196:
                ann["category_id"] = 0

            bbox = ann.get("bbox")
            if isinstance(bbox, list) and len(bbox) >= 4:
                image_id = ann.get("image_id")
                left_border, top_border = border_by_image_id.get(image_id, fallback_borders)
                width = int(bbox[2])
                height = int(bbox[3])

                bbox[0] = left_border - width
                bbox[1] = top_border - height

    categories = data.get("categories")
    if isinstance(categories, list):
        for cat in categories:
            if not isinstance(cat, dict):
                continue
            if cat.get("id") == 4196:
                cat["id"] = 0
            if cat.get("name") == "Unclassified":
                cat["name"] = "metazoa"

    return data


def load_config_yaml(config_path: Path) -> tuple[Path, Path]:
    if yaml is None:
        raise RuntimeError(
            "PyYAML is required to read YAML config files. Install it with: pip install pyyaml"
        )
    if not config_path.is_file():
        raise FileNotFoundError(f"Config file does not exist: {config_path}")

    with config_path.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    if not isinstance(cfg, dict):
        raise ValueError(f"Invalid YAML structure in {config_path}: expected a mapping.")

    if "json_input_dir" not in cfg or not cfg["json_input_dir"]:
        raise ValueError(f"Missing 'json_input_dir' in {config_path}.")
    if "json_output_dir" not in cfg or not cfg["json_output_dir"]:
        raise ValueError(f"Missing 'json_output_dir' in {config_path}.")

    return Path(cfg["json_input_dir"]), Path(cfg["json_output_dir"])


def process_directory(input_dir: Path, output_dir: Path, recursive: bool = False) -> None:
    if not input_dir.is_dir():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")

    output_dir.mkdir(parents=True, exist_ok=True)
    pattern = "**/*.json" if recursive else "*.json"
    json_files = sorted(p for p in input_dir.glob(pattern) if p.is_file())

    if not json_files:
        print(f"No .json files found in {input_dir}")
        return

    updated_count = 0
    for src_path in json_files:
        rel_path = src_path.relative_to(input_dir)
        dst_path = output_dir / rel_path
        dst_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            with src_path.open("r", encoding="utf-8") as f:
                raw_data = json.load(f)

            if not isinstance(raw_data, dict):
                raise ValueError(f"{src_path.name}: top-level JSON value is not an object.")

            updated_data = transform_data(raw_data, src_path.name)

            with dst_path.open("w", encoding="utf-8") as f:
                json.dump(updated_data, f, indent=2)
                f.write("\n")

            updated_count += 1
        except Exception as exc:
            print(f"[SKIPPED] {rel_path}: {exc}")

    print(f"Done. Successfully updated {updated_count} of {len(json_files)} JSON file(s).")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Update COCO-style JSON files using a YAML config file or directory paths."
    )
    parser.add_argument(
        "--config",
        type=Path,
        help="Path to YAML config file containing 'json_input_dir' and 'json_output_dir'.",
    )
    parser.add_argument(
        "input_dir",
        nargs="?",
        type=Path,
        help="Optional folder containing source COCO JSON files (used if --config is omitted).",
    )
    parser.add_argument(
        "output_dir",
        nargs="?",
        type=Path,
        help="Optional folder for output JSON files (used if --config is omitted).",
    )
    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        help="Also process JSON files in subdirectories.",
    )
    args = parser.parse_args()

    if args.config is None and (args.input_dir is None or args.output_dir is None):
        parser.error("Provide --config /path/to/config.yaml or both INPUT_DIR and OUTPUT_DIR.")

    return args


def main() -> None:
    args = parse_args()
    if args.config is not None:
        input_dir, output_dir = load_config_yaml(args.config)
    else:
        input_dir, output_dir = args.input_dir, args.output_dir

    assert input_dir is not None and output_dir is not None
    process_directory(input_dir, output_dir, recursive=args.recursive)


if __name__ == "__main__":
    main()