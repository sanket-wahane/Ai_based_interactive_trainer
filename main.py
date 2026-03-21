from flask import Flask, render_template, url_for, request, redirect, flash, session, Response
from flask_mysqldb import MySQL
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from typing import Optional
from dotenv import load_dotenv
from groq import Groq
import json
import os
import time
import os
import cv2
import numpy as np
from ultralytics import YOLO


# Load .env and override system vars
load_dotenv(override=True)

# Initialize Flask
app = Flask(__name__)
app.secret_key = "india"

# Initialize Groq Client
client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

# ---------------- FOLDERS ---------------- #
UPLOAD_FOLDER = 'static/uploads'
OUTPUT_FOLDER = 'static/outputs'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['OUTPUT_FOLDER'] = OUTPUT_FOLDER

# ---------------- MODEL ---------------- #
model = YOLO("yolov8n-pose.pt")

# ---------------- GLOBALS (For Live) ---------------- #
live_counter = 0
live_stage = "up"


# ---------------- ANGLE FUNCTION ---------------- #
def calculate_angle(a, b, c):
    a, b, c = np.array(a), np.array(b), np.array(c)
    radians = np.arctan2(c[1] - b[1], c[0] - b[0]) - np.arctan2(a[1] - b[1], a[0] - b[0])
    angle = np.abs(radians * 180.0 / np.pi)
    if angle > 180:
        angle = 360 - angle
    return angle


# ---------------- PUSHUP LOGIC ---------------- #
def process_pushup(kpts, conf, stage, counter):
    angle = 0
    body_angle = 0

    l_vis = conf[5] > 0.3 and conf[7] > 0.3 and conf[9] > 0.3
    r_vis = conf[6] > 0.3 and conf[8] > 0.3 and conf[10] > 0.3

    if l_vis:
        angle = calculate_angle(kpts[5], kpts[7], kpts[9])
        body_angle = calculate_angle(kpts[5], kpts[11], kpts[15])
    elif r_vis:
        angle = calculate_angle(kpts[6], kpts[8], kpts[10])
        body_angle = calculate_angle(kpts[6], kpts[12], kpts[16])
    else:
        return stage, counter, 0

    if body_angle > 140:
        if angle < 90:
            stage = "down"
        if angle > 160 and stage == "down":
            stage = "up"
            counter += 1

    return stage, counter, angle


# ---------------- SQUAT LOGIC (FIXED FOR LIVE & UPLOAD) ---------------- #
def process_squat(kpts, conf, stage, counter):
    angle = 0

    # Keypoints: Hip(11,12), Knee(13,14), Ankle(15,16)
    l_vis = conf[11] > 0.3 and conf[13] > 0.3 and conf[15] > 0.3
    r_vis = conf[12] > 0.3 and conf[14] > 0.3 and conf[16] > 0.3

    if l_vis:
        angle = calculate_angle(kpts[11], kpts[13], kpts[15])
    elif r_vis:
        angle = calculate_angle(kpts[12], kpts[14], kpts[16])
    else:

        return stage, counter, 0


    if angle < 105:  # Depth threshold
        stage = "down"

    if angle > 160 and stage == "down":  # Stand up threshold
        stage = "up"
        counter += 1

    return stage, counter, angle


