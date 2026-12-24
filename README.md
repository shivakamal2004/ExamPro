# 🎓 ExamPro – Online Examination & Assessment System

**ExamPro** is a web-based Online Examination and Assessment Management System developed using Python Flask. It provides a digital platform for administrators to create and manage examinations and for students to participate in online tests, track their performance and review examination results.

The system is designed to simplify examination management, automate evaluation and provide a user-friendly examination experience.

---

## 📸 Project Screenshots

Screenshots of the ExamPro application are included below to demonstrate its interface, dashboards and major functionalities.

<img width="1920" height="1080" alt="Screenshot 2026-12-24 132900" src="https://github.com/user-attachments/assets/a6c28bc5-a8dd-4ed3-ac66-6b1dd9b9167a" />
<img width="1920" height="1080" alt="Screenshot 2026-12-24 132847" src="https://github.com/user-attachments/assets/7b1301f2-46d3-4605-af3c-7047d6b7e1a9" />

<img width="1920" height="1080" alt="Screenshot 2026-12-24 132924" src="https://github.com/user-attachments/assets/6b4275be-9dbe-43b9-983d-3f55856ad649" />
<img width="1920" height="1080" alt="Screenshot 2026-12-24 132913" src="https://github.com/user-attachments/assets/7d5f4901-6204-4aee-af9f-c846550beffe" />

---

## 🚀 Key Features & Functionalities

### 1. User Authentication & Account Management
- Student registration and login.
- Secure password hashing.
- Separate Admin and Student roles.
- Role-based access to application features.
- Session-based authentication.
- Profile management.

### 2. Admin Dashboard
- Centralized administration dashboard.
- Overview of examinations and student activities.
- Manage examination-related operations.
- Monitor examination participation and student performance.

### 3. Examination Management
- Create new examinations.
- Add examination titles and descriptions.
- Configure examination duration.
- Activate or deactivate examinations.
- Edit examination details.
- Delete examinations.
- Manage examination availability.

### 4. Question Management
- Add multiple-choice questions (MCQs).
- Configure four answer options.
- Specify the correct answer.
- Assign marks to individual questions.
- Manage questions associated with examinations.

### 5. Online Examination System
- Students can view available examinations.
- Start and attempt examinations online.
- Timed examination interface.
- Automatic examination timer.
- Answer selection and navigation.
- Save examination answers.
- Mark questions for review.
- Submit completed examinations.

### 6. Student Dashboard
- Personalized student dashboard.
- View available examinations.
- Access examination information.
- Track attempted examinations.
- View examination results and performance.

### 7. Automated Evaluation & Results
- Automatic evaluation of submitted MCQ examinations.
- Automatic score calculation.
- Total marks calculation.
- Percentage calculation.
- Pass/fail performance status.
- Examination submission records.
- Individual student results.

### 8. Examination Review & Explanations
- Review examination answers.
- Display correct answers.
- Provide question explanations where configured.
- Help students understand their mistakes and improve their performance.

### 9. Admin Examination Monitoring
- Monitor individual examinations.
- View completed students.
- View students currently attempting examinations.
- Identify pending students who have not attempted the examination.
- Track student scores and percentages.
- View submission information.
- Monitor pass/fail status.
- View examination participation statistics.

### 10. Examination Scheduling & Student Access
- Examination scheduling support.
- Examination availability management.
- Student examination access controls.
- Scheduled examination information.

### 11. Notifications & Help Center
- Student notification functionality.
- Help and FAQ section.
- Categorized frequently asked questions.
- Searchable help content.
- Contact support through email.

### 12. User Interface & Experience
- Professional dashboard interface.
- Responsive page layouts.
- Shared navigation and sidebar.
- Light and Dark themes.
- Consistent application styling.
- User-friendly examination interface.

### 13. Progressive Web App (PWA)
- PWA manifest configuration.
- Custom ExamPro application icons.
- Service worker registration.
- Static asset caching.
- Installable desktop application.
- Mobile-oriented application configuration.

---

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web application framework |
| Flask-SQLAlchemy | Database integration |
| Flask-Login | User authentication |
| SQLite | Local database |
| HTML5 | Application structure |
| CSS3 | Styling and responsive design |
| JavaScript | Interactive functionality |
| Jinja2 | Dynamic HTML templates |
| Progressive Web App | Installable application experience |
| Git & GitHub | Version control and source code hosting |

---

## 📂 Project Structure

```text
ExamPro/
│
├── app.py
├── config.py
├── models.py
├── requirements.txt
├── capacitor.config.json
│
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── admin_dashboard.html
│   ├── student_dashboard.html
│   └── ...
│
├── static/
│   ├── css/
│   ├── js/
│   ├── icons/
│   ├── manifest.json
│   └── sw.js
│
├── android/
├── www/
│
└── .gitignore
```

---

## ⚙️ How to Run Locally

**1. Clone the repository**

```bash
git clone https://github.com/shivakamal2004/ExamPro.git
```

**2. Navigate to the project directory**

```bash
cd ExamPro
```

**3. Create a virtual environment**

```bash
python -m venv venv
```

**4. Activate the virtual environment (Windows)**

```bash
venv\Scripts\activate
```

**5. Install dependencies**

```bash
pip install -r requirements.txt
```

**6. Start the application**

```bash
python app.py
```

**7. Open the application**

```text
http://127.0.0.1:5000/
```

---

## 🎯 Project Objectives

- Digitize traditional examination processes.
- Reduce manual examination evaluation.
- Simplify examination creation and management.
- Provide automated student assessment.
- Improve examination monitoring.
- Help students evaluate their academic performance.
- Provide an organized and accessible online examination platform.

---

## 🔮 Future Enhancements

- Public cloud deployment with a production database.
- Native Android application packaging.
- Advanced examination analytics.
- Additional question formats.
- Enhanced reporting and data visualization.
- More comprehensive examination security features.

---

## 👨‍💻 Developer

**Project Name:** ExamPro  
**Category:** Educational Technology (EdTech)  
**Project Type:** Online Examination Management System  
**Backend:** Python Flask  
**Database:** SQLite (local development)

**GitHub Repository:**  
https://github.com/shivakamal2004/ExamPro

---

## ❤️ Acknowledgement

ExamPro was developed as a practical software development project to demonstrate Python programming, Flask web development, database management, authentication, examination automation and responsive user interface design.

The goal is to make online examination management simpler, more efficient and accessible.

**ExamPro – Smart Examinations. Better Assessment.**
