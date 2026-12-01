# 📚 PlanIT – Goal-Based AI Personal Study Planner

**Plan Smart. Study Better. Achieve More.**

PlanIT is a Python-based Goal-Based AI Personal Study Planner designed to help students organize their academic workload, prioritize difficult subjects, prepare effectively for examinations, and track their learning progress.

Powered by a structured Goal-Based Agent (`Perception → Goal Formulation → Decision Making → Action → Feedback`), PlanIT dynamically generates personalized study timetables, respects daily study-hour limits, reserves pre-exam revision blocks, detects impossible deadlines, and automatically reschedules missed study sessions.

---

## 🎯 Project Objective

The main objective of PlanIT is to act as an intelligent Goal-Based AI Agent that helps students complete their syllabus before examination deadlines without burnout.

The agent evaluates:
- Examination deadlines and urgency
- Subject priority levels
- Topic difficulty (`Easy`, `Medium`, `Hard`)
- Estimated and remaining completion hours
- Daily available study hours and preferred study timings
- Completed, pending, and missed study sessions

---

## ✨ Key Features

- **Goal-Based AI Study Agent:** Implements the full `Perception → Goal Formulation → Decision Making → Action → Feedback` architecture in OOP Python.
- **Interactive Student & Syllabus Management:** Add, edit, and delete subjects, chapters/topics, difficulty levels, exam dates, and preferred study timings with full input validation.
- **Dynamic AI Timetable Generator:** Produces personalized daily and weekly study schedules, allocates pre-exam revision sessions, and recommends the next highest-priority topic to study.
- **Impossible Deadline & Overload Detection:** Analyzes cumulative capacity vs. remaining syllabus hours before every exam date and alerts students when workloads exceed available study time.
- **Automatic Rescheduling (Feedback Loop):** Detects missed or past-due study sessions, returns incomplete tasks to the pending workload, reprioritizes topics, regenerates a conflict-free timetable within daily hour limits, and logs every rescheduled item.
- **Progress Tracking & Analytics:** Interactive Plotly charts, subject-wise completion bars, completed vs. pending hours breakdown, and live chapter completion checklists.
- **Exam Countdown Dashboard:** Visualizes days left per subject, required daily study pace, and urgency indicators.
- **Persistent SQLite Storage:** Saves student profiles, subjects, chapters, completion status, generated schedules, and reschedule logs across application restarts, with JSON backup export and CSV timetable export.

---

## 🧠 AI Agent Architecture

PlanIT follows the classic **Goal-Based Agent** model in [`agent.py`](agent.py) and [`scheduler.py`](scheduler.py):

1. **Perception (`perceive`)**: Collects student preferences, subjects, examination dates, topic difficulty, estimated hours, and past/present session logs from SQLite.
2. **Goal Formulation (`formulate_goals`)**: Establishes the primary goal of completing all pending topics before their exam dates, alongside secondary goals (difficulty prioritization, balanced subject distribution, pre-exam revision, and daily hour caps).
3. **Decision Making (`decide_schedule` / `StudyScheduler`)**: Scores pending topics by exam urgency, difficulty weight, subject priority, and missed-session recovery boosts; checks cumulative capacity to detect impossible deadlines; and schedules non-overlapping study and revision blocks before each exam.
4. **Action (`generate_study_plan`, `recommend_next_topic`)**: Persists the optimized daily/weekly timetable and surfaces the single best next topic to study.
5. **Feedback (`detect_and_reschedule_missed_sessions`)**: Tracks completions, identifies missed sessions, recalculates pending hours, re-evaluates deadlines, and regenerates the timetable automatically.

---

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python 3.10+ | Core programming language & OOP agent architecture |
| Streamlit | Multi-page SaaS productivity UI & interactive controls |
| Pandas | Tabular schedule aggregation and CSV exports |
| Plotly | Interactive weekly workload, progress, and countdown charts |
| SQLite (`sqlite3`) | Persistent local relational storage |
| `datetime` | Deadline calculations, countdowns, and time-slot allocation |
| Pytest | Automated unit, integration, and Streamlit UI testing |

---

## 📂 Project Structure

```text
PlanIT-AI-Personal-Study-Planner/
│
├── main.py                  # Streamlit application shell & sidebar navigation
├── agent.py                 # Goal-Based AI Agent (Perception -> Feedback)
├── scheduler.py             # Intelligent scheduling & deadline-risk engine
├── database.py              # SQLite persistence layer & CRUD operations
├── requirements.txt         # Python package dependencies
├── README.md                # Project documentation
├── LICENSE                  # MIT License
├── .gitignore               # Git exclusion rules (venv, cache, local DB)
│
├── .streamlit/
│   └── config.toml          # Blue/Purple/White light theme configuration
│
├── pages/
│   ├── dashboard.py         # Overview KPIs, today's tasks, weekly progress
│   ├── subjects.py          # Subject & chapter CRUD with input validation
│   ├── planner.py           # Dynamic AI daily/weekly schedule & CSV export
│   ├── progress.py          # Progress charts & interactive chapter checklist
│   ├── countdown.py         # Examination countdowns & daily pace analysis
│   ├── reschedule.py        # Missed-session detection & auto-rescheduler
│   └── settings.py          # Student profile, timings, JSON backup & demo data
│
├── utils/
│   ├── helpers.py           # Validation, date math, and difficulty weights
│   └── ui.py                # Shared CSS cards, KPI widgets, and badges
│
├── assets/
│   └── logo.png             # PlanIT brand icon
│
└── tests/
    └── test_planit.py       # Comprehensive unit, integration & UI tests
```

---

## ⚙️ Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/jiya25001126/PlanIT-AI-Personal-Study-Planner.git
cd PlanIT-AI-Personal-Study-Planner
```

### 2. Create and activate a virtual environment (recommended)

For Windows PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

For macOS / Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run PlanIT locally

```bash
streamlit run main.py
```

The application will open automatically in your default web browser (typically at `http://localhost:8501`).

---

## 🧪 Running Tests

Run the full automated test suite (covering CRUD validation, scheduling limits, impossible deadlines, SQLite persistence across restarts, automatic rescheduling, and Streamlit UI rendering across all 7 pages):

```bash
pytest -v
```

---

## 📖 How to Use PlanIT

1. Open **Settings** to configure your name, daily available study hours, preferred study timings (`Morning`, `Afternoon`, `Evening`, `Night`), and revision reserve.
2. Go to **My Subjects** to add your academic subjects, examination dates, and chapters with difficulty levels and estimated hours (or click **Load Sample Study Plan** on the Dashboard to explore immediately).
3. Open **AI Study Planner** and click **Generate AI Study Plan** to build your personalized daily and weekly timetable.
4. Track daily tasks on the **Dashboard** or check off chapters in **My Progress**.
5. If you miss a planned study session, open **Reschedule Tasks** (or click the alert on the Dashboard) to automatically reprioritize pending chapters and regenerate your timetable.

---

## 📄 License

This project is licensed under the MIT License — see [LICENSE](LICENSE) for details.

**PlanIT – Plan Smart. Study Better. Achieve More.**
