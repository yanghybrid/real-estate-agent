import base64
from pathlib import Path

def encode_image_to_base64(image_path: Path) -> str:
    """Encodes an image file to a base64 string."""
    if not image_path.exists():
        raise FileNotFoundError(f"Image not found at {image_path}")
    
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')
