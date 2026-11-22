"""Extract semantic ground weights from the original DAoC patch blend masks."""
import csv
import json
from pathlib import Path
import numpy as np
from PIL import Image


def prepare(zone, output):
    patches = {}
    for row in csv.reader((zone / "textures.csv").open(encoding="utf-8-sig")):
        if len(row) >= 11 and row[0].strip().isdigit():
            patches.setdefault((int(row[0]), int(row[1])), []).append(row)
    if set(patches) != {(x,y) for x in range(8) for y in range(8)}:
        raise ValueError("Incomplete patch grid")
    atlas = np.zeros((1024,1024,4), dtype=np.float32)
    for (x,y), rows in patches.items():
        weights = None
        for i,row in enumerate(rows):
            if not int(row[8]) or not int(row[10]):
                continue  # Overview shading is not a land-cover category.
            name = row[2].lower()
            if "grass" in name or "clover" in name: channel = 0
            elif "sand" in name: channel = 3
            elif any(key in name for key in ("rock", "stone", "cliff")): channel = 2
            elif any(key in name for key in ("mud", "dirt", "soil")): channel = 1
            else: raise ValueError(f"Unmapped terrain layer: {name}")
            layer = np.zeros((128,128,4), dtype=np.float32)
            layer[:,:,channel] = 1
            if weights is None:
                weights = layer
            else:
                with Image.open(zone/f"patch{x:02d}{y:02d}-{i//3:02d}.dds") as mask:
                    amount = np.asarray(mask.convert("RGB"), dtype=np.float32)[:,:,i%3:i%3+1]/255
                weights = weights*(1-amount)+layer*amount
        if weights is None: raise ValueError(f"No tiled layers at {x},{y}")
        atlas[y*128:(y+1)*128,x*128:(x+1)*128] = weights
    output.mkdir(parents=True,exist_ok=True)
    image = Image.fromarray(np.rint(atlas*255).astype(np.uint8), "RGBA")
    image.save(output / "terrain-weights.png")
    grass = image.getchannel("R").resize((512,512), Image.Resampling.BOX)
    # Conservative neighborhood minimum gives roads a small grass-free verge.
    from PIL import ImageFilter
    grass = grass.filter(ImageFilter.MinFilter(3))
    (output / "ground-cover.json").write_text(json.dumps({"width":512,"zone":str(zone),"samples":list(grass.tobytes())}))
    print(f"Prepared enhancement mask for {zone}; grass coverage {(np.asarray(grass) >= 184).mean():.1%}")


if __name__ == "__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zone",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    prepare(args.zone,args.output)
