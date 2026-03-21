# 🥗💪 Diet & Workout Planner

A full-stack AI-powered web application that helps users plan personalized meals, track workouts, count exercise reps via live camera, chat with an AI nutrition/fitness expert, and manage their health profile — all in one place.

---

## 📋 Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Requirements](#requirements)
- [Project Structure](#project-structure)
- [Setup & Installation](#setup--installation)
- [Environment Variables](#environment-variables)
- [Database Setup](#database-setup)
- [Running the App](#running-the-app)
- [Usage Guide](#usage-guide)
- [Important Notes Before GitHub Upload](#important-notes-before-github-upload)

---

## ✨ Features

- 🔐 User registration & login with hashed passwords
- 📊 Personal health profile (height, weight, BMI, goals)
- 🥗 AI-generated personalized meal plans using Groq LLM
- 🍽️ Recipe suggestions based on dietary preferences
- 🏋️ Workout tracking with rep counter (pushups & squats)
- 📸 Live camera-based pose detection using YOLOv8
- 🎥 Upload workout video for rep analysis
- 💬 AI Expert Chat (nutrition & fitness chatbot via Groq)
- 🌐 Responsive multi-page UI with CSS dashboard

---

## 🛠️ Tech Stack

| Layer       | Technology                        |
|-------------|-----------------------------------|
| Backend     | Python, Flask                     |
| Database    | MySQL (via flask-mysqldb)         |
| AI / LLM    | Groq API (LLaMA model)            |
| CV / Pose   | YOLOv8 (Ultralytics), OpenCV      |
| Frontend    | HTML, CSS, Vanilla JS (Jinja2)    |
| Auth        | Werkzeug password hashing         |
| Config      | python-dotenv                     |

---

## ✅ Requirements

### System Requirements
- Python **3.9 – 3.11** (YOLOv8 may have issues with 3.12+)
- MySQL Server **5.7+** or **8.0+**
- A webcam (for live workout tracking feature)
- Git

### Python Dependencies

```
flask
flask-mysqldb
werkzeug
python-dotenv
groq
opencv-python
numpy
ultralytics
```

Install all at once:

```bash
pip install flask flask-mysqldb werkzeug python-dotenv groq opencv-python numpy ultralytics
```

> ⚠️ **Note:** `flask-mysqldb` requires `mysqlclient` C library.
> - **Windows:** Install from https://www.lfd.uci.edu/~gohlke/pythonlibs/#mysqlclient
> - **Ubuntu/Debian:** `sudo apt-get install python3-dev default-libmysqlclient-dev build-essential`
> - **macOS:** `brew install mysql-client pkg-config`

---

## 📁 Project Structure

```
diet_workout_planner/
│
├── main.py                     # Main Flask application (all routes & logic)
├── yolov8n-pose.pt             # YOLOv8 pose estimation model weights
├── .env                        # Environment variables (NOT committed to Git)
├── .gitignore                  # Files to exclude from Git
│
├── static/
│   ├── css/
│   │   ├── style.css           # Main stylesheet
│   │   ├── dashboard.css       # Dashboard-specific styles
│   │   └── base.css            # Base/reset styles
│   ├── js/
│   │   └── main.js             # Frontend JavaScript
│   ├── uploads/
│   │   └── profile/            # User profile pictures (auto-created)
│   └── outputs/                # Processed workout video outputs (auto-created)
│
└── templates/
    ├── index.html              # Landing/home page
    ├── login.html              # Login page
    ├── register.html           # Registration page
    └── user/
        ├── user_base.html      # Base template for authenticated pages
        ├── user_dashboard.html # Main dashboard
        ├── meal_planner.html   # Meal planning page
        ├── workout.html        # Workout tracking page
        ├── live_workout.html   # Live camera workout page
        ├── recipes.html        # Recipe suggestions page
        ├── profile.html        # User profile page
        └── expert_talk.html    # AI expert chat page
```

---

## ⚙️ Setup & Installation

### Step 1 — Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/diet_workout_planner.git
cd diet_workout_planner
```

### Step 2 — Create a Virtual Environment (Recommended)

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### Step 3 — Install Dependencies

```bash
pip install flask flask-mysqldb werkzeug python-dotenv groq opencv-python numpy ultralytics
```

### Step 4 — Set Up the Database

Start MySQL and run:

```sql
CREATE DATABASE diet_planner_db;
```

Then create the users table:

```sql
USE diet_planner_db;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    email VARCHAR(150) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    profile_pic VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

> The app auto-creates additional tables (`diet_planner_profiles`, `diet_planner_profile_history`) on first use.

### Step 5 — Configure Environment Variables

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key_here
```

Also update the MySQL credentials in `main.py` (or move them to `.env`):

```python
app.config["MYSQL_HOST"] = "localhost"
app.config["MYSQL_USER"] = "your_mysql_username"
app.config["MYSQL_PASSWORD"] = "your_mysql_password"
app.config["MYSQL_DB"] = "diet_planner_db"
```

### Step 6 — Run the Application

```bash
python main.py
```

Visit: **http://127.0.0.1:5000**

---

## 🔑 Environment Variables

| Variable       | Description                          | Where to Get          |
|----------------|--------------------------------------|-----------------------|
| `GROQ_API_KEY` | API key for Groq LLM (meal planner & expert chat) | https://console.groq.com |

---

## 🗄️ Database Setup

Database: `diet_planner_db` (MySQL)

Tables created automatically:
- `users` — must be created manually (see Step 4)
- `diet_planner_profiles` — auto-created on first diet plan save
- `diet_planner_profile_history` — auto-created on first use

---

## ▶️ Usage Guide

1. **Register** a new account at `/register`
2. **Login** at `/login`
3. Go to **Profile** to set your health goals and upload a profile picture
4. Use **Meal Planner** to generate a personalized AI diet plan
5. Use **Recipes** to get recipe suggestions by ingredient or cuisine
6. Use **Workout** to upload a video and count pushup/squat reps
7. Use **Live Workout** to use your webcam for real-time rep counting
8. Use **Expert Talk** to chat with the AI fitness/nutrition assistant

---

## ⚠️ Important Notes Before GitHub Upload

> **Read this before pushing to GitHub!**

- ❌ **Never commit your `.env` file** — it contains your secret API key
- ❌ **Never commit `main.py` with the hardcoded Groq API key** — replace it with `os.getenv("GROQ_API_KEY")`
- ❌ **Never commit `static/uploads/`** — contains real user profile photos
- ❌ **The `yolov8n-pose.pt` file is ~22MB** — consider adding it to `.gitignore` and documenting that users must download it separately from [Ultralytics](https://github.com/ultralytics/ultralytics)
- ✅ Add a `.gitignore` file (provided in this repo) before your first commit

---

## 📄 License

This project is for educational purposes. Feel free to fork and build upon it.
