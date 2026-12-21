import hashlib
from pathlib import Path
from typing import Tuple

from PIL import Image, UnidentifiedImageError
import numpy as np


class ImageValidator:
    """
    Utility class providing basic image validation and analysis functions.

    The methods are intentionally lightweight so they can be used in a
    high‑throughput pipeline without pulling heavy dependencies into the
    worker process.
    """

    def __init__(
        self,
        black_pixel_ratio_threshold: float = 0.5,
        cyan_pixel_ratio_threshold: float = 0.5,
    ) -> None:
        """
        Parameters
        ----------
        black_pixel_ratio_threshold : float, optional
            The maximum allowed ratio of pure‑black pixels before the image is
            considered partially black. Defaults to 0.5.
        cyan_pixel_ratio_threshold : float, optional
            The minimum required ratio of cyan‑like pixels for an image to be
            classified as a cyan image. Defaults to 0.5.
        """
        self.black_pixel_ratio_threshold = black_pixel_ratio_threshold
        self.cyan_pixel_ratio_threshold = cyan_pixel_ratio_threshold

    # --------------------------------------------------------------------- #
    # JPEG validation
    # --------------------------------------------------------------------- #

    def is_valid_jpeg(self, file_path: str | Path) -> bool:
        """
        Verify that a file is a valid JPEG image.

        Parameters
        ----------
        file_path : str | pathlib.Path
            Path to the image file.

        Returns
        -------
        bool
            True if the file can be opened by Pillow and its format is JPEG.
        """
        try:
            with Image.open(file_path) as img:
                return img.format.upper() == "JPEG"
        except (UnidentifiedImageError, OSError):
            return False

    # --------------------------------------------------------------------- #
    # Partial black detection
    # --------------------------------------------------------------------- #

    def _load_image_array(self, file_path: str | Path) -> np.ndarray:
        """
        Load an image into a NumPy array in RGB mode.

        Parameters
        ----------
        file_path : str | pathlib.Path
            Path to the image file.

        Returns
        -------
        numpy.ndarray
            Image data as (H, W, 3) uint8 array.
        """
        with Image.open(file_path) as img:
            rgb = img.convert("RGB")
            return np.array(rgb)

    def is_partial_black(self, file_path: str | Path) -> bool:
        """
        Determine if an image contains a large proportion of pure‑black pixels.

        Parameters
        ----------
        file_path : str | pathlib.Path
            Path to the image file.

        Returns
        -------
        bool
            True if the ratio of black pixels exceeds the configured threshold.
        """
        img_arr = self._load_image_array(file_path)
        height, width, _ = img_arr.shape
        total_pixels = height * width

        # Define a pixel as "black" when all channels are below 10 (on a 0‑255 scale).
        black_pixels = np.all(img_arr < 10, axis=-1)
        ratio = np.sum(black_pixels) / total_pixels
        return ratio > self.black_pixel_ratio_threshold

    # --------------------------------------------------------------------- #
    # Cyan image detection
    # --------------------------------------------------------------------- #

    def is_cyan_image(self, file_path: str | Path) -> bool:
        """
        Detect if an image is predominantly cyan.

        A pixel is considered cyan when its green and blue components are
        significantly higher than red. The threshold can be tuned via the
        ``cyan_pixel_ratio_threshold`` parameter.

        Parameters
        ----------
        file_path : str | pathlib.Path
            Path to the image file.

        Returns
        -------
        bool
            True if the ratio of cyan‑like pixels exceeds the configured
            threshold.
        """
        img_arr = self._load_image_array(file_path)
        height, width, _ = img_arr.shape
        total_pixels = height * width

        r, g, b = img_arr[..., 0], img_arr[..., 1], img_arr[..., 2]
        # Cyan condition: G and B > R + 20 and G ≈ B (within ±15)
        cyan_mask = (
            (g > r + 20) & (b > r + 20) & (np.abs(g - b) < 15)
        )
        ratio = np.sum(cyan_mask) / total_pixels
        return ratio > self.cyan_pixel_ratio_threshold

    # --------------------------------------------------------------------- #
    # Blue image detection
    # --------------------------------------------------------------------- #

    def is_blue_image(self, file_path: str | Path) -> bool:
        """
        Detect if an image is predominantly blue.

        A pixel is considered blue when its blue component dominates the other two.
        """
        img_arr = self._load_image_array(file_path)
        height, width, _ = img_arr.shape
        total_pixels = height * width

        r, g, b = img_arr[..., 0], img_arr[..., 1], img_arr[..., 2]
        blue_mask = (b > r + 30) & (b > g + 30)
        ratio = np.sum(blue_mask) / total_pixels
        return ratio > self.black_pixel_ratio_threshold

    # --------------------------------------------------------------------- #
    # Truncated JPEG detection
    # --------------------------------------------------------------------- #

    def is_truncated_jpeg(self, file_path: str | Path) -> bool:
        """
        Detect if a JPEG image appears truncated by checking for the presence
        of the JPEG end‑of‑image marker (0xFFD9).
        """
        try:
            with open(file_path, "rb") as f:
                data = f.read()
                return b"\xff\xd9" in data[-2:]
        except Exception:
            return False

    # --------------------------------------------------------------------- #
    # Checksum calculation
    # --------------------------------------------------------------------- #

    def checksum(self, file_path: str | Path, algorithm: str = "sha256") -> str:
        """
        Compute a cryptographic hash of the image file.

        Parameters
        ----------
        file_path : str | pathlib.Path
            Path to the image file.
        algorithm : str, optional
            Hash algorithm supported by hashlib. Defaults to 'sha256'.

        Returns
        -------
        str
            Hexadecimal digest string.
        """
        h = hashlib.new(algorithm)
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()