# ---------------- LIVE CAMERA ---------------- #
def gen_frames(ex_type):
    global live_counter, live_stage
    live_counter = 0
    live_stage = "up"

    cap = cv2.VideoCapture(0)
    while True:
        success, frame = cap.read()
        if not success: break

        # Webcam settings
        frame = cv2.resize(frame, (640, 480))
        frame = cv2.flip(frame, 1)  # Optional: Mirror view

        results = model.track(frame, persist=True, verbose=False)
        current_angle = 0

        if results[0].keypoints is not None and len(results[0].keypoints.xyn) > 0:
            kpts = results[0].keypoints.xyn[0]
            conf = results[0].keypoints.conf[0]

            if ex_type == "pushup":
                live_stage, live_counter, current_angle = process_pushup(kpts, conf, live_stage, live_counter)
            else:
                live_stage, live_counter, current_angle = process_squat(kpts, conf, live_stage, live_counter)

        annotated = results[0].plot()

        # UI Overlay for Live Feed
        cv2.rectangle(annotated, (10, 10), (350, 100), (0, 0, 0), -1)
        cv2.putText(annotated, f"LIVE {ex_type.upper()}", (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(annotated, f"COUNT: {live_counter}", (20, 70), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 3)
        cv2.putText(annotated, f"STAGE: {live_stage}", (180, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

        ret, buffer = cv2.imencode('.jpg', annotated)
        yield (b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')

    cap.release()




# MySQL Config
app.config["MYSQL_HOST"] = "localhost"
app.config["MYSQL_USER"] = "root"
app.config["MYSQL_PASSWORD"] = "root"
app.config["MYSQL_DB"] = "diet_planner_db"
app.config["MYSQL_CURSORCLASS"] = "DictCursor"

mysql = MySQL(app)


def _allowed_image(filename: str) -> bool:
    ext = os.path.splitext(filename.lower())[1]
    return ext in {".png", ".jpg", ".jpeg", ".webp"}


def _require_login():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    return None


def _normalize_text_list(raw: Optional[str]) -> list[str]:
    if not raw:
        return []
    parts = [p.strip().lower() for p in raw.replace(";", ",").split(",")]
    return [p for p in parts if p]


def _generate_suggested_diet(profile: Optional[dict], bmi: Optional[float], bmi_category: Optional[str]) -> Optional[dict]:
    if not profile:
        return None

    if not bmi_category:
        return None

    diet_pref = (profile.get("diet_preference") or "").strip()
    activity = (profile.get("activity_level") or "").strip()
    allergies_raw = (profile.get("allergies") or "").strip()
    allergies = set(_normalize_text_list(allergies_raw))

    allow_eggs = diet_pref in {"Eggetarian", "Non-Vegetarian"}
    allow_dairy = diet_pref in {"Vegetarian", "Eggetarian", "Non-Vegetarian"}
    is_vegan = diet_pref == "Vegan"

    def _filter_diet_rules(items: list[str]) -> list[str]:
        out: list[str] = []
        for it in items:
            low = it.lower()
            if not allow_eggs and "egg" in low:
                continue
            if not allow_dairy and any(x in low for x in {"milk", "curd", "yogurt", "paneer", "lassi"}):
                continue
            if is_vegan and any(x in low for x in {"chicken", "fish"}):
                continue
            out.append(it)
        return out

    def _filter_allergens(items: list[str]) -> list[str]:
        out: list[str] = []
        for it in items:
            low = it.lower()
            if any(a in low for a in allergies):
                continue
            out.append(it)
        return out

    def _filter_items(items: list[str]) -> list[str]:
        return _filter_allergens(_filter_diet_rules(items))

    if bmi_category == "Underweight":
        objective = "Healthy Weight Gain"
        calorie_band = "Higher calories with protein + healthy fats"
        focus = ["Add calorie-dense healthy foods", "Protein in every meal", "Strength training supportive meals"]
        avoid = ["Skipping meals", "Only salads/low-cal meals", "Too much tea/coffee instead of meals"]
        snacks = [
            "Banana + peanut butter",
            "Trail mix (nuts + raisins)",
            "Smoothie (milk/curd + oats + fruit)",
        ]
    elif bmi_category == "Normal":
        objective = "Lean Maintenance"
        calorie_band = "Balanced calories with high-quality foods"
        focus = ["Balanced plate", "Fiber + protein", "Hydration + consistent meal timing"]
        avoid = ["Frequent sugary drinks", "Late-night heavy meals", "Ultra-processed snacks"]
        snacks = [
            "Fruit + curd/yogurt",
            "Roasted chana",
            "Sprouts chaat",
        ]
    elif bmi_category == "Overweight":
        objective = "Fat Loss"
        calorie_band = "Moderate deficit with high protein + fiber"
        focus = ["Protein + fiber for fullness", "Walk after meals", "Limit added sugar"]
        avoid = ["Fried foods", "Sugary desserts daily", "Large portions of refined carbs"]
        snacks = [
            "Buttermilk / chaas",
            "Cucumber + carrot sticks",
            "Roasted makhana",
        ]
    else:
        objective = "Fat Loss (Joint-Friendly)"
        calorie_band = "Gentle deficit; focus on satiety and consistency"
        focus = ["Portion control", "Low-oil cooking", "Daily walking + strength basics"]
        avoid = ["Sugary beverages", "Deep fried snacks", "Late-night high-carb meals"]
        snacks = [
            "Unsweetened lassi / yogurt",
            "Soup bowl (veg)",
            "Roasted chana / makhana",
        ]

    protein_sources = {
        "Vegetarian": ["Paneer", "Daal", "Chole/Rajma", "Curd/Yogurt"],
        "Eggetarian": ["Eggs", "Paneer", "Daal", "Curd/Yogurt"],
        "Non-Vegetarian": ["Eggs", "Chicken", "Fish", "Daal"],
        "Vegan": ["Tofu", "Soy chunks", "Daal", "Chickpeas"],
    }.get(diet_pref, ["Daal", "Chole/Rajma", "Curd/Yogurt"])

    carb_sources = ["Roti (whole wheat)", "Brown rice", "Oats", "Millets (jowar/bajra)"]
    veg_sources = ["Seasonal vegetables", "Salad bowl", "Leafy greens", "Mixed veg sabzi"]
    fat_sources = ["Olive/mustard oil (limited)", "Nuts", "Seeds", "Avocado (optional)"]

    if activity in {"Active", "Moderate"}:
        workout_tip = "Add 1 extra protein serving post-workout (within 1–2 hours)."
    else:
        workout_tip = "Start with 20–30 min walking daily; keep meals protein-forward for fullness."

    breakfast = _filter_items([
        "Oats porridge + fruit",
        "Poha/upma with peanuts (optional)",
        "Veg omelette (if eggs allowed)",
        "Besan chilla + mint chutney",
    ])

    lunch = _filter_items([
        "2 roti + dal + salad",
        "Rice + rajma/chole + salad",
        "Millet roti + mixed veg + curd",
    ])

    dinner = _filter_items([
        "Soup + paneer/tofu + salad",
        "2 roti + veg sabzi + protein",
        "Khichdi (moong dal) + salad",
    ])

    suggested = {
        "objective": objective,
        "calorie_band": calorie_band,
        "bmi": bmi,
        "bmi_category": bmi_category,
        "diet_preference": diet_pref,
        "activity_level": activity,
        "highlights": focus,
        "avoid": avoid,
        "workout_tip": workout_tip,
        "macro_focus": {
            "protein": protein_sources,
            "carbs": carb_sources,
            "veggies": veg_sources,
            "healthy_fats": fat_sources,
        },
        "day_plan": {
            "breakfast": breakfast[:3] if breakfast else [],
            "mid_snack": _filter_items(snacks)[:3],
            "lunch": lunch[:3] if lunch else [],
            "evening_snack": _filter_items(["Green tea (optional)", "Fruit bowl", "Roasted chana/makhana"])[:3],
            "dinner": dinner[:3] if dinner else [],
        },
    }

    if allergies_raw:
        suggested["allergy_note"] = f"Avoid: {allergies_raw}"

    return suggested


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        if not email or not password:
            flash("Please enter email and password", "danger")
            return redirect(url_for("login"))

        cursor = mysql.connection.cursor()
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()

        if not user:
            flash("Account not found", "danger")
            return redirect(url_for("login"))

        if not check_password_hash(user["password_hash"], password):
            flash("Incorrect password", "danger")
            return redirect(url_for("login"))

        # Login success → session
        session["user_id"] = user["id"]
        session["user_name"] = user["first_name"]
        session["user_email"] = user["email"]
        session["profile_image"] = user.get("profile_image")

        flash("Login successful", "success")
        return redirect(url_for("user_dashboard"))

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        first_name = request.form.get("first_name")
        last_name = request.form.get("last_name")
        phone = request.form.get("phone_number")
        email = request.form.get("email")
        password = request.form.get("password")
        age = request.form.get("age")
        gender = request.form.get("gender")
        height = request.form.get("height_cm")
        weight = request.form.get("weight_kg")
        terms = request.form.get("terms")

        # Basic validation
        if not all([first_name, last_name, email, password]):
            flash("Please fill all required fields", "danger")
            return redirect(url_for("register"))

        cursor = mysql.connection.cursor()

        # Check if email already exists
        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        existing_user = cursor.fetchone()

        if existing_user:
            flash("Email already registered. Please login.", "warning")
            return redirect(url_for("login"))

        password_hash = generate_password_hash(password)

        cursor.execute("""
            INSERT INTO users (
                first_name, last_name, phone_number, email,
                password_hash, age, gender, height_cm, weight_kg, terms_accepted
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            first_name,
            last_name,
            phone,
            email,
            password_hash,
            age or None,
            gender or None,
            height or None,
            weight or None,
            True if terms else False
        ))

        mysql.connection.commit()
        cursor.close()

        flash("Account created successfully! Please login.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/user_dashboard")
def user_dashboard():
    guard = _require_login()
    if guard:
        return guard
    return render_template("user/user_dashboard.html")


@app.route('/diet_planner', methods=['GET', 'POST'])
def diet_planner():
    guard = _require_login()
    if guard:
        return guard
    user_id = session.get("user_id")

    profile = None
    bmi = None
    bmi_category = None
    history = []

    if user_id:
        cursor = mysql.connection.cursor()
        try:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS diet_planner_profiles (
                    user_id INT NOT NULL PRIMARY KEY,
                    age INT NULL,
                    height_cm FLOAT NULL,
                    weight_kg FLOAT NULL,
                    diet_preference VARCHAR(64) NULL,
                    activity_level VARCHAR(64) NULL,
                    allergies TEXT NULL,
                    bmi FLOAT NULL,
                    bmi_category VARCHAR(32) NULL,
                    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS diet_planner_profile_history (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,

                    age INT NULL,
                    height_cm FLOAT NULL,
                    weight_kg FLOAT NULL,
                    diet_preference VARCHAR(64) NULL,
                    activity_level VARCHAR(64) NULL,
                    allergies TEXT NULL,
                    bmi FLOAT NULL,
                    bmi_category VARCHAR(32) NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_user_created (user_id, created_at)
                )
                """
            )
            mysql.connection.commit()
        except Exception:
            mysql.connection.rollback()
            app.logger.exception("Diet Planner history table ensure failed")
        finally:
            cursor.close()

    if request.method == 'POST':
        profile = {
            "age": request.form.get("age", "").strip(),
            "height_cm": request.form.get("height_cm", "").strip(),
            "weight_kg": request.form.get("weight_kg", "").strip(),
            "diet_preference": request.form.get("diet_preference", "").strip(),
            "activity_level": request.form.get("activity_level", "").strip(),
            "allergies": request.form.get("allergies", "").strip(),
        }

        if profile.get("diet_preference"):
            session["diet_preference"] = profile["diet_preference"]

        try:
            height_cm = float(profile["height_cm"]) if profile["height_cm"] else 0.0
            weight_kg = float(profile["weight_kg"]) if profile["weight_kg"] else 0.0
            height_m = height_cm / 100.0
            if height_m > 0 and weight_kg > 0:
                bmi = round(weight_kg / (height_m * height_m), 1)
        except ValueError:
            bmi = None

        if bmi is not None:
            if bmi < 18.5:
                bmi_category = "Underweight"
            elif bmi < 25:
                bmi_category = "Normal"
            elif bmi < 30:
                bmi_category = "Overweight"
            else:
                bmi_category = "Obese"

        if user_id:
            try:
                age_val = int(profile["age"]) if profile.get("age") else None
            except ValueError:
                age_val = None

            try:
                height_val = float(profile["height_cm"]) if profile.get("height_cm") else None
            except ValueError:
                height_val = None

            try:
                weight_val = float(profile["weight_kg"]) if profile.get("weight_kg") else None
            except ValueError:
                weight_val = None

            allergies_text = (profile.get("allergies") or "").strip()
            allergies_json = json.dumps([allergies_text]) if allergies_text else None

            cursor = mysql.connection.cursor()
            try:
                cursor.execute(
                    """
                    INSERT INTO diet_planner_profiles (
                        user_id, age, height_cm, weight_kg,
                        diet_preference, activity_level, allergies,
                        bmi, bmi_category
                    )
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON DUPLICATE KEY UPDATE
                        age = VALUES(age),
                        height_cm = VALUES(height_cm),
                        weight_kg = VALUES(weight_kg),
                        diet_preference = VALUES(diet_preference),
                        activity_level = VALUES(activity_level),
                        allergies = VALUES(allergies),
                        bmi = VALUES(bmi),
                        bmi_category = VALUES(bmi_category)
                    """,
                    (
                        user_id,
                        age_val,
                        height_val,
                        weight_val,
                        profile.get("diet_preference") or None,
                        profile.get("activity_level") or None,
                        allergies_json,
                        bmi,
                        bmi_category,
                    ),
                )
                cursor.execute(
                    """
                    INSERT INTO diet_planner_profile_history (
                        user_id, age, height_cm, weight_kg,
                        diet_preference, activity_level, allergies,
                        bmi, bmi_category
                    )
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (
                        user_id,
                        age_val,
                        height_val,
                        weight_val,
                        profile.get("diet_preference") or None,
                        profile.get("activity_level") or None,
                        allergies_json,
                        bmi,
                        bmi_category,
                    ),
                )
                mysql.connection.commit()
                flash("Diet Planner profile saved.", "success")
                return redirect(url_for("diet_planner"))
            except Exception as e:
                mysql.connection.rollback()
                app.logger.exception("Diet Planner profile save failed")
                flash(f"Diet Planner profile save failed: {e}", "danger")
            finally:
                cursor.close()

    if user_id:
        cursor = mysql.connection.cursor()
        try:
            cursor.execute(
                """
                SELECT age, height_cm, weight_kg, diet_preference, activity_level,
                       allergies, bmi, bmi_category, updated_at
                FROM diet_planner_profiles
                WHERE user_id = %s
                ORDER BY updated_at DESC
                LIMIT 1
                """,
                (user_id,),
            )
            row = cursor.fetchone()
            if row:
                allergies_display = ""
                raw_allergies = row.get("allergies")
                if raw_allergies:
                    try:
                        parsed = json.loads(raw_allergies)
                        if isinstance(parsed, list):
                            allergies_display = ", ".join([str(x).strip() for x in parsed if str(x).strip()])
                        else:
                            allergies_display = str(parsed)
                    except Exception:
                        allergies_display = str(raw_allergies)

                profile = {
                    "age": row.get("age") if row.get("age") is not None else "",
                    "height_cm": row.get("height_cm") if row.get("height_cm") is not None else "",
                    "weight_kg": row.get("weight_kg") if row.get("weight_kg") is not None else "",
                    "diet_preference": row.get("diet_preference") or "",
                    "activity_level": row.get("activity_level") or "",
                    "allergies": allergies_display,
                    "updated_at": row.get("updated_at"),
                }
                bmi = row.get("bmi")
                bmi_category = row.get("bmi_category")
        finally:
            cursor.close()

    if user_id:
        cursor = mysql.connection.cursor()
        try:
            cursor.execute(
                """
                SELECT age, height_cm, weight_kg, diet_preference, activity_level,
                       allergies, bmi, bmi_category, created_at
                FROM diet_planner_profile_history
                WHERE user_id = %s
                ORDER BY created_at DESC
                LIMIT 20
                """,
                (user_id,),
            )
            rows = cursor.fetchall() or []
            for r in rows:
                allergies_display = ""
                raw_allergies = r.get("allergies")
                if raw_allergies:
                    try:
                        parsed = json.loads(raw_allergies)
                        if isinstance(parsed, list):
                            allergies_display = ", ".join([str(x).strip() for x in parsed if str(x).strip()])
                        else:
                            allergies_display = str(parsed)
                    except Exception:
                        allergies_display = str(raw_allergies)

                history.append({
                    "age": r.get("age"),
                    "height_cm": r.get("height_cm"),
                    "weight_kg": r.get("weight_kg"),
                    "diet_preference": r.get("diet_preference"),
                    "activity_level": r.get("activity_level"),
                    "allergies": allergies_display,
                    "bmi": r.get("bmi"),
                    "bmi_category": r.get("bmi_category"),
                    "created_at": r.get("created_at"),
                })
        except Exception:
            app.logger.exception("Diet Planner history fetch failed")
        finally:
            cursor.close()

    suggested_diet = _generate_suggested_diet(profile, bmi, bmi_category)

    return render_template(
        "user/meal_planner.html",
        profile=profile,
        bmi=bmi,
        bmi_category=bmi_category,
        history=history,
        suggested_diet=suggested_diet,
    )


@app.route('/base', methods=['GET', 'POST'])
def user_base():
    return render_template("user/user_base.html")


@app.route('/meal_planner', methods=['GET', 'POST'])
def meal_planner():
    return diet_planner()


@app.route('/profile', methods=['GET', 'POST'])
def profile():
    guard = _require_login()
    if guard:
        return guard

    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()

    session["profile_image"] = user.get("profile_image") if user else None

    cursor.execute(
        """
        SELECT age, height_cm, weight_kg, bmi, bmi_category, diet_preference, activity_level
        FROM diet_planner_profiles
        WHERE user_id = %s
        ORDER BY updated_at DESC
        LIMIT 1
        """,
        (user_id,),
    )
    diet_profile = cursor.fetchone()
    cursor.close()

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        phone_number = request.form.get("phone_number", "").strip()
        age = request.form.get("age", "").strip()
        gender = request.form.get("gender", "").strip()
        height_cm = request.form.get("height_cm", "").strip()
        weight_kg = request.form.get("weight_kg", "").strip()

        new_image_rel = None
        upload = request.files.get("profile_image")
        if upload and upload.filename:
            if not _allowed_image(upload.filename):
                flash("Please upload a valid image (png/jpg/jpeg/webp).", "danger")
                return redirect(url_for("profile"))

            safe_name = secure_filename(upload.filename)
            ext = os.path.splitext(safe_name)[1].lower()
            filename = f"u{user_id}_{int(time.time())}{ext}"
            upload_dir = os.path.join(app.root_path, "static", "uploads", "profile")
            os.makedirs(upload_dir, exist_ok=True)
            upload_path = os.path.join(upload_dir, filename)
            upload.save(upload_path)
            new_image_rel = f"uploads/profile/{filename}"

        try:
            age_val = int(age) if age else None
        except ValueError:
            age_val = None

        try:
            height_val = float(height_cm) if height_cm else None
        except ValueError:
            height_val = None

        try:
            weight_val = float(weight_kg) if weight_kg else None
        except ValueError:
            weight_val = None

        cursor = mysql.connection.cursor()
        try:
            if new_image_rel is not None:
                cursor.execute(
                    """
                    UPDATE users
                    SET first_name=%s, last_name=%s, phone_number=%s,
                        age=%s, gender=%s, height_cm=%s, weight_kg=%s,
                        profile_image=%s
                    WHERE id=%s
                    """,
                    (
                        first_name or user.get("first_name"),
                        last_name or user.get("last_name"),
                        phone_number or user.get("phone_number"),
                        age_val,
                        gender or None,
                        height_val,
                        weight_val,
                        new_image_rel,
                        user_id,
                    ),
                )
            else:
                cursor.execute(
                    """
                    UPDATE users
                    SET first_name=%s, last_name=%s, phone_number=%s,
                        age=%s, gender=%s, height_cm=%s, weight_kg=%s
                    WHERE id=%s
                    """,
                    (
                        first_name or user.get("first_name"),
                        last_name or user.get("last_name"),
                        phone_number or user.get("phone_number"),
                        age_val,
                        gender or None,
                        height_val,
                        weight_val,
                        user_id,
                    ),
                )

            mysql.connection.commit()

            session["user_name"] = first_name or session.get("user_name")
            if new_image_rel is not None:
                session["profile_image"] = new_image_rel
            flash("Profile updated.", "success")
        except Exception as e:
            mysql.connection.rollback()
            app.logger.exception("Profile update failed")
            flash(f"Profile update failed: {e}", "danger")
        finally:
            cursor.close()

        return redirect(url_for("profile"))

    return render_template("user/profile.html", user=user, diet_profile=diet_profile)


@app.route('/workout', methods=['GET'])
def workout():
    guard = _require_login()
    if guard:
        return guard

    user_id = session.get("user_id")
    bmi_category = None
    activity_level = None

    if user_id:
        cursor = mysql.connection.cursor()
        try:
            cursor.execute("""
                SELECT bmi_category, activity_level
                FROM diet_planner_profiles
                WHERE user_id = %s
                ORDER BY updated_at DESC
                LIMIT 1
            """, (user_id,))
            row = cursor.fetchone()
            if row:
                bmi_category = row.get("bmi_category")
                activity_level = row.get("activity_level")
        finally:
            cursor.close()

    # ---------------- HOME WORKOUT PLANS ---------------- #

    plans = {
        "Underweight": {
            "today": {
                "title": "Home Strength Builder",
                "time": "5:00 PM",
                "duration": "45 minutes",
                "level": "Beginner",
                "emoji": "🏠",
                "subtitle": "Bodyweight strength training at home.",
                "exercises": [
                    {"name": "Bodyweight Squats", "detail": "4 sets × 12 reps"},
                    {"name": "Push-ups", "detail": "3 sets × 12 reps"},
                    {"name": "Lunges", "detail": "3 sets × 10 reps each leg"},
                ],
            },
            "cards": [
                {"tag": "Cardio", "title": "Zumba Session", "meta": "20 min • fun", "emoji": "💃"},
                {"tag": "Recovery", "title": "Stretch & Mobility", "meta": "15 min • gentle", "emoji": "🧘"},
            ],
            "week": []
        },

        "Normal": {
            "today": {
                "title": "Full Body Home Workout",
                "time": "5:00 PM",
                "duration": "40 minutes",
                "level": "Intermediate",
                "emoji": "💪",
                "subtitle": "No equipment needed.",
                "exercises": [
                    {"name": "Push-ups", "detail": "4 sets × 15 reps"},
                    {"name": "Bodyweight Squats", "detail": "4 sets × 15 reps"},
                    {"name": "Plank", "detail": "3 rounds × 45 sec"},
                ],
            },
            "cards": [],
            "week": []
        },

        "Overweight": {
            "today": {
                "title": "Fat-Loss Home Circuit",
                "time": "6:00 PM",
                "duration": "35 minutes",
                "level": "Beginner",
                "emoji": "🔥",
                "subtitle": "Low-impact home workout.",
                "exercises": [
                    {"name": "Bodyweight Squats", "detail": "3 sets × 12 reps"},
                    {"name": "Wall Push-ups", "detail": "3 sets × 10 reps"},
                    {"name": "March in Place", "detail": "3 rounds × 60 sec"},
                ],
            },
            "cards": [],
            "week": []
        },

        "Obese": {
            "today": {
                "title": "Gentle Home Starter",
                "time": "6:30 PM",
                "duration": "25 minutes",
                "level": "Beginner",
                "emoji": "🌿",
                "subtitle": "Joint-friendly home workout.",
                "exercises": [
                    {"name": "Seated March", "detail": "3 rounds × 60 sec"},
                    {"name": "Wall Push-ups", "detail": "3 sets × 10 reps"},
                    {"name": "Standing Side Steps", "detail": "3 rounds × 60 sec"},
                ],
            },
            "cards": [],
            "week": []
        },
    }

    plan = plans.get(bmi_category) if bmi_category else plans["Normal"]

    # ---------------- STABLE HOME WORKOUT MEDIA ---------------- #

    exercise_media = {
        "push-ups": {
            "image_url": "https://images.unsplash.com/photo-1599058917765-3d66d4dd6e6f?auto=format&fit=crop&w=900&q=80",
            "video_url": "https://www.youtube.com/results?search_query=push+ups+at+home"
        },
        "bodyweight squats": {
            "image_url": "https://images.unsplash.com/photo-1599058917212-d750089bc07e?auto=format&fit=crop&w=900&q=80",
            "video_url": "https://www.youtube.com/results?search_query=bodyweight+squat+at+home"
        },
        "lunges": {
            "image_url": "https://images.unsplash.com/photo-1571019613454-1cb2f99b2d8b?auto=format&fit=crop&w=900&q=80",
            "video_url": "https://www.youtube.com/results?search_query=lunges+at+home"
        },
        "plank": {
            "image_url": "https://images.unsplash.com/photo-1554284126-aa88f22d8b74?auto=format&fit=crop&w=900&q=80",
            "video_url": "https://www.youtube.com/results?search_query=plank+exercise+at+home"
        },
        "wall push-ups": {
            "image_url": "https://images.unsplash.com/photo-1594737625785-c4e9f9a2b805?auto=format&fit=crop&w=900&q=80",
            "video_url": "https://www.youtube.com/results?search_query=wall+push+ups+at+home"
        },
        "march in place": {
            "image_url": "https://images.unsplash.com/photo-1594736797933-d0401ba2fe65?auto=format&fit=crop&w=900&q=80",
            "video_url": "https://www.youtube.com/results?search_query=march+in+place+exercise"
        },
        "seated march": {
            "image_url": "https://images.unsplash.com/photo-1594737625785-c4e9f9a2b805?auto=format&fit=crop&w=900&q=80",
            "video_url": "https://www.youtube.com/results?search_query=seated+march+exercise"
        },
        "standing side steps": {
            "image_url": "https://images.unsplash.com/photo-1594736797933-d0401ba2fe65?auto=format&fit=crop&w=900&q=80",
            "video_url": "https://www.youtube.com/results?search_query=side+steps+exercise"
        }
    }

    fallback_image = "https://images.unsplash.com/photo-1517836357463-d25dfeac3438?auto=format&fit=crop&w=900&q=80"

    if plan and plan.get("today") and plan["today"].get("exercises"):
        for ex in plan["today"]["exercises"]:
            key = ex["name"].lower()
            media = exercise_media.get(key)

            ex["image_url"] = media["image_url"] if media else fallback_image
            ex["video_url"] = media["video_url"] if media else \
                f"https://www.youtube.com/results?search_query={key.replace(' ','+')}+home+workout"

    return render_template(
        "user/workout.html",
        bmi_category=bmi_category,
        activity_level=activity_level,
        workout_plan=plan,
    )


@app.route('/recipes', methods=['GET', 'POST'])
def recipes():
    guard = _require_login()
    if guard:
        return guard

    diet_preference = session.get("diet_preference")

    all_recipes = [
        {
            "name": "Paneer Veg Bowl",
            "diet": "Vegetarian",
            "ingredients": ["paneer", "rice", "broccoli", "bell pepper", "onion", "tomato"],
            "time_min": 20,
            "kcal": 520,
            "image_url": "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=800&h=500&fit=crop",
            "description": "A quick high-protein bowl with paneer, rice and veggies.",
            "steps": [
                "Boil or steam rice and keep aside.",
                "Saute onion and bell pepper for 2-3 minutes.",
                "Add broccoli and cook until tender.",
                "Add paneer cubes, salt and spices; toss for 2-3 minutes.",
                "Serve the sauteed mix over rice with tomato on top.",
            ],
        },
        {
            "name": "Vegetable Oats Upma",
            "diet": "Vegetarian",
            "ingredients": ["oats", "onion", "carrot", "peas", "mustard seeds", "curry leaves"],
            "time_min": 15,
            "kcal": 360,
            "image_url": "https://images.unsplash.com/photo-1504754524776-759b368d7246?w=800&h=500&fit=crop",
            "description": "Light and filling oats upma with veggies.",
            "steps": [
                "Dry roast oats for 2 minutes and keep aside.",
                "Temper mustard seeds and curry leaves in a pan.",
                "Saute onion; add carrot and peas and cook 3-4 minutes.",
                "Add water, salt and bring to a boil.",
                "Add oats, mix well and cook until fluffy.",
            ],
        },
        {
            "name": "Curd Rice Bowl",
            "diet": "Vegetarian",
            "ingredients": ["rice", "curd", "cucumber", "cumin", "ginger", "curry leaves"],
            "time_min": 10,
            "kcal": 390,
            "image_url": "https://images.unsplash.com/photo-1604908812869-7b9df2d8511c?w=800&h=500&fit=crop",
            "description": "Comforting curd rice with simple tempering.",
            "steps": [
                "Mix cooked rice with curd and a little salt.",
                "Add chopped cucumber and grated ginger.",
                "Temper cumin and curry leaves; pour over rice.",
                "Mix and serve chilled or at room temperature.",
            ],
        },
        {
            "name": "Chickpea Salad",
            "diet": "Vegan",
            "ingredients": ["chickpea", "cucumber", "tomato", "onion", "lemon", "olive oil"],
            "time_min": 15,
            "kcal": 380,
            "image_url": "https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=800&h=500&fit=crop",
            "description": "Refreshing salad with lemon-olive dressing.",
            "steps": [
                "Rinse boiled chickpeas and drain well.",
                "Chop cucumber, tomato and onion.",
                "Mix everything in a bowl.",
                "Add lemon juice, olive oil, salt and pepper.",
                "Rest 5 minutes and serve chilled.",
            ],
        },
        {
            "name": "Tofu Veg Stir Fry",
            "diet": "Vegan",
            "ingredients": ["tofu", "broccoli", "bell pepper", "soy sauce", "garlic", "ginger"],
            "time_min": 18,
            "kcal": 420,
            "image_url": "https://images.unsplash.com/photo-1540189549336-e6e99c3679fe?w=800&h=500&fit=crop",
            "description": "Crispy tofu with veggies in a quick soy-garlic sauce.",
            "steps": [
                "Pat tofu dry and cube it.",
                "Saute garlic and ginger for 30 seconds.",
                "Add tofu; cook until golden.",
                "Add broccoli and bell pepper; stir fry 4-5 minutes.",
                "Add soy sauce, toss and serve.",
            ],
        },
        {
            "name": "Peanut Veg Noodles",
            "diet": "Vegan",
            "ingredients": ["noodles", "peanut butter", "soy sauce", "garlic", "carrot", "cabbage"],
            "time_min": 20,
            "kcal": 510,
            "image_url": "https://images.unsplash.com/photo-1585032226651-759b368d7246?w=800&h=500&fit=crop",
            "description": "Creamy peanut-sauce noodles with crunchy vegetables.",
            "steps": [
                "Boil noodles and drain.",
                "Mix peanut butter, soy sauce, water and minced garlic.",
                "Saute carrot and cabbage 2-3 minutes.",
                "Add noodles and peanut sauce; toss well.",
                "Serve warm.",
            ],
        },
        {
            "name": "Egg Bhurji Wrap",
            "diet": "Eggetarian",
            "ingredients": ["egg", "onion", "tomato", "capsicum", "tortilla"],
            "time_min": 12,
            "kcal": 410,
            "image_url": "https://images.unsplash.com/photo-1525351484163-7529414344d8?w=800&h=500&fit=crop",
            "description": "Spicy Indian-style scrambled egg wrap.",
            "steps": [
                "Saute onion and capsicum for 2 minutes.",
                "Add tomato and cook until soft.",
                "Beat eggs with salt; pour into pan and scramble.",
                "Warm tortilla and fill with egg bhurji.",
                "Roll and serve.",
            ],
        },
        {
            "name": "Veggie Omelette",
            "diet": "Eggetarian",
            "ingredients": ["egg", "onion", "tomato", "spinach", "cheese"],
            "time_min": 10,
            "kcal": 330,
            "image_url": "https://images.unsplash.com/photo-1551218808-94e220e084d2?w=800&h=500&fit=crop",
            "description": "Quick omelette with veggies and a little cheese.",
            "steps": [
                "Beat eggs with salt and pepper.",
                "Saute onion and tomato for 1-2 minutes.",
                "Add spinach; pour eggs over.",
                "Cook on low, add cheese and fold.",
                "Serve hot.",
            ],
        },
        {
            "name": "Egg Fried Rice",
            "diet": "Eggetarian",
            "ingredients": ["egg", "rice", "soy sauce", "garlic", "spring onion", "carrot"],
            "time_min": 15,
            "kcal": 470,
            "image_url": "https://images.unsplash.com/photo-1604908177453-746cbf3a8b80?w=800&h=500&fit=crop",
            "description": "Fast fried rice with scrambled eggs and veggies.",
            "steps": [
                "Heat oil; saute garlic and carrot for 1-2 minutes.",
                "Add beaten egg and scramble.",
                "Add cooked rice and soy sauce.",
                "Toss on high flame 2 minutes.",
                "Top with spring onion and serve.",
            ],
        },
        {
            "name": "Chicken Rice Bowl",
            "diet": "Non-Vegetarian",
            "ingredients": ["chicken", "rice", "soy sauce", "garlic", "ginger"],
            "time_min": 25,
            "kcal": 450,
            "image_url": "https://images.unsplash.com/photo-1604908176997-125f25cc6f3d?w=800&h=500&fit=crop",
            "description": "Simple soy-garlic chicken served with rice.",
            "steps": [
                "Cook rice and keep aside.",
                "Saute garlic and ginger for 30 seconds.",
                "Add chicken pieces and cook until done.",
                "Add soy sauce and toss for 1 minute.",
                "Serve over rice.",
            ],
        },
        {
            "name": "Garlic Chicken Salad",
            "diet": "Non-Vegetarian",
            "ingredients": ["chicken", "lettuce", "cucumber", "lemon", "garlic", "olive oil"],
            "time_min": 18,
            "kcal": 340,
            "image_url": "https://images.unsplash.com/photo-1551218808-94e220e084d2?w=800&h=500&fit=crop",
            "description": "Light chicken salad with lemon-garlic dressing.",
            "steps": [
                "Pan-sear chicken with salt and garlic until cooked.",
                "Slice chicken and rest 2 minutes.",
                "Toss lettuce and cucumber with olive oil and lemon.",
                "Add chicken on top and serve.",
            ],
        },
        {
            "name": "Fish Tikka Plate",
            "diet": "Non-Vegetarian",
            "ingredients": ["fish", "curd", "lemon", "spices", "onion"],
            "time_min": 30,
            "kcal": 480,
            "image_url": "https://images.unsplash.com/photo-1553621042-f6e147245754?w=800&h=500&fit=crop",
            "description": "Yogurt-marinated fish tikka with spices.",
            "steps": [
                "Mix curd, lemon, salt and spices.",
                "Marinate fish for 15-20 minutes.",
                "Grill or pan-sear fish until cooked.",
                "Serve with sliced onion and lemon.",
            ],
        },
    ]

    def allowed_diets(pref: Optional[str]):
        known = {"Vegetarian", "Vegan", "Eggetarian", "Non-Vegetarian"}
        if not pref:
            return known

        normalized = pref.strip().lower()
        if normalized == "non vegetarian":
            normalized = "non-vegetarian"
        if normalized == "nonveg":
            normalized = "non-vegetarian"

        for k in known:
            if k.lower() == normalized:
                return {k}

        return known

    raw = request.form.get("ingredients") if request.method == "POST" else request.args.get("ingredients", "")
    user_ingredients = {i.strip().lower() for i in raw.split(",") if i.strip()}

    diets_allowed = allowed_diets(diet_preference)
    results = []

    for recipe in all_recipes:
        if recipe["diet"] not in diets_allowed:
            continue

        recipe_ings = {i.strip().lower() for i in recipe["ingredients"]}

        matched = sorted(recipe_ings & user_ingredients)
        missing = sorted(recipe_ings - user_ingredients)

        if not user_ingredients:
            match_percent = 0
        else:
            match_percent = int(round((len(matched) / len(recipe_ings)) * 100))

        if user_ingredients and match_percent == 0:
            continue

        enriched = dict(recipe)
        enriched.update({
            "match_percent": match_percent,
            "matched_ingredients": matched,
            "missing_ingredients": missing,
            "matched_count": len(matched),
            "missing_count": len(missing),
        })

        results.append(enriched)

    results.sort(
        key=lambda r: (
            r["match_percent"],
            r["matched_count"],
            -r["missing_count"],
        ),
        reverse=True,
    )

    return render_template(
        "user/recipes.html",
        diet_preference=diet_preference,
        ingredients=sorted(user_ingredients),
        recipes=results,
    )


@app.route("/expert-talk", methods=["GET"])
def expert_talk():
    guard = _require_login()
    if guard:
        return guard

    return render_template("user/expert_talk.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/api/expert-chat", methods=["POST"])
def expert_chat_api():
    guard = _require_login()
    if guard:
        return {"error": "Unauthorized"}, 401

    data = request.get_json(silent=True) or {}
    user_message = (data.get("message") or "").strip()

    if not user_message:
        return {"error": "Message required"}, 400

    user_id = session.get("user_id")

    # Default profile values
    bmi = "Unknown"
    bmi_category = "Unknown"
    diet_pref = "Unknown"
    activity = "Unknown"
    allergies = "None"
    goal = "General fitness"

    # Fetch user profile
    if user_id:
        cursor = mysql.connection.cursor()
        try:
            cursor.execute("""
                SELECT bmi, bmi_category, diet_preference,
                       activity_level, allergies
                FROM diet_planner_profiles
                WHERE user_id = %s
                ORDER BY updated_at DESC
                LIMIT 1
            """, (user_id,))
            profile = cursor.fetchone()

            if profile:
                bmi = profile.get("bmi") or "Unknown"
                bmi_category = profile.get("bmi_category") or "Unknown"
                diet_pref = profile.get("diet_preference") or "Unknown"
                activity = profile.get("activity_level") or "Unknown"

                raw_allergies = profile.get("allergies")
                if raw_allergies:
                    try:
                        parsed = json.loads(raw_allergies)
                        if isinstance(parsed, list):
                            allergies = ", ".join(parsed)
                        else:
                            allergies = str(parsed)
                    except Exception:
                        allergies = str(raw_allergies)

                # Auto goal logic from BMI category
                if bmi_category == "Underweight":
                    goal = "Weight gain and muscle building"
                elif bmi_category == "Normal":
                    goal = "Maintenance and lean muscle"
                elif bmi_category in ["Overweight", "Obese"]:
                    goal = "Fat loss"
        except Exception as db_error:
            print("Profile fetch error:", db_error)
        finally:
            cursor.close()

    system_prompt = f"""
You are Vitality AI, an expert diet and workout assistant inside a fitness web app.

IMPORTANT:
You already have the user's health profile.
Do NOT ask again for diet type, BMI, allergies, or goal.

User Profile:
BMI: {bmi}
BMI Category: {bmi_category}
Diet Preference: {diet_pref}
Activity Level: {activity}
Allergies: {allergies}
Primary Goal: {goal}

RULES:
- Only answer fitness, diet, workout, calories, fat loss, or muscle gain questions.
- If unrelated, refuse in one short sentence.
- Do not use markdown or symbols.
- Use plain clean text.
- Keep response under 220 words.
- Use numbered structure when giving plans.
- Give practical, realistic advice.
- Personalize everything to the user's profile.

Be direct and professional.
"""

    try:
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": system_prompt.strip()},
                {"role": "user", "content": user_message}
            ],
            temperature=0.6,
            max_tokens=200
        )

        import re

        ai_reply = response.choices[0].message.content.strip()

        # Clean markdown symbols
        ai_reply = re.sub(r"\\(.?)\\*", r"\1", ai_reply)
        ai_reply = ai_reply.replace("*", "")

        return {"reply": ai_reply}

    except Exception as e:
        print("Groq ERROR:", str(e))
        return {"error": "AI service temporarily unavailable."}, 500


@app.route('/video_feed/<ex_type>')
def video_feed(ex_type):
    return Response(gen_frames(ex_type), mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/upload', methods=['POST'])
def upload_video():
    file = request.files.get('video')
    exercise_type = request.form.get('exercise_type', 'pushup')

    if not file or file.filename == '':
        # No file selected -> stay on AI Workout Dashboard
        return redirect('/live_workout')

    input_path = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
    file.save(input_path)

    output_filename = 'result_' + file.filename
    output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)

    cap = cv2.VideoCapture(input_path)
    w, h, fps = int(cap.get(3)), int(cap.get(4)), int(cap.get(5))
    writer = cv2.VideoWriter(output_path, cv2.VideoWriter_fourcc(*'mp4v'), fps, (w, h))

    counter, stage = 0, 'up'

    while cap.isOpened():
        success, frame = cap.read()
        if not success: break

        results = model.track(frame, persist=True, verbose=False)
        current_angle = 0

        if results[0].keypoints is not None and len(results[0].keypoints.xyn) > 0:
            kpts = results[0].keypoints.xyn[0]
            conf = results[0].keypoints.conf[0]
            if exercise_type == 'pushup':
                stage, counter, current_angle = process_pushup(kpts, conf, stage, counter)
            else:
                stage, counter, current_angle = process_squat(kpts, conf, stage, counter)

        annotated = results[0].plot()
        cv2.rectangle(annotated, (10, 10), (300, 80), (0, 0, 0), -1)
        cv2.putText(annotated, f"COUNT: {counter}", (20, 55), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 4)
        writer.write(annotated)

    cap.release()
    writer.release()

    # After processing, show results on AI Workout Dashboard
    return render_template('user/live_workout.html',
                           video_file=output_filename,
                           count=counter,
                           ex_name=exercise_type,
                           original_video=file.filename)


@app.route('/live_workout')
def live_workout():
    return render_template('user/live_workout.html')


if __name__ == "__main__":
    app.run(debug=True)