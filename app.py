
import os
import uuid
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from werkzeug.utils import secure_filename

from measure import measure_body
from suggestion import suggest_fit

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def create_app():
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key")
    app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "uploads")
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    return app

app = create_app()


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/measure", methods=["GET", "POST"])
def measure_route():
    if request.method == "GET":
        return render_template("test.html")

    # POST
    front = request.files.get("file1")
    side = request.files.get("file2")
    height = request.form.get("height", "").strip()

    # Basic validations
    if not front or not side:
        flash("Please upload both images.", "error")
        return redirect(url_for("measure_route"))
    if not allowed_file(front.filename) or not allowed_file(side.filename):
        flash("Unsupported file type. Please upload PNG/JPG/WEBP.", "error")
        return redirect(url_for("measure_route"))
    try:
        height_cm = float(height)
        if not (120 <= height_cm <= 220):
            raise ValueError()
    except Exception:
        flash("Please enter a realistic height in centimeters (e.g., 165).", "error")
        return redirect(url_for("measure_route"))

    # Save uploads safely with unique names
    uniq = datetime.utcnow().strftime("%Y%m%d%H%M%S") + "-" + uuid.uuid4().hex[:8]
    f1_name = secure_filename(f"front-{uniq}-{front.filename}")
    f2_name = secure_filename(f"side-{uniq}-{side.filename}")
    f1_path = os.path.join(app.config["UPLOAD_FOLDER"], f1_name)
    f2_path = os.path.join(app.config["UPLOAD_FOLDER"], f2_name)
    front.save(f1_path)
    side.save(f2_path)

    # Run measurement
    try:
        measurements = measure_body(f1_path, f2_path, height_cm)
        # measurements is a dict: {"chest": cm, "waist": cm, "hip": cm}
    except Exception as e:
        # In production you'd log the traceback
        flash("We couldn't process the images. Please try different photos with plain backgrounds.", "error")
        return redirect(url_for("measure_route"))

    return render_template("results.html", measurements=measurements, height=height_cm, front=os.path.basename(f1_path), side=os.path.basename(f2_path))


@app.route("/fit", methods=["GET", "POST"])
def fit_route():
    if request.method == "GET":
        return render_template("select.html")

    # POST
    brand = request.form.get("brand")
    garment = request.form.get("garment")
    gender = request.form.get("gender")
    size = request.form.get("size")

    # Convert to numeric ids with safety
    def to_float(v, default=0.0):
        try:
            return float(v)
        except Exception:
            return default

    brand = to_float(brand)
    garment = to_float(garment)
    gender = to_float(gender)
    size = to_float(size)

    # Read last measurements if available (created by measure route), else mock suggest
    # We use a file written by measure.py, falling back to None if not found.
    measurements_file = os.path.join(app.root_path, "uploads", "measurements.txt")
    result = suggest_fit(brand, garment, gender, size, measurements_file)

    # Return a compact JSON for easy integration or render template
    if request.headers.get("Accept", "").lower().startswith("application/json"):
        return jsonify({"message": result})
    return render_template("fit_result.html", message=result)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
