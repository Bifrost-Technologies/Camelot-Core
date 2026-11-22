"""Bake original DAoC terrain layers into sharper texXX-YY.png tiles.

Uses textures.csv and patchXXYY-NN DDS blend masks. Pillow and numpy required.
The original BMPs are preserved; the UE importer prefers these PNGs.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image


def sample(image, u, v, repeat):
    """Sample pixel-center UVs with bilinear filtering and explicit addressing."""
    h, w = image.shape[:2]
    x, y = u * w - .5, v * h - .5
    ix, iy = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    fx, fy = (x - ix).astype(np.float32)[..., None], (y - iy).astype(np.float32)[..., None]
    if repeat:
        x0, x1, y0, y1 = ix % w, (ix + 1) % w, iy % h, (iy + 1) % h
    else:
        x0, x1 = np.clip(ix, 0, w-1), np.clip(ix+1, 0, w-1)
        y0, y1 = np.clip(iy, 0, h-1), np.clip(iy+1, 0, h-1)
    return ((image[y0, x0] * (1-fx) + image[y0, x1] * fx) * (1-fy)
            + (image[y1, x0] * (1-fx) + image[y1, x1] * fx) * fy)


def prefilter(image, footprint_x, footprint_y):
    """Area-filter source texels to the bake footprint before bilinear lookup.

    Filtering a whole repeating texture keeps the periodic boundary intact.
    Mask/road blending happens afterwards, so layer boundaries stay sharp.
    """
    h, w = image.shape[:2]
    target = (max(1, int(w / max(1, abs(footprint_x)))),
              max(1, int(h / max(1, abs(footprint_y)))))
    if target == (w, h):
        return image
    return np.stack([np.asarray(Image.fromarray(image[:, :, c]).resize(
        target, Image.Resampling.BOX), dtype=np.float32)
        for c in range(image.shape[2])], axis=-1)


def prepare(zone, texture_root, output, tile_size):
    if tile_size not in (256, 512, 1024):
        raise ValueError("Tile size must be 256, 512 or 1024 (atlas up to 8192)")
    texture_files = {p.stem.lower(): p for p in texture_root.iterdir()
                     if p.is_file() and p.suffix.lower() in (".dds", ".png", ".tga", ".bmp")}
    patches = {}
    for row in csv.reader((zone / "textures.csv").open(encoding="utf-8-sig")):
        if len(row) < 11 or not row[0].strip().isdigit():
            continue
        x, y = int(row[0]), int(row[1])
        if float(row[3]) != 0:
            raise ValueError("Rotated terrain layers require an explicit UV convention")
        patches.setdefault((x, y), []).append(row)
    if set(patches) != {(x, y) for y in range(8) for x in range(8)}:
        raise ValueError("Expected a complete 8x8 patch grid")
    textures = {}
    # Resolve all textures and masks before writing any output.
    for (x, y), rows in patches.items():
        for i, row in enumerate(rows):
            if int(row[8]) and row[2].lower() not in textures:
                source = texture_files.get(row[2].lower())
                if not source:
                    raise FileNotFoundError(f"Missing terrain texture {row[2]}")
                with Image.open(source) as image:
                    textures[row[2].lower()] = np.asarray(image.convert("RGB"), dtype=np.float32) / 255
            mask = zone / f"patch{x:02d}{y:02d}-{i//3:02d}.dds"
            if not mask.is_file():
                raise FileNotFoundError(mask)
    output.mkdir(parents=True, exist_ok=True)
    uv = (np.arange(tile_size, dtype=np.float32) + .5) / tile_size
    u, v = np.meshgrid(uv, uv)
    filtered = {}
    report = {"zone": str(zone), "tile_size": tile_size, "atlas_size": tile_size*8,
              "patches": [], "method": "footprint area filtering; sequential RGB blend masks; original tiled/non-tiled layers"}
    for (x, y), rows in sorted(patches.items()):
        result = None
        masks = {}
        for i, row in enumerate(rows):
            if not int(row[8]):
                continue
            repeat = bool(int(row[10]))
            count = math.sqrt(float(row[9])) if repeat else 1
            lu, lv = (u, v) if repeat else ((u+x)/8, (v+y)/8)
            tu, tv = (lu+float(row[4]))*float(row[6])*count, (lv+float(row[5]))*float(row[7])*count
            key = (row[2].lower(), repeat, count, float(row[6]), float(row[7]))
            if key not in filtered:
                source = textures[key[0]]
                uv_factor = count if repeat else 1 / 8
                filtered[key] = prefilter(source,
                    source.shape[1] * uv_factor * float(row[6]) / tile_size,
                    source.shape[0] * uv_factor * float(row[7]) / tile_size)
            color = sample(filtered[key], tu, tv, repeat)
            if result is None:
                result = color
                continue
            if i//3 not in masks:
                with Image.open(zone / f"patch{x:02d}{y:02d}-{i//3:02d}.dds") as image:
                    masks[i//3] = np.asarray(image.convert("RGB").resize((tile_size, tile_size), Image.Resampling.BILINEAR), dtype=np.float32) / 255
            weight = masks[i//3][:, :, i%3:i%3+1]
            result = result*(1-weight) + color*weight
        if result is None:
            raise ValueError(f"No visible layers for patch {x},{y}")
        filename = f"tex{x:02d}-{y:02d}.png"
        Image.fromarray(np.rint(np.clip(result, 0, 1)*255).astype(np.uint8)).save(output / filename)
        report["patches"].append({"x": x, "y": y, "layers": [r[2] for r in rows], "file": filename})
    (output / "terrain-detail.json").write_text(json.dumps(report, indent=2))
    print(f"Baked {len(patches)} original terrain patches at {tile_size}x{tile_size}; atlas {tile_size*8}x{tile_size*8}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zone", required=True, type=Path)
    parser.add_argument("--textures", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--tile-size", type=int, default=1024)
    args = parser.parse_args()
    prepare(args.zone, args.textures, args.output, args.tile_size)
