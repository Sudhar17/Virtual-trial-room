
import cv2
import mediapipe as mp
from PIL import Image

# This function is a cleaned and slightly safer version of your original `measure`.
# It returns a dict with measurements in cm and stores a compact copy to uploads/measurements.txt.
def measure_body(front_path, side_path, height_cm):
    original_height = float(height_cm)

    def mask_and_body(filepath):
        change_bg_segment = mp.solutions.selfie_segmentation.SelfieSegmentation(model_selection=1)
        sample_img = cv2.imread(filepath)
        if sample_img is None:
            raise ValueError("Image could not be read.")
        RGB = cv2.cvtColor(sample_img, cv2.COLOR_BGR2RGB)
        result = change_bg_segment.process(RGB)
        binary_mask = (result.segmentation_mask > 0.9).tolist()

        # get image size
        img = Image.open(filepath)
        width, height = img.width, img.height

        # find margins and crop logical body area from mask
        col1 = width
        col2 = width
        for row in binary_mask:
            count = 0
            for px in row:
                if px:
                    break
                count += 1
            if col1 > count:
                col1 = count
        for row in binary_mask:
            count = 0
            for px in row[::-1]:
                if px:
                    break
                count += 1
            if col2 > count:
                col2 = count

        body = []
        for row in binary_mask:
            if True in row:
                body.append([1 if x else 0 for x in row[col1:(width - col2)]])

        rows = len(body) - 1
        cols = len(body[0]) - 1
        return body, rows, cols

    # Front image measurements (A)
    bodyA, rowsA, colsA = mask_and_body(front_path)

    # inseam calculation (keep original approach)
    inseam = 0
    for j in range(((int(colsA/2)) - 50), ((int(colsA/2)) + 51)):
        i = rowsA
        count = 0
        while i >= 0:
            if bodyA[i][j] == 1:
                break
            else:
                count += 1
            i -= 1
        if inseam < count:
            inseam = count

    heightA = rowsA
    ratio = 2.02 if (inseam + 57) <= (heightA / 2) else 1.6
    waist = heightA / ratio
    uphalf = heightA - waist
    temp = uphalf / 2.25
    if temp >= 170:
        if ratio <= 2:
            shoulder = (temp + 152) / 2
        else:
            shoulder = (temp + 170) / 2
    else:
        shoulder = (temp + 170) / 2
    chest = shoulder + 57
    if ratio >= 2:
        hip = waist - 28
    else:
        hip = waist - 57
    waist = heightA - int(waist)
    shoulder = int(shoulder)
    chest = int(chest)
    hip = heightA - int(hip)

    # compute widths near key rows (front A)
    def width_at_row(body, cols, row, window=100, prefer_min=False):
        i = row - window
        best = (cols if prefer_min else 0)
        while i < (row + window) and i >= 0 and i < len(body):
            j = int(cols/2)
            k = 0
            l = 0
            while j < cols and body[i][j] == 1:
                k += 1
                j += 1
            j = int(cols/2)
            while j >= 0 and body[i][j] == 1:
                l += 1
                j -= 1
            length = k + l - 4
            if prefer_min:
                if best > length:
                    best = length
            else:
                if best < length:
                    best = length
            i += 1
        return best

    waistA = width_at_row(bodyA, colsA, waist, prefer_min=True) * (original_height / rowsA)
    hipA   = width_at_row(bodyA, colsA, hip,   prefer_min=False) * (original_height / rowsA)
    shoulderlength = width_at_row(bodyA, colsA, shoulder, prefer_min=False)
    chestA = shoulderlength * (original_height / rowsA)

    # Side image measurements (B)
    bodyB, rowsB, colsB = mask_and_body(side_path)
    hipB_row = max(0, min(rowsB-1, 689))
    waistB_row = max(0, min(rowsB-1, hipB_row - 57))
    chestB_row = max(0, min(rowsB-1, 238))

    waistB = width_at_row(bodyB, colsB, waistB_row, prefer_min=True) * (original_height / rowsB)
    hipB   = width_at_row(bodyB, colsB, hipB_row,   prefer_min=False) * (original_height / rowsB)
    chestB = width_at_row(bodyB, colsB, chestB_row, prefer_min=False) * (original_height / rowsB)

    # Combine front/side via geometric mean of radii approx (original logic kept)
    import math
    A = [chestA/2, waistA/2, hipA/2]
    B = [chestB/2, waistB/2, hipB/2]
    C = []
    for i in range(3):
        x = 2 * math.pi * math.sqrt((A[i]*A[i] + B[i]*B[i]) / 2.0)
        C.append(x)

    measurements = {
        "chest": round(C[0], 1),
        "waist": round(C[1], 1),
        "hip":   round(C[2], 1)
    }

    # Persist a compact copy for the fit recommender
    try:
        folder = os.path.dirname(front_path)
        with open(os.path.join(folder, "measurements.txt"), "w") as f:
            f.write(f"{measurements['chest']} {measurements['waist']} {measurements['hip']}")
    except Exception:
        pass

    return measurements
