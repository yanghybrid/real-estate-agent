import pytest
import numpy as np
from PIL import Image
import io
from worker.image_validator import ImageValidator

def create_test_image(color=(255, 255, 255), size=(600, 600), corrupted=False):
    """Helper to create dummy JPEG bytes."""
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    data = buf.getvalue()
    
    if corrupted:
        # Return truncated data
        return data[:len(data)//2]
    return data

def test_valid_image():
    validator = ImageValidator()
    img_bytes = create_test_image(color=(100, 150, 100)) # Natural looking green/grey
    result = validator.validate(img_bytes)
    assert result.valid is True
    assert result.error_message is None

def test_black_image():
    validator = ImageValidator()
    img_bytes = create_test_image(color=(0, 0, 0))
    result = validator.validate(img_bytes)
    assert result.valid is False
    assert "black" in result.error_message.lower()

def test_cyan_image():
    validator = ImageValidator()
    # Cyan: Low Red, High Green, High Blue
    img_bytes = create_test_image(color=(10, 250, 250))
    result = validator.validate(img_bytes)
    assert result.valid is False
    assert "cyan" in result.error_message.lower()

def test_corrupted_image():
    validator = ImageValidator()
    img_bytes = create_test_image(corrupted=True)
    result = validator.validate(img_bytes)
    assert result.valid is False
    # A truncated image might be reported as corrupted OR as having missing bands 
    # depending on how the library handles the partial stream.
    error_msg = result.error_message.lower()
    assert "corrupted" in error_msg or "missing imagery bands" in error_msg

def test_small_image():
    validator = ImageValidator(min_dim=(512, 512))
    img_bytes = create_test_image(size=(100, 100))
    result = validator.validate(img_bytes)
    assert result.valid is False
    assert "dimensions" in result.error_message.lower()

def test_missing_band_horizontal():
    validator = ImageValidator()
    # Create an image with a black horizontal stripe (zero variance row)
    img = Image.new("RGB", (600, 600), color=(255, 255, 255))
    # Draw a black line in the middle
    for x in range(600):
        img.putpixel((x, 300), (0, 0, 0))
    
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    img_bytes = buf.getvalue()
    
    result = validator.validate(img_bytes)
    assert result.valid is False
    assert "horizontal" in result.error_message.lower()
