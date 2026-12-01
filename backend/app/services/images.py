"""Image validation and processing for place photos.

Every upload is decoded and *re-encoded* by Pillow, never stored as received:
  * the real format is detected from the content (JPEG, PNG or WebP only), not from the filename or Content-Type;
  * decompression bombs are refused (pixel limit);
  * orientation from EXIF is applied, then **all metadata (EXIF, GPS location, camera serials) is dropped**;
  * WebP variants are produced for phones and desktops, so visitors never download multi-megabyte originals.
"""

from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.errors import BusinessRuleError

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
# Longest edge per variant. "lg" is the largest copy kept; originals are not stored.
VARIANTS: dict[str, int] = {"sm": 480, "md": 960, "lg": 1600}
MAX_PIXELS = 50_000_000  # ~ 8660 x 5770; larger images are almost certainly mistakes or attacks
MIN_EDGE = 320
WEBP_QUALITY = 80


@dataclass(frozen=True)
class ProcessedImage:
    variants: dict[str, bytes]
    width: int  # of the "lg" variant
    height: int


def process_image(data: bytes, *, max_bytes: int) -> ProcessedImage:
    if len(data) > max_bytes:
        raise BusinessRuleError(f"The file is larger than {max_bytes // (1024 * 1024)} MB.", code="file_too_large")
    try:
        with Image.open(BytesIO(data)) as probe:
            if probe.format not in ALLOWED_FORMATS:
                raise BusinessRuleError("Upload a JPEG, PNG or WebP photo.", code="unsupported_image_type")
            if probe.width * probe.height > MAX_PIXELS:
                raise BusinessRuleError("The image dimensions are too large.", code="image_too_large")
            probe.verify()  # structural check of the whole file
        with Image.open(BytesIO(data)) as opened:
            opened.load()
            image: Image.Image = ImageOps.exif_transpose(opened)  # respect camera orientation first
            if min(image.size) < MIN_EDGE:
                raise BusinessRuleError(
                    f"The image is too small (at least {MIN_EDGE} px on each side).", code="image_too_small"
                )
            # Flatten transparency onto white: photos don't need alpha and WebP-without-alpha is smaller.
            if image.mode in ("RGBA", "LA", "P"):
                rgba = image.convert("RGBA")
                background = Image.new("RGB", rgba.size, (255, 255, 255))
                background.paste(rgba, mask=rgba.getchannel("A"))
                image = background
            elif image.mode != "RGB":
                image = image.convert("RGB")

            variants: dict[str, bytes] = {}
            size = image.size
            for name, edge in VARIANTS.items():
                copy = image.copy()
                copy.thumbnail((edge, edge), Image.Resampling.LANCZOS)  # never upscales
                out = BytesIO()
                copy.save(out, "WEBP", quality=WEBP_QUALITY, method=4)  # no exif= argument: metadata dropped
                variants[name] = out.getvalue()
                if name == "lg":
                    size = copy.size
    except BusinessRuleError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise BusinessRuleError("The file is not a valid image.", code="invalid_image") from None
    return ProcessedImage(variants=variants, width=size[0], height=size[1])
