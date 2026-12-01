# 📚 PlanIT – Goal-Based AI Personal Study Planner

**Study smarter, plan better, achieve your academic goals!**

PlanIT is a Python-based Goal-Based AI Personal Study Planner designed to help students organize their preparation for examinations. It analyzes subjects, topics, exam deadlines, difficulty levels, and available study hours to generate personalized study schedules.

The agent prioritizes pending topics, tracks study progress, and helps students adjust their schedules when they miss planned study sessions.

## 🎯 Project Objective

The main objective of StudyMate is to develop an intelligent goal-based agent that helps students complete their syllabus within a given time.

The agent makes decisions based on student requirements and works towards the goal of completing all topics before their respective examination dates.

## ✨ Features

- **Personalized Study Planning:** Generate study schedules according to subjects, topics, and exam dates.
- **Goal-Based Decision Making:** Prioritize topics according to examination deadlines and difficulty levels.
- **Smart Time Allocation:** Distribute available study hours across pending topics.
- **Progress Tracking:** Monitor completed and remaining chapters.
- **Automatic Rescheduling:** Generate an updated timetable when a student misses a study session.
- **Exam Deadline Management:** Identify upcoming examinations and prioritize preparation.
- **Study Dashboard:** Display subjects, pending tasks, completion percentages, and daily schedules.
- **Workload Analysis:** Identify topics that cannot fit within the available preparation time.

## 🧠 AI Agent Architecture

StudyMate follows the Goal-Based Agent architecture.

1. **Perception:** Collects student information, subjects, topics, exam dates, difficulty levels, and available study hours.
2. **Goal Formulation:** Defines the objective of completing the syllabus before examinations.
3. **Decision Making:** Evaluates deadlines, difficulty, and pending topics to determine study priorities.
4. **Action:** Generates a personalized study timetable.
5. **Feedback:** Updates study progress and regenerates schedules when necessary.

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| Streamlit | Interactive web application |
| Datetime | Date and deadline management |
| Rule-Based AI Logic | Goal-based decision-making |
| Python OOP | Agent implementation |

## 📂 Project Structure

```text
StudyMate/
│
├── main.py
│   └── Streamlit application and dashboard
│
├── agent.py
│   └── Goal-based agent and scheduling logic
│
├── requirements.txt
│   └── Project dependencies
│
├── README.md
│   └── Project documentation
│
└── .gitignore
    └── Files excluded from Git
```

## ⚙️ Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/YOUR-USERNAME/StudyMate-AI-Personal-Study-Planner.git
```

### 2. Navigate to the project directory

```bash
cd StudyMate-AI-Personal-Study-Planner
```

### 3. Create a virtual environment

```bash
python -m venv venv
```

### 4. Activate the virtual environment

For Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 5. Install dependencies

```bash
pip install -r requirements.txt
```

### 6. Run the application

```bash
streamlit run main.py
```

The application will open in your default browser.

## 📖 How to Use

1. Open the StudyMate application.
2. Enter your subjects and examination dates.
3. Add chapters or topics under each subject.
4. Specify the difficulty and estimated study hours for each topic.
5. Enter your available daily study hours.
6. Click Generate Study Plan.
7. View your personalized timetable.
8. Track completed chapters and pending tasks.
9. Regenerate your timetable when you miss a study session.

## 🔮 Future Enhancements

- AI-powered study recommendations.
- Personalized revision strategies.
- Study reminders and notifications.
- Performance analysis and study statistics.
- Integration with Google Calendar.
- Intelligent topic recommendations based on previous performance.

## 🎓 Learning Outcomes

This project demonstrates practical implementation of:

- Goal-Based Intelligent Agents.
- Agent perception and action.
- Goal formulation and decision-making.
- Rule-based planning.
- Problem-solving using Python.
- Interactive application development.
u find this project useful, consider giving it a star!

**PlanIT – Plan Your Studies. Track Your Progress. Achieve Your Goals.**
