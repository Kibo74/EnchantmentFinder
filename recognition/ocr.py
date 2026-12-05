
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageOps
import pytesseract


if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    RESOURCE_DIR = Path(sys._MEIPASS)
else:
    APP_DIR = Path(__file__).resolve().parent.parent
    RESOURCE_DIR = APP_DIR

TESSERACT_DIR = RESOURCE_DIR / "resource" / "tesseract"

pytesseract.pytesseract.tesseract_cmd = str(
    TESSERACT_DIR / "tesseract.exe"
)

TESSDATA_DIR = TESSERACT_DIR / "tessdata"

pytesseract.pytesseract.tesseract_env = {
    "TESSDATA_PREFIX": str(TESSDATA_DIR)
}


def otsu_threshold(image):
    histogram = np.asarray(image.histogram(), dtype=np.float64)
    total = histogram.sum()

    intensity = np.arange(256)
    weight_background = np.cumsum(histogram)
    sum_background = np.cumsum(histogram * intensity)

    weight_foreground = total - weight_background
    sum_total = sum_background[-1]

    denominator = weight_background * weight_foreground
    denominator[denominator == 0] = 1

    variance = (
        (sum_total * weight_background - sum_background * total) ** 2
        / denominator
    )

    variance[weight_foreground == 0] = 0

    return int(np.argmax(variance))


def read_text(image, preprocess=False, language="eng"):
    try:
        # Convert the screenshot to grayscale.
        if len(image.shape) == 3 and image.shape[2] == 4:
            # MSS provides BGRA.
            rgb = image[:, :, [2, 1, 0]]
            gray = Image.fromarray(rgb).convert("L")

        elif len(image.shape) == 3:
            # Preserve the previous BGR-to-grayscale behavior.
            rgb = image[:, :, ::-1]
            gray = Image.fromarray(rgb).convert("L")

        else:
            gray = Image.fromarray(image).convert("L")

        ocr_image = gray

        if preprocess:
            # Enlarge while preserving pixel edges.
            enlarged = gray.resize(
                (gray.width * 3, gray.height * 3),
                Image.Resampling.NEAREST
            )

            # Inverted Otsu thresholding.
            threshold = otsu_threshold(enlarged)

            processed = enlarged.point(
                lambda pixel: 255 if pixel <= threshold else 0
            )

            # Add a 15-pixel white border.
            ocr_image = ImageOps.expand(
                processed,
                border=15,
                fill=255
            )

        return pytesseract.image_to_string(
            ocr_image,
            lang=language,
            config=(
                "--psm 7 --oem 3 "
                "-c load_system_dawg=0 "
                "-c load_freq_dawg=0"
            ),
            timeout=2
        ).strip()

    except RuntimeError:
        return ""
