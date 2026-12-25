import hashlib
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image


@dataclass
class ValidationResult:
    valid: bool
    error_message: str | None = None


class ImageValidator:
    def __init__(self, min_dim=(256, 256)):
        self.min_dim = min_dim

    @staticmethod
    def _decode(source):
        with Image.open(
            BytesIO(source) if isinstance(source, bytes) else source
        ) as img:
            if img.format != "JPEG" or img.width * img.height > 20000000:
                raise ValueError("Unsupported image")
            return np.asarray(img.convert("RGB"))

    def validate(self, source):
        try:
            pixels = self._decode(source)
        except (OSError, ValueError, Image.DecompressionBombError):
            return ValidationResult(False, "corrupted or unsupported JPEG")
        h, w = pixels.shape[:2]
        if w < self.min_dim[0] or h < self.min_dim[1]:
            return ValidationResult(False, "small dimensions")
        r, g, b = pixels.transpose(2, 0, 1)
        for color, mask in (
            ("black", (r <= 12) & (g <= 12) & (b <= 12)),
            ("cyan", (r < 25) & (g > 230) & (b > 230)),
            ("blue", (r < 25) & (g < 25) & (b > 230)),
        ):
            for axis, label in ((1, "horizontal"), (0, "vertical")):
                if (mask.mean(axis=axis) > 0.99).any():
                    return ValidationResult(False, f"{label} {color} band")
            # Dense 16px blocks avoid treating scattered shadows as missing tiles.
            tiles = mask[: h // 16 * 16, : w // 16 * 16].reshape(
                h // 16, 16, w // 16, 16
            )
            if (tiles.mean(axis=(1, 3)) > 0.98).mean() >= 0.01:
                return ValidationResult(False, f"partial {color} tile")
        return ValidationResult(True)

    def is_valid_jpeg(self, path):
        return self.validate(path).valid

    def is_partial_black(self, path):
        return "black" in (self.validate(path).error_message or "")

    def is_cyan_image(self, path):
        return "cyan" in (self.validate(path).error_message or "")

    def is_blue_image(self, path):
        return "blue" in (self.validate(path).error_message or "")

    def is_truncated_jpeg(self, path):
        return "corrupted" in (self.validate(path).error_message or "")

    def checksum(self, path, algorithm="sha256"):
        return hashlib.new(algorithm, Path(path).read_bytes()).hexdigest()
