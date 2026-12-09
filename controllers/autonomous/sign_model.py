"""Classify candidate sign crops with Mumtoz's notebook export."""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from tensorflow import keras


class SignClassifier:
    def __init__(self):
        folder = Path(__file__).with_name("model")
        settings = json.loads((folder / "settings.json").read_text())
        self.labels = settings["class_names"]
        self.size = (settings["image_width"], settings["image_height"])
        if (settings["color_order"], settings["resize_method"], settings["normalization"]) != (
            "RGB", "bilinear", "divide pixel values by 255.0"
        ):
            raise ValueError("Unsupported notebook preprocessing settings")
        self.model = keras.models.load_model(folder / "sign_cnn.keras", compile=False)
        width, height = self.size
        if (self.model.input_shape != (None, height, width, 3)
                or self.model.output_shape != (None, len(self.labels))
                or sorted(self.labels) != ["background", "left", "right", "stop"]):
            raise ValueError("CNN shapes or class names disagree with the controller settings")

    def classify(self, image):
        boxes = list(proposals(image))
        if not boxes:
            return []
        crops = [image.crop(box).convert("RGB").resize(self.size, Image.Resampling.BILINEAR)
                 for box in boxes]
        batch = np.stack(crops).astype(np.float32) / 255.0
        probabilities = self.model(batch, training=False).numpy()
        return [(self.labels[p.argmax()], float(p.max()), box)
                for p, box in zip(probabilities, boxes)]


def proposals(image):
    """Colour/saturation gate only. CNN assigns the action label."""
    from PIL import ImageDraw, ImageFilter

    # Group saturated regions on a half-resolution grid.
    small = image.resize((image.width // 2, image.height // 2), Image.Resampling.BILINEAR)
    hsv = np.asarray(small.convert("HSV"))
    mask = Image.fromarray(((hsv[:, :, 1] >= 110) & (hsv[:, :, 2] >= 70)).astype("uint8") * 255)
    mask = mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    ys, xs = np.nonzero(np.asarray(mask))
    pixels = mask.load()
    for x, y in zip(xs.tolist(), ys.tolist()):
        if pixels[x, y] != 255:
            continue
        ImageDraw.floodfill(mask, (x, y), 128)
        component = np.asarray(mask) == 128
        yy, xx = np.nonzero(component)
        mask.paste(0, mask=Image.fromarray(component))
        l, t, r, b = 2*xx.min(), 2*yy.min(), 2*(xx.max()+1), 2*(yy.max()+1)
        width, height = r-l, b-t
        if (len(xx) < 15 or min(width, height) < 10 or not 0.35 < width/height < 3
                or l <= 1 or t <= 1 or r >= image.width-1 or b >= image.height-1):
            continue
        pad = max(2, int(.08 * max(width, height)))
        yield tuple(map(int, (max(0, l-pad), max(0, t-pad), min(image.width, r+pad), min(image.height, b+pad))))
