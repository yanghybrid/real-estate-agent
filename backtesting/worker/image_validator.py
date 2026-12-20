import io
import numpy as np
from PIL import Image, ImageFile
from typing import Tuple
from worker.schemas import ImageQualityMetrics

# Ensure truncated images don't raise an immediate error during load 
# so we can handle them gracefully via the metrics return.
ImageFile.LOAD_TRUNCATED_IMAGES = True

class ImageValidationError(Exception):
    """Base exception for image validation failures."""
    pass

class ImageValidator:
    def __init__(
        self, 
        black_threshold: float = 0.05, 
        cyan_threshold: float = 0.05,
        min_dim: Tuple[int, int] = (512, 512),
        max_size_bytes: int = 10485760
    ):
        self.black_threshold = black_threshold
        self.cyan_threshold = cyan_threshold
        self.min_dim = min_dim
        self.max_size_bytes = max_size_bytes

    def validate(self, image_bytes: bytes) -> ImageQualityMetrics:
        """
        Performs comprehensive validation on the provided JPEG binary data.
        Returns an ImageQualityMetrics object.
        """
        if len(image_bytes) > self.max_size_bytes:
            return ImageQualityMetrics(
                valid=False, 
                black_ratio=0.0, 
                cyan_ratio=0.0, 
                error_message="File size exceeds maximum limit"
            )

        try:
            img = Image.open(io.BytesIO(image_bytes))
            img.verify() # Check if file is corrupted
            
            # Re-open because verify() consumes the stream/file pointer
            img = Image.open(io.BytesIO(image_bytes))
            img = img.convert("RGB")
            
            width, height = img.size
            if width < self.min_dim[0] or height < self.min_dim[1]:
                return ImageQualityMetrics(
                    valid=False, 
                    black_ratio=0.0, 
                    cyan_ratio=0.0, 
                    error_message=f"Dimensions {width}x{height} below minimum {self.min_dim}"
                )

            # Convert to NumPy for efficient pixel analysis
            data = np.array(img)
            
            # 1. Check for completely black images
            # Normalize to 0-1 range for easier thresholding
            norm_data = data / 255.0
            black_pixels = np.sum(np.all(norm_data < self.black_threshold, axis=-1))
            black_ratio = black_pixels / (width * height)

            if black_ratio > 0.95:
                return ImageQualityMetrics(
                    valid=False, 
                    black_ratio=black_ratio, 
                    cyan_ratio=0.0, 
                    error_message="Image is predominantly black"
                )

            # 2. Check for completely cyan images (High Green and Blue, Low Red)
            # Cyan in RGB: R low, G high, B high
            cyan_mask = (norm_data[..., 0] < self.cyan_threshold) & \
                        (norm_data[..., 1] > (1.0 - self.cyan_threshold)) & \
                        (norm_data[..., 2] > (1.0 - self.cyan_threshold))
            cyan_ratio = np.sum(cyan_mask) / (width * height)

            if cyan_ratio > 0.95:
                return ImageQualityMetrics(
                    valid=False, 
                    black_ratio=black_ratio, 
                    cyan_ratio=cyan_ratio, 
                    error_message="Image is predominantly cyan"
                )

            # 3. Check for missing bands (Horizontal/Vertical)
            # We check if any row or column has near-zero variance (uniform color/black)
            row_variances = np.var(data, axis=(1, 2))
            if np.any(row_variances < 1e-3):
                return ImageQualityMetrics(
                    valid=False, 
                    black_ratio=black_ratio, 
                    cyan_ratio=cyan_ratio, 
                    error_message="Detected horizontal missing imagery bands"
                )

            col_variances = np.var(data, axis=(0, 2))
            if np.any(col_variances < 1e-3):
                return ImageQualityMetrics(
                    valid=False, 
                    black_ratio=black_ratio, 
                    cyan_ratio=cyan_ratio, 
                    error_message="Detected vertical missing imagery bands"
                )

            # If all checks pass
            return ImageQualityMetrics(
                valid=True, 
                black_ratio=float(black_ratio), 
                cyan_ratio=float(cyan_ratio)
            )

        except (IOError, SyntaxError) as e:
            return ImageQualityMetrics(
                valid=False, 
                black_ratio=0.0, 
                cyan_ratio=0.0, 
                error_message=f"Corrupted or invalid JPEG: {str(e)}"
            )
        except Exception as e:
            return ImageQualityMetrics(
                valid=False, 
                black_ratio=0.0, 
                cyan_ratio=0.0, 
                error_message=f"Unexpected validation error: {str(e)}"
            )
