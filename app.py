import os
from dotenv import load_dotenv

load_dotenv()
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, abort, jsonify
)

from flask_login import (
    LoginManager, login_user, logout_user,
    login_required, current_user
)

from werkzeug.security import (
    generate_password_hash, check_password_hash
)

from sqlalchemy import inspect, text

from config import Config

from models import (
    db, User, Exam, Question, Result,
    ExamAttempt, AttemptAnswer
)


app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)


# ==========================================
# LOGIN MANAGER
# ==========================================

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ==========================================
# DATE AND TIME HELPERS
# ==========================================

IST = ZoneInfo("Asia/Kolkata")


def utc_now():
    return datetime.now(timezone.utc)


def make_aware(value):

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value


def parse_ist_datetime(value):
    """
    Convert an HTML datetime-local value from IST to UTC.
    Store it as a naive UTC datetime for SQLite compatibility.
    """

    if not value:
        return None

    local_datetime = datetime.strptime(
        value,
        "%Y-%m-%dT%H:%M"
    )

    ist_datetime = local_datetime.replace(tzinfo=IST)

    utc_datetime = ist_datetime.astimezone(timezone.utc)

    return utc_datetime.replace(tzinfo=None)


def is_exam_available(exam, now=None):
    """
    Check whether an exam is published and within its schedule.

    Existing exams without a schedule remain available
    if they are published.
    """

    if not exam.is_active:
        return False

    now = now or utc_now()

    available_from = (
        make_aware(exam.available_from)
        if exam.available_from else None
    )

    available_until = (
        make_aware(exam.available_until)
        if exam.available_until else None
    )

    if available_from and now < available_from:
        return False

    if available_until and now >= available_until:
        return False

    return True



# ==========================================
# DATABASE MIGRATIONS
# ==========================================

def ensure_review_column():

    inspector = inspect(db.engine)

    if not inspector.has_table("attempt_answer"):
        return

    columns = [
        column["name"]
        for column in inspector.get_columns("attempt_answer")
    ]

    if "is_marked_for_review" not in columns:

        with db.engine.begin() as connection:
            connection.execute(
                text("""
                    ALTER TABLE attempt_answer
                    ADD COLUMN is_marked_for_review
                    BOOLEAN NOT NULL DEFAULT FALSE
                """)
            )

    print("Database review column checked successfully.")


def ensure_explanation_column():

    inspector = inspect(db.engine)

    if not inspector.has_table("question"):
        return

    columns = [
        column["name"]
        for column in inspector.get_columns("question")
    ]

    if "explanation" not in columns:

        with db.engine.begin() as connection:
            connection.execute(
                text("""
                    ALTER TABLE question
                    ADD COLUMN explanation TEXT
                """)
            )

    print("Database explanation column checked successfully.")


def ensure_schedule_columns():

    inspector = inspect(db.engine)

    if not inspector.has_table("exam"):
        return

    columns = [
        column["name"]
        for column in inspector.get_columns("exam")
    ]

    with db.engine.begin() as connection:

        if "available_from" not in columns:
            connection.execute(
                text("""
                    ALTER TABLE exam
                    ADD COLUMN available_from TIMESTAMP
                """)
            )

        if "available_until" not in columns:
            connection.execute(
                text("""
                    ALTER TABLE exam
                    ADD COLUMN available_until TIMESTAMP
                """)
            )

    print("Database schedule columns checked successfully.")


def ensure_user_access_columns():

    inspector = inspect(db.engine)

    if not inspector.has_table("user"):
        return

    columns = [
        column["name"]
        for column in inspector.get_columns("user")
    ]

    with db.engine.begin() as connection:

        if "account_active" not in columns:
            connection.execute(
                text("""
                    ALTER TABLE "user"
                    ADD COLUMN account_active
                    BOOLEAN NOT NULL DEFAULT TRUE
                """)
            )

        if "subscription_plan" not in columns:
            connection.execute(
                text("""
                    ALTER TABLE "user"
                    ADD COLUMN subscription_plan
                    VARCHAR(20) NOT NULL DEFAULT 'free'
                """)
            )

        if "subscription_expires_at" not in columns:
            connection.execute(
                text("""
                    ALTER TABLE "user"
                    ADD COLUMN subscription_expires_at TIMESTAMP
                """)
            )

    print("Database student access columns checked successfully.")


# ==========================================
# ACCESS CHECKS
# ==========================================

def admin_required():

    if current_user.role != "admin":
        flash("You are not authorized to access this page.")
        return False

    return True


def student_required():

    if current_user.role != "student":
        flash("Only students can access examinations.")
        return False

    return True


# ==========================================
# DEFAULT ACCOUNTS
# ==========================================

def create_default_accounts():

    if os.environ.get("APP_ENV") == "production":

        # Production admin credentials come from Render environment variables.
        accounts = [{
            "name": os.environ.get("ADMIN_NAME", "").strip(),
            "email": os.environ.get("ADMIN_EMAIL", "").strip().lower(),
            "password": os.environ.get("ADMIN_PASSWORD", ""),
            "role": "admin"
        }]

    else:

        # Local demo credentials come from the private .env file.
        accounts = [
            {
                "name": os.environ.get("LOCAL_STUDENT_NAME", "").strip(),
                "email": os.environ.get("LOCAL_STUDENT_EMAIL", "").strip().lower(),
                "password": os.environ.get("LOCAL_STUDENT_PASSWORD", ""),
                "role": "student"
            },
            {
                "name": os.environ.get("LOCAL_ADMIN_NAME", "").strip(),
                "email": os.environ.get("LOCAL_ADMIN_EMAIL", "").strip().lower(),
                "password": os.environ.get("LOCAL_ADMIN_PASSWORD", ""),
                "role": "admin"
            }
        ]

    for account in accounts:

        if not all([
            account["name"],
            account["email"],
            account["password"]
        ]):
            print(
                f"Account skipped: credentials are missing for "
                f"{account['role']}."
            )
            continue

        if account["role"] == "admin" and len(account["password"]) < 12:
            raise ValueError(
                "Admin password must contain at least 12 characters."
            )

        user = User.query.filter_by(
            email=account["email"]
        ).first()

        if not user:

            user = User(
                name=account["name"],
                email=account["email"],
                password=generate_password_hash(account["password"]),
                role=account["role"]
            )

            db.session.add(user)

        elif account["role"] == "admin" and user.role != "admin":

            print(
                "Admin account was not created: "
                "the configured email already belongs to a non-admin user."
            )

    db.session.commit()

    print("Account setup checked successfully!")



# ==========================================
# GET OR CREATE ANSWER
# ==========================================

def get_or_create_attempt_answer(attempt, question):

    answer = AttemptAnswer.query.filter_by(
        attempt_id=attempt.id,
        question_id=question.id
    ).first()

    if not answer:

        answer = AttemptAnswer(
            attempt_id=attempt.id,
            question_id=question.id,
            selected_option=None,
            is_marked_for_review=False
        )

        db.session.add(answer)
        db.session.flush()

    return answer


# ==========================================
# FINALIZE ATTEMPT
# ==========================================

def finalize_attempt(attempt):

    if attempt.status != "in_progress":
        return attempt

    exam = db.session.get(Exam, attempt.exam_id)

    if not exam:
        return None

    questions = Question.query.filter_by(
        exam_id=exam.id
    ).all()

    score = 0

    total_marks = sum(
        question.marks for question in questions
    )

    answers = {
        answer.question_id: answer.selected_option
        for answer in attempt.answers
    }

    for question in questions:

        if answers.get(question.id) == question.correct_option:
            score += question.marks

    submission_time = utc_now()

    attempt.score = score
    attempt.total_marks = total_marks
    attempt.status = "submitted"
    attempt.submitted_at = submission_time

    result = Result(
        user_id=attempt.user_id,
        exam_id=attempt.exam_id,
        score=score,
        total_marks=total_marks,
        submitted_at=submission_time
    )

    db.session.add(result)
    db.session.commit()

    return attempt


# ==========================================
# HOME
# ==========================================

@app.route("/")
def home():
    return redirect(url_for("login"))


# ==========================================
# REGISTRATION
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or len(password) < 8:

            flash(
                "Please enter valid details and a password of at least 8 characters."
            )

            return redirect(url_for("register"))

        if User.query.filter_by(email=email).first():

            flash("Email already registered.")
            return redirect(url_for("register"))

        new_user = User(
            name=name,
            email=email,
            password=generate_password_hash(password),
            role="student"
        )

        db.session.add(new_user)
        db.session.commit()

        flash("Registration successful! Please log in.")

        return redirect(url_for("login"))

    return render_template("register.html")


# ==========================================
# LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):

            if user.role == "student" and not user.account_active:
                flash("Your account has been deactivated. Please contact the administrator.")
                return redirect(url_for("login"))

            login_user(user)
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.")

    return render_template("login.html")

# ==========================================
# ADMIN - CREATE EXAM
# ==========================================

@app.route("/admin/exams/create", methods=["GET", "POST"])
@login_required
def create_exam():

    if not admin_required():
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        duration_raw = request.form.get("duration", "")

        available_from_raw = request.form.get("available_from", "")
        available_until_raw = request.form.get("available_until", "")

        is_active = request.form.get("is_active") == "on"

        if not title or not duration_raw:
            flash("Please enter an examination title and duration.")
            return redirect(url_for("create_exam"))

        try:
            duration = int(duration_raw)
        except ValueError:
            flash("Please enter a valid duration.")
            return redirect(url_for("create_exam"))

        if duration < 1 or duration > 600:
            flash("Duration must be between 1 and 600 minutes.")
            return redirect(url_for("create_exam"))

        if not available_from_raw or not available_until_raw:
            flash("Please select both availability dates and times.")
            return redirect(url_for("create_exam"))

        try:
            available_from = parse_ist_datetime(
                available_from_raw
            )

            available_until = parse_ist_datetime(
                available_until_raw
            )

        except ValueError:
            flash("Please enter valid availability dates and times.")
            return redirect(url_for("create_exam"))

        if available_until <= available_from:
            flash(
                "Closing date and time must be after opening date and time."
            )
            return redirect(url_for("create_exam"))

        new_exam = Exam(
            title=title,
            description=description,
            duration=duration,
            is_active=is_active,
            available_from=available_from,
            available_until=available_until
        )

        db.session.add(new_exam)
        db.session.commit()

        flash(
            "Examination created successfully! Now add your questions.",
            "success"
        )

        return redirect(
            url_for("create_question", exam_id=new_exam.id)
        )

    return render_template("create_exam.html")


# ==========================================
# ADMIN - VIEW EXAMS FOR QUESTIONS
# ==========================================

@app.route("/admin/questions")
@login_required
def admin_questions():

    if not admin_required():
        return redirect(url_for("dashboard"))

    exams = Exam.query.order_by(
        Exam.created_at.desc()
    ).all()

    return render_template("admin_questions.html", exams=exams)


# ==========================================
# ADMIN - MANAGE QUESTIONS
# ==========================================

@app.route("/admin/exams/<int:exam_id>/questions")
@login_required
def manage_questions(exam_id):

    if not admin_required():
        return redirect(url_for("dashboard"))

    exam = Exam.query.get_or_404(exam_id)

    questions = Question.query.filter_by(
        exam_id=exam.id
    ).order_by(Question.id.asc()).all()

    return render_template(
        "manage_questions.html",
        exam=exam,
        questions=questions
    )


# ==========================================
# ADMIN - ADD QUESTION
# ==========================================

@app.route(
    "/admin/exams/<int:exam_id>/questions/create",
    methods=["GET", "POST"]
)
@login_required
def create_question(exam_id):

    if not admin_required():
        return redirect(url_for("dashboard"))

    exam = Exam.query.get_or_404(exam_id)

    if request.method == "POST":

        question_text = request.form.get("question_text", "").strip()
        option_a = request.form.get("option_a", "").strip()
        option_b = request.form.get("option_b", "").strip()
        option_c = request.form.get("option_c", "").strip()
        option_d = request.form.get("option_d", "").strip()
        explanation = request.form.get("explanation", "").strip()

        correct_option = request.form.get(
            "correct_option", ""
        ).upper()

        marks_raw = request.form.get("marks", "1")

        if not all([
            question_text, option_a, option_b, option_c, option_d
        ]):

            flash("Please complete all question and option fields.")

            return redirect(
                url_for("create_question", exam_id=exam.id)
            )

        if correct_option not in ["A", "B", "C", "D"]:

            flash("Please select the correct answer.")

            return redirect(
                url_for("create_question", exam_id=exam.id)
            )

        try:
            marks = int(marks_raw)
        except ValueError:
            marks = 0

        if marks < 1 or marks > 100:

            flash("Marks must be between 1 and 100.")

            return redirect(
                url_for("create_question", exam_id=exam.id)
            )

        new_question = Question(
            exam_id=exam.id,
            question_text=question_text,
            option_a=option_a,
            option_b=option_b,
            option_c=option_c,
            option_d=option_d,
            correct_option=correct_option,
            marks=marks,
            explanation=explanation
        )

        db.session.add(new_question)
        db.session.commit()

        flash("Question added successfully!")

        return redirect(
            url_for("manage_questions", exam_id=exam.id)
        )

    return render_template("add_question.html", exam=exam)


# ==========================================
# ADMIN - EDIT QUESTION
# ==========================================

@app.route(
    "/admin/questions/<int:question_id>/edit",
    methods=["GET", "POST"]
)
@login_required
def edit_question(question_id):

    if not admin_required():
        return redirect(url_for("dashboard"))

    question = Question.query.get_or_404(question_id)
    exam = Exam.query.get_or_404(question.exam_id)

    if request.method == "POST":

        question_text = request.form.get(
            "question_text", ""
        ).strip()

        option_a = request.form.get("option_a", "").strip()
        option_b = request.form.get("option_b", "").strip()
        option_c = request.form.get("option_c", "").strip()
        option_d = request.form.get("option_d", "").strip()

        explanation = request.form.get(
            "explanation", ""
        ).strip()

        correct_option = request.form.get(
            "correct_option", ""
        ).upper()

        marks_raw = request.form.get("marks", "1")

        if not all([
            question_text,
            option_a,
            option_b,
            option_c,
            option_d
        ]):

            flash("Please complete all question and option fields.")

            return redirect(
                url_for("edit_question", question_id=question.id)
            )

        if correct_option not in ["A", "B", "C", "D"]:

            flash("Please select the correct answer.")

            return redirect(
                url_for("edit_question", question_id=question.id)
            )

        try:
            marks = int(marks_raw)
        except ValueError:
            marks = 0

        if marks < 1 or marks > 100:

            flash("Marks must be between 1 and 100.")

            return redirect(
                url_for("edit_question", question_id=question.id)
            )

        question.question_text = question_text

        question.option_a = option_a
        question.option_b = option_b
        question.option_c = option_c
        question.option_d = option_d

        question.correct_option = correct_option
        question.marks = marks
        question.explanation = explanation

        db.session.commit()

        flash("Question and explanation updated successfully!")

        return redirect(
            url_for("manage_questions", exam_id=exam.id)
        )

    return render_template(
        "edit_question.html",
        question=question,
        exam=exam
    )


# ==========================================
# ADMIN - DELETE QUESTION
# ==========================================

@app.route(
    "/admin/questions/<int:question_id>/delete",
    methods=["POST"]
)
@login_required
def delete_question(question_id):

    if not admin_required():
        return redirect(url_for("dashboard"))

    question = Question.query.get_or_404(question_id)
    exam_id = question.exam_id

    db.session.delete(question)
    db.session.commit()

    flash("Question deleted successfully!")

    return redirect(
        url_for("manage_questions", exam_id=exam_id)
    )


# ==========================================
# ADMIN - STUDENT MANAGEMENT
# ==========================================

@app.route("/admin/students")
@login_required
def admin_students():

    if not admin_required():
        return redirect(url_for("dashboard"))

    search_query = request.args.get("q", "").strip()

    students_query = User.query.filter_by(
        role="student"
    )

    if search_query:

        students_query = students_query.filter(
            db.or_(
                User.name.ilike(f"%{search_query}%"),
                User.email.ilike(f"%{search_query}%")
            )
        )

    students = students_query.order_by(
        User.created_at.desc()
    ).all()

    return render_template(
        "admin_students.html",
        students=students,
        search_query=search_query
    )


# ==========================================
# ADMIN - INDIVIDUAL STUDENT PROFILE
# ==========================================

@app.route("/admin/students/<int:student_id>")
@login_required
def admin_student_detail(student_id):

    if not admin_required():
        return redirect(url_for("dashboard"))

    student = User.query.filter_by(
        id=student_id,
        role="student"
    ).first_or_404()

    results = Result.query.filter_by(
        user_id=student.id
    ).order_by(
        Result.submitted_at.desc()
    ).all()

    exam_history = []
    percentages = []

    for result in results:

        exam = db.session.get(
            Exam,
            result.exam_id
        )

        percentage = 0

        if result.total_marks and result.total_marks > 0:

            percentage = round(
                (result.score / result.total_marks) * 100,
                1
            )

            percentages.append(percentage)

        exam_history.append({
            "exam_title": (
                exam.title if exam else "Deleted Examination"
            ),
            "score": result.score,
            "total_marks": result.total_marks,
            "percentage": percentage,
            "submitted_at": result.submitted_at
        })

    total_attempts = len(results)

    average_percentage = (
        round(sum(percentages) / len(percentages), 1)
        if percentages else 0
    )

    highest_percentage = (
        max(percentages) if percentages else 0
    )

    return render_template(
        "admin_student_detail.html",
        student=student,
        exam_history=exam_history,
        total_attempts=total_attempts,
        average_percentage=average_percentage,
        highest_percentage=highest_percentage
    )


# ==========================================
# ADMIN - EXAM MANAGEMENT
# ==========================================

@app.route("/admin/exams")
@login_required
def admin_exams():

    if not admin_required():
        return redirect(url_for("dashboard"))

    exams = Exam.query.order_by(
        Exam.created_at.desc()
    ).all()

    exam_data = []

    for exam in exams:

        question_count = Question.query.filter_by(
            exam_id=exam.id
        ).count()

        result_count = Result.query.filter_by(
            exam_id=exam.id
        ).count()

        exam_data.append({
            "exam": exam,
            "question_count": question_count,
            "result_count": result_count
        })

    return render_template(
        "admin_exams.html",
        exam_data=exam_data
    )


# ==========================================
# ADMIN - EDIT EXAMINATION
# ==========================================

@app.route("/admin/exams/<int:exam_id>/edit", methods=["GET", "POST"])
@login_required
def edit_exam(exam_id):

    if not admin_required():
        return redirect(url_for("dashboard"))

    exam = db.session.get(Exam, exam_id)

    if exam is None:
        abort(404)

    # Prepare the schedule values for the edit form.
    # Database values are stored in UTC.
    # The HTML datetime-local fields expect IST values.
    def render_edit_form():

        if exam.available_from:
            exam.available_from_input = (
                make_aware(exam.available_from)
                .astimezone(IST)
                .strftime("%Y-%m-%dT%H:%M")
            )
        else:
            exam.available_from_input = ""

        if exam.available_until:
            exam.available_until_input = (
                make_aware(exam.available_until)
                .astimezone(IST)
                .strftime("%Y-%m-%dT%H:%M")
            )
        else:
            exam.available_until_input = ""

        return render_template(
            "edit_exam.html",
            exam=exam
        )

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        duration_raw = request.form.get("duration", "").strip()

        if not title or not duration_raw:
            flash(
                "Exam title and duration are required.",
                "danger"
            )
            return render_edit_form()

        try:
            duration = int(duration_raw)

        except ValueError:
            flash(
                "Please enter a valid duration.",
                "danger"
            )
            return render_edit_form()

        if duration < 1 or duration > 600:
            flash(
                "Duration must be between 1 and 600 minutes.",
                "danger"
            )
            return render_edit_form()

        # Get schedule values submitted in IST.
        available_from_raw = request.form.get("available_from")
        available_until_raw = request.form.get("available_until")

        if not available_from_raw or not available_until_raw:
            flash(
                "Please select both availability dates and times.",
                "danger"
            )
            return render_edit_form()

        try:
            available_from = parse_ist_datetime(
                available_from_raw
            )

            available_until = parse_ist_datetime(
                available_until_raw
            )

        except ValueError:
            flash(
                "Please enter valid availability dates and times.",
                "danger"
            )
            return render_edit_form()

        if available_until <= available_from:
            flash(
                "Closing date and time must be after opening date and time.",
                "danger"
            )
            return render_edit_form()

        # Update examination details.
        exam.title = title
        exam.description = description
        exam.duration = duration

        # Save schedule in UTC.
        exam.available_from = available_from
        exam.available_until = available_until

        db.session.commit()

        flash(
            "Examination updated successfully!",
            "success"
        )

        return redirect(url_for("admin_exams"))

    return render_edit_form()


# ==========================================
# ADMIN - ACTIVATE / DEACTIVATE EXAM
# ==========================================

@app.route("/admin/exams/<int:exam_id>/toggle-status", methods=["POST"])
@login_required
def toggle_exam_status(exam_id):

    if not admin_required():
        return redirect(url_for("dashboard"))

    exam = db.session.get(Exam, exam_id)

    if exam is None:
        abort(404)

    exam.is_active = not exam.is_active

    db.session.commit()

    if exam.is_active:
        flash("Examination activated successfully!", "success")
    else:
        flash("Examination deactivated successfully!", "success")

    return redirect(url_for("admin_exams"))


# ==========================================
# ADMIN - DELETE EXAMINATION
# ==========================================

@app.route("/admin/exams/<int:exam_id>/delete", methods=["POST"])
@login_required
def delete_exam(exam_id):

    if not admin_required():
        return redirect(url_for("dashboard"))

    exam = db.session.get(Exam, exam_id)

    if exam is None:
        abort(404)

    result_count = Result.query.filter_by(
        exam_id=exam.id
    ).count()

    attempt_count = ExamAttempt.query.filter_by(
        exam_id=exam.id
    ).count()

    if result_count > 0 or attempt_count > 0:

        flash(
            "This examination cannot be deleted because students have already attempted it. Deactivate it instead.",
            "danger"
        )

        return redirect(url_for("admin_exams"))

    Question.query.filter_by(
        exam_id=exam.id
    ).delete(synchronize_session=False)

    db.session.delete(exam)
    db.session.commit()

    flash("Examination deleted successfully!", "success")

    return redirect(url_for("admin_exams"))


# ==========================================
# ADMIN - RESULTS MANAGEMENT
# ==========================================

@app.route("/admin/results")
@login_required
def admin_results():

    if not admin_required():
        return redirect(url_for("dashboard"))

    search_query = request.args.get("q", "").strip()
    selected_exam = request.args.get("exam_id", type=int)

    results_query = db.session.query(
        Result, User, Exam
    ).join(
        User, Result.user_id == User.id
    ).join(
        Exam, Result.exam_id == Exam.id
    )

    if search_query:

        results_query = results_query.filter(
            db.or_(
                User.name.ilike(f"%{search_query}%"),
                User.email.ilike(f"%{search_query}%"),
                Exam.title.ilike(f"%{search_query}%")
            )
        )

    if selected_exam:

        results_query = results_query.filter(
            Result.exam_id == selected_exam
        )

    results = results_query.order_by(
        Result.submitted_at.desc()
    ).all()

    result_data = []

    for result, student, exam in results:

        percentage = 0

        if result.total_marks and result.total_marks > 0:

            percentage = round(
                (result.score / result.total_marks) * 100,
                1
            )

        result_data.append({
            "result": result,
            "student": student,
            "exam": exam,
            "percentage": percentage
        })

    exams = Exam.query.order_by(
        Exam.title.asc()
    ).all()

    return render_template(
        "admin_results.html",
        result_data=result_data,
        exams=exams,
        search_query=search_query,
        selected_exam=selected_exam
    )

# ==========================================
# ADMIN EXAM MONITORING
# ==========================================

@app.route("/admin/exams/<int:exam_id>/monitoring")
@login_required
def admin_exam_monitoring(exam_id):

    if current_user.role != "admin":
        abort(403)

    exam = Exam.query.get_or_404(exam_id)

    # Get all active student accounts
    students = User.query.filter_by(
        role="student",
        account_active=True
    ).order_by(User.name.asc()).all()

    # Get all attempts for this examination
    attempts = ExamAttempt.query.filter_by(
        exam_id=exam.id
    ).order_by(
        ExamAttempt.started_at.desc()
    ).all()

    # Get all results for this examination
    results = Result.query.filter_by(
        exam_id=exam.id
    ).order_by(
        Result.submitted_at.desc()
    ).all()

    # Keep the latest attempt for each student
    latest_attempts = {}

    for attempt in attempts:
        if attempt.user_id not in latest_attempts:
            latest_attempts[attempt.user_id] = attempt

    # Keep the latest result for each student
    latest_results = {}

    for result in results:
        if result.user_id not in latest_results:
            latest_results[result.user_id] = result

    completed_students = []
    live_students = []
    pending_students = []

    for student in students:

        attempt = latest_attempts.get(student.id)
        result = latest_results.get(student.id)

        if attempt and attempt.status == "in_progress":

            live_students.append({
                "student": student,
                "attempt": attempt
            })

        elif attempt and attempt.status == "submitted":

            score = (
                result.score if result
                else attempt.score
            )

            total_marks = (
                result.total_marks if result
                else attempt.total_marks
            )

            submitted_at = (
                result.submitted_at if result
                else attempt.submitted_at
            )

            percentage = (
                round((score / total_marks) * 100, 2)
                if total_marks and score is not None
                else 0
            )

            completed_students.append({
    "student": student,
    "attempt_id": attempt.id,
    "exam": exam,
    "score": score,
    "total_marks": total_marks,
    "percentage": percentage,
    "status": "Passed" if percentage >= 50 else "Failed",
    "submitted_at": submitted_at
})

        elif result:

            percentage = (
                round((result.score / result.total_marks) * 100, 2)
                if result.total_marks
                else 0
            )

            completed_students.append({
                "student": student,
                "exam": exam,
                "score": result.score,
                "total_marks": result.total_marks,
                "percentage": percentage,
                "status": "Passed" if percentage >= 50 else "Failed",
                "submitted_at": result.submitted_at
            })

        else:

            pending_students.append(student)

    return render_template(
        "admin_exam_monitoring.html",
        exam=exam,
        completed_students=completed_students,
        live_students=live_students,
        pending_students=pending_students
    )

# ==========================================
# STUDENT - PROFILE MANAGEMENT
# ==========================================

@app.route("/student/profile", methods=["GET", "POST"])
@login_required
def student_profile():

    if not student_required():
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        action = request.form.get("action", "").strip()

        if action == "update_profile":

            name = request.form.get("name", "").strip()

            if not name or len(name) > 100:

                flash(
                    "Please enter a valid name (maximum 100 characters).",
                    "danger"
                )

            else:

                current_user.name = name
                db.session.commit()

                flash(
                    "Your profile has been updated successfully!",
                    "success"
                )

        elif action == "change_password":

            current_password = request.form.get(
                "current_password", ""
            )

            new_password = request.form.get(
                "new_password", ""
            )

            confirm_password = request.form.get(
                "confirm_password", ""
            )

            if not check_password_hash(
                current_user.password,
                current_password
            ):

                flash(
                    "Your current password is incorrect.",
                    "danger"
                )

            elif len(new_password) < 8:

                flash(
                    "New password must contain at least 8 characters.",
                    "danger"
                )

            elif new_password != confirm_password:

                flash(
                    "New password and confirmation do not match.",
                    "danger"
                )

            elif check_password_hash(
                current_user.password,
                new_password
            ):

                flash(
                    "Your new password must be different from your current password.",
                    "danger"
                )

            else:

                current_user.password = generate_password_hash(
                    new_password
                )

                db.session.commit()

                flash(
                    "Your password has been changed successfully!",
                    "success"
                )

        else:

            flash("Invalid account action.", "danger")

        return redirect(url_for("student_profile"))

    return render_template(
        "student_profile.html",
        student=current_user
    )


# ==========================================
# STUDENT - EXAM INSTRUCTIONS
# ==========================================

@app.route("/exam/<int:exam_id>/instructions")
@login_required
def exam_instructions(exam_id):

    if not student_required():
        return redirect(url_for("dashboard"))

    exam = db.session.get(Exam, exam_id)

    if exam is None:
        abort(404)

    existing_attempt = ExamAttempt.query.filter_by(
        user_id=current_user.id,
        exam_id=exam.id,
        status="in_progress"
    ).order_by(
        ExamAttempt.started_at.desc()
    ).first()

    # Block new access outside the schedule.
    # Existing attempts can still be resumed.
    if not is_exam_available(exam) and not existing_attempt:

        flash(
            "This examination is currently unavailable. "
            "Please check its scheduled availability."
        )

        return redirect(url_for("dashboard"))

    question_count = Question.query.filter_by(
        exam_id=exam.id
    ).count()

    if question_count == 0:

        flash("This examination does not have any questions yet.")
        return redirect(url_for("dashboard"))

    return render_template(
        "exam_instructions.html",
        exam=exam,
        question_count=question_count
    )


# ==========================================
# STUDENT - START OR RESUME EXAM
# ==========================================

@app.route("/exam/<int:exam_id>/start", methods=["POST"])
@login_required
def start_exam(exam_id):

    if not student_required():
        return redirect(url_for("dashboard"))

    exam = db.session.get(Exam, exam_id)

    if exam is None:
        abort(404)

    # Check for an existing unfinished attempt first.
    # Existing attempts can be resumed after the schedule closes.
    existing_attempt = ExamAttempt.query.filter_by(
        user_id=current_user.id,
        exam_id=exam.id,
        status="in_progress"
    ).order_by(
        ExamAttempt.started_at.desc()
    ).first()

    if existing_attempt:

        if make_aware(existing_attempt.expires_at) <= utc_now():

            finalize_attempt(existing_attempt)

            flash("Your previous examination attempt has expired.")

            return redirect(
                url_for(
                    "exam_result",
                    attempt_id=existing_attempt.id
                )
            )

        return redirect(
            url_for(
                "take_exam",
                attempt_id=existing_attempt.id
            )
        )

    # Only new attempts must pass the schedule check.
    if not is_exam_available(exam):

        flash(
            "This examination is currently unavailable. "
            "Please check its scheduled availability."
        )

        return redirect(url_for("dashboard"))

    question_count = Question.query.filter_by(
        exam_id=exam.id
    ).count()

    if question_count == 0:

        flash("This examination has no questions.")
        return redirect(url_for("dashboard"))

    start_time = utc_now()

    expiry_time = start_time + timedelta(
        minutes=exam.duration
    )

    attempt = ExamAttempt(
        user_id=current_user.id,
        exam_id=exam.id,
        started_at=start_time,
        expires_at=expiry_time,
        status="in_progress"
    )

    db.session.add(attempt)
    db.session.flush()

    questions = Question.query.filter_by(
        exam_id=exam.id
    ).all()

    for question in questions:

        db.session.add(
            AttemptAnswer(
                attempt_id=attempt.id,
                question_id=question.id,
                selected_option=None,
                is_marked_for_review=False
            )
        )

    db.session.commit()

    return redirect(
        url_for(
            "take_exam",
            attempt_id=attempt.id
        )
    )


# ==========================================
# SAVE FORM ANSWERS
# ==========================================

def save_attempt_answers(attempt):

    questions = Question.query.filter_by(
        exam_id=attempt.exam_id
    ).all()

    for question in questions:

        answer = get_or_create_attempt_answer(
            attempt,
            question
        )

        field_name = f"answer_{question.id}"

        selected_option = request.form.get(
            field_name, ""
        ).strip().upper()

        if selected_option in ["A", "B", "C", "D"]:
            answer.selected_option = selected_option
        else:
            answer.selected_option = None


# ==========================================
# STUDENT - INSTANT AUTOSAVE
# ==========================================

@app.route(
    "/exam/attempt/<int:attempt_id>/autosave",
    methods=["POST"]
)
@login_required
def autosave_answer(attempt_id):

    if not student_required():

        return jsonify({
            "success": False,
            "message": "Unauthorized access."
        }), 403

    attempt = ExamAttempt.query.filter_by(
        id=attempt_id,
        user_id=current_user.id
    ).first()

    if not attempt:

        return jsonify({
            "success": False,
            "message": "Examination attempt not found."
        }), 404

    if attempt.status != "in_progress":

        return jsonify({
            "success": False,
            "message": "This examination has already been submitted."
        }), 409

    if utc_now() >= make_aware(attempt.expires_at):

        finalize_attempt(attempt)

        return jsonify({
            "success": False,
            "message": "Examination time has expired."
        }), 409

    data = request.get_json(silent=True) or {}

    question_id = data.get("question_id")

    selected_option = str(
        data.get("selected_option") or ""
    ).strip().upper()

    if selected_option and selected_option not in ["A", "B", "C", "D"]:

        return jsonify({
            "success": False,
            "message": "Invalid answer option."
        }), 400

    try:
        question_id = int(question_id)
    except (TypeError, ValueError):

        return jsonify({
            "success": False,
            "message": "Invalid question."
        }), 400

    question = Question.query.filter_by(
        id=question_id,
        exam_id=attempt.exam_id
    ).first()

    if not question:

        return jsonify({
            "success": False,
            "message": "Question not found."
        }), 404

    try:

        answer = get_or_create_attempt_answer(
            attempt,
            question
        )

        answer.selected_option = selected_option or None

        db.session.commit()

        return jsonify({
            "success": True,
            "selected_option": answer.selected_option,
            "message": (
                "Answer cleared successfully."
                if not selected_option
                else "Answer saved successfully."
            )
        })

    except Exception:

        db.session.rollback()

        app.logger.exception("Autosave failed")

        return jsonify({
            "success": False,
            "message": "Unable to save your answer. Please retry."
        }), 500


# ==========================================
# STUDENT - MARK FOR REVIEW
# ==========================================

@app.route(
    "/exam/attempt/<int:attempt_id>/review",
    methods=["POST"]
)
@login_required
def mark_question_for_review(attempt_id):

    if not student_required():

        return jsonify({
            "success": False,
            "message": "Unauthorized access."
        }), 403

    attempt = ExamAttempt.query.filter_by(
        id=attempt_id,
        user_id=current_user.id
    ).first()

    if not attempt:

        return jsonify({
            "success": False,
            "message": "Examination attempt not found."
        }), 404

    if attempt.status != "in_progress":

        return jsonify({
            "success": False,
            "message": "This examination has already been submitted."
        }), 409

    if utc_now() >= make_aware(attempt.expires_at):

        finalize_attempt(attempt)

        return jsonify({
            "success": False,
            "message": "Examination time has expired."
        }), 409

    data = request.get_json(silent=True) or {}

    question_id = data.get("question_id")
    is_marked = data.get("is_marked_for_review")

    if not isinstance(is_marked, bool):

        return jsonify({
            "success": False,
            "message": "Invalid review status."
        }), 400

    try:
        question_id = int(question_id)
    except (TypeError, ValueError):

        return jsonify({
            "success": False,
            "message": "Invalid question."
        }), 400

    question = Question.query.filter_by(
        id=question_id,
        exam_id=attempt.exam_id
    ).first()

    if not question:

        return jsonify({
            "success": False,
            "message": "Question not found."
        }), 404

    try:

        answer = get_or_create_attempt_answer(
            attempt,
            question
        )

        answer.is_marked_for_review = is_marked

        db.session.commit()

        return jsonify({
            "success": True,
            "is_marked_for_review": answer.is_marked_for_review,
            "message": (
                "Question marked for review."
                if is_marked
                else "Review mark removed."
            )
        })

    except Exception:

        db.session.rollback()

        app.logger.exception("Review update failed")

        return jsonify({
            "success": False,
            "message": "Unable to update review status. Please retry."
        }), 500


# ==========================================
# STUDENT - TAKE EXAM
# ==========================================

@app.route(
    "/exam/attempt/<int:attempt_id>",
    methods=["GET", "POST"]
)
@login_required
def take_exam(attempt_id):

    if not student_required():
        return redirect(url_for("dashboard"))

    attempt = ExamAttempt.query.filter_by(
        id=attempt_id,
        user_id=current_user.id
    ).first_or_404()

    if attempt.status != "in_progress":

        return redirect(
            url_for("exam_result", attempt_id=attempt.id)
        )

    exam = db.session.get(Exam, attempt.exam_id)

    if not exam:
        abort(404)

    current_time = utc_now()
    expiry_time = make_aware(attempt.expires_at)

    # The availability closing time does not interrupt
    # an attempt that was already started.
    if current_time >= expiry_time:

        if request.method == "POST":
            save_attempt_answers(attempt)

        finalize_attempt(attempt)

        flash(
            "Your examination time has ended. Your answers have been submitted."
        )

        return redirect(
            url_for("exam_result", attempt_id=attempt.id)
        )

    if request.method == "POST":

        save_attempt_answers(attempt)

        action = request.form.get(
            "action", "save"
        ).strip().lower()

        if action != "submit":

            db.session.commit()

            flash("Your answers have been saved successfully!")

            return redirect(
                url_for("take_exam", attempt_id=attempt.id)
            )

        finalize_attempt(attempt)

        flash("Your examination has been submitted successfully!")

        return redirect(
            url_for("exam_result", attempt_id=attempt.id)
        )

    questions = Question.query.filter_by(
        exam_id=exam.id
    ).order_by(Question.id.asc()).all()

    question_data = []

    for question in questions:

        question_data.append({
            "id": question.id,
            "question_text": question.question_text,
            "option_a": question.option_a,
            "option_b": question.option_b,
            "option_c": question.option_c,
            "option_d": question.option_d,
            "marks": question.marks
        })

    saved_answers = {
        answer.question_id: answer.selected_option
        for answer in attempt.answers
    }

    marked_question_ids = [
        answer.question_id
        for answer in attempt.answers
        if answer.is_marked_for_review
    ]

    remaining_seconds = max(
        0,
        int((expiry_time - current_time).total_seconds())
    )

    return render_template(
        "exam.html",
        attempt=attempt,
        exam_title=exam.title,
        exam_duration=exam.duration,
        questions=question_data,
        saved_answers=saved_answers,
        marked_question_ids=marked_question_ids,
        remaining_seconds=remaining_seconds
    )


# ==========================================
# STUDENT / ADMIN - EXAM RESULT
# ==========================================

@app.route("/exam/result/<int:attempt_id>")
@login_required
def exam_result(attempt_id):

    attempt = ExamAttempt.query.get_or_404(attempt_id)

    # Students can only view their own results.
    if current_user.role == "student":

        if attempt.user_id != current_user.id:
            abort(403)

    # Only students and admins can view results.
    elif current_user.role != "admin":
        abort(403)

    # Only submitted attempts can show results.
    if attempt.status != "submitted":

        if current_user.role == "admin":
            flash("This examination has not been submitted yet.")
            return redirect(
                url_for(
                    "admin_exam_monitoring",
                    exam_id=attempt.exam_id
                )
            )

        return redirect(
            url_for("take_exam", attempt_id=attempt.id)
        )

    exam = db.session.get(Exam, attempt.exam_id)

    if not exam:
        abort(404)

    result = Result.query.filter_by(
        user_id=attempt.user_id,
        exam_id=attempt.exam_id,
        submitted_at=attempt.submitted_at
    ).first()

    if not result:

        flash("The examination result could not be found.")

        if current_user.role == "admin":
            return redirect(
                url_for(
                    "admin_exam_monitoring",
                    exam_id=attempt.exam_id
                )
            )

        return redirect(url_for("dashboard"))

    questions = Question.query.filter_by(
        exam_id=exam.id
    ).order_by(Question.id.asc()).all()

    answer_map = {
        answer.question_id: answer.selected_option
        for answer in attempt.answers
    }

    question_analysis = []

    correct_count = 0
    wrong_count = 0
    unanswered_count = 0

    for index, question in enumerate(questions, start=1):

        selected_option = answer_map.get(question.id)

        if selected_option not in ["A", "B", "C", "D"]:
            selected_option = None

        correct_option = question.correct_option

        is_correct = selected_option == correct_option
        is_unanswered = selected_option is None

        if is_correct:
            status = "correct"
            correct_count += 1
            marks_awarded = question.marks

        elif is_unanswered:
            status = "unanswered"
            unanswered_count += 1
            marks_awarded = 0

        else:
            status = "wrong"
            wrong_count += 1
            marks_awarded = 0

        selected_text = None

        if selected_option:
            selected_text = getattr(
                question,
                f"option_{selected_option.lower()}"
            )

        correct_text = getattr(
            question,
            f"option_{correct_option.lower()}"
        )

        question_analysis.append({
            "number": index,
            "question": question,
            "selected_option": selected_option,
            "selected_text": selected_text,
            "correct_option": correct_option,
            "correct_text": correct_text,
            "status": status,
            "is_correct": is_correct,
            "is_unanswered": is_unanswered,
            "marks": question.marks,
            "marks_awarded": marks_awarded,
            "explanation": (
                question.explanation
                or "No explanation has been provided for this question yet."
            )
        })

    return render_template(
        "result.html",
        result=result,
        exam=exam,
        score=result.score,
        total_marks=result.total_marks,
        question_analysis=question_analysis,
        correct_count=correct_count,
        wrong_count=wrong_count,
        unanswered_count=unanswered_count,
        total_questions=len(questions)
    )

# ==========================================
# DASHBOARD
# ==========================================

@app.route("/dashboard")
@login_required
def dashboard():

    # ======================================
    # ADMIN ANALYTICS DASHBOARD
    # ======================================

    if current_user.role == "admin":

        total_students = User.query.filter_by(
            role="student"
        ).count()

        total_exams = Exam.query.count()

        active_exams = Exam.query.filter_by(
            is_active=True
        ).count()

        total_results = Result.query.count()

        all_results = Result.query.order_by(
            Result.submitted_at.desc()
        ).all()

        percentages = []

        for result in all_results:

            if result.total_marks and result.total_marks > 0:

                percentage = (
                    result.score / result.total_marks
                ) * 100

                percentages.append(percentage)

        average_score = (
            round(sum(percentages) / len(percentages), 1)
            if percentages else 0
        )

        highest_score = (
            round(max(percentages), 1)
            if percentages else 0
        )

        lowest_score = (
            round(min(percentages), 1)
            if percentages else 0
        )

        recent_exams = Exam.query.order_by(
            Exam.created_at.desc()
        ).limit(5).all()

        recent_submissions = []

        for result in all_results[:8]:

            student = db.session.get(
                User,
                result.user_id
            )

            exam = db.session.get(
                Exam,
                result.exam_id
            )

            percentage = 0

            if result.total_marks and result.total_marks > 0:

                percentage = round(
                    (result.score / result.total_marks) * 100,
                    1
                )

            recent_submissions.append({
                "student_name": (
                    student.name if student else "Unknown Student"
                ),
                "exam_title": (
                    exam.title if exam else "Deleted Examination"
                ),
                "score": result.score,
                "total_marks": result.total_marks,
                "percentage": percentage,
                "submitted_at": result.submitted_at
            })

        today = utc_now().date()

        chart_labels = []
        chart_values = []

        for days_ago in range(6, -1, -1):

            target_date = today - timedelta(
                days=days_ago
            )

            chart_labels.append(
                target_date.strftime("%d %b")
            )

            daily_count = 0

            for result in all_results:

                if result.submitted_at:

                    submitted_date = make_aware(
                        result.submitted_at
                    ).date()

                    if submitted_date == target_date:
                        daily_count += 1

            chart_values.append(daily_count)

        return render_template(
            "admin_dashboard.html",
            total_students=total_students,
            total_exams=total_exams,
            active_exams=active_exams,
            total_results=total_results,
            recent_exams=recent_exams,
            average_score=average_score,
            highest_score=highest_score,
            lowest_score=lowest_score,
            recent_submissions=recent_submissions,
            chart_labels=chart_labels,
            chart_values=chart_values
        )

    
     # ======================================
    # STUDENT DASHBOARD
    # ======================================

    # Get unfinished attempts first.
    # Students must be able to resume these even if an exam closes.
    unfinished_attempts = ExamAttempt.query.filter_by(
        user_id=current_user.id,
        status="in_progress"
    ).order_by(
        ExamAttempt.started_at.desc()
    ).all()

    active_attempts = {}

    for attempt in unfinished_attempts:

        if attempt.exam_id not in active_attempts:
            active_attempts[attempt.exam_id] = attempt

    # Get all examinations.
    all_exams = Exam.query.order_by(
        Exam.created_at.desc()
    ).all()

    now = utc_now()
    next_24_hours = now + timedelta(hours=24)

    # ======================================
    # AVAILABLE EXAMINATIONS
    # ======================================

    # Preserve the existing behaviour:
    # available exams and unfinished attempts are shown.
    available_exams = [
        exam for exam in all_exams
        if (
            is_exam_available(exam, now)
            or exam.id in active_attempts
        )
    ]

    # ======================================
    # LIVE EXAMINATIONS
    # ======================================

    live_exams = []

    for exam in all_exams:

        # Only published exams can be live.
        if not exam.is_active:
            continue

        # Exclude exams that have not opened yet.
        if exam.available_from:

            available_from = make_aware(
                exam.available_from
            )

            if available_from > now:
                continue

        # Exclude exams that have already closed.
        if exam.available_until:

            available_until = make_aware(
                exam.available_until
            )

            if now >= available_until:
                continue

        # Keep exams that are currently available.
        if is_exam_available(exam, now):

            if exam.available_from:
                exam.available_from_ist = (
                    make_aware(exam.available_from)
                    .astimezone(IST)
                )
            else:
                exam.available_from_ist = None

            if exam.available_until:
                exam.available_until_ist = (
                    make_aware(exam.available_until)
                    .astimezone(IST)
                )
            else:
                exam.available_until_ist = None

            live_exams.append(exam)

    # ======================================
    # SCHEDULED EXAMINATIONS
    # ======================================

    scheduled_exams = []

    for exam in all_exams:

        # Ignore unpublished examinations.
        if not exam.is_active:
            continue

        # A scheduled exam must have an opening time.
        if not exam.available_from:
            continue

        available_from = make_aware(
            exam.available_from
        )

        # Ignore exams that have already opened.
        if available_from <= now:
            continue

        # Ignore exams that close before they open.
        if (
            exam.available_until
            and make_aware(exam.available_until) <= now
        ):
            continue

        # Show only exams opening within the next 24 hours.
        if available_from <= next_24_hours:

            exam.available_from_ist = (
                available_from.astimezone(IST)
            )

            exam.available_until_ist = (
                make_aware(exam.available_until).astimezone(IST)
                if exam.available_until
                else None
            )

            # JavaScript uses this timestamp for browser notifications.
            exam.opening_timestamp_ms = int(
                available_from.timestamp() * 1000
            )

            scheduled_exams.append(exam)

    # Display scheduled exams in opening-time order.
    scheduled_exams.sort(
        key=lambda exam: exam.available_from
    )

    # Keep the old variable name available in case
    # the existing dashboard template still uses it.
    upcoming_exams = scheduled_exams

    # ======================================
    # RECENT STUDENT RESULTS
    # ======================================

    student_results = Result.query.filter_by(
        user_id=current_user.id
    ).order_by(
        Result.submitted_at.desc()
    ).limit(5).all()

    # Attach the corresponding submitted attempt
    # so students can reopen answer explanations.
    for result in student_results:

        matching_attempt = ExamAttempt.query.filter_by(
            user_id=current_user.id,
            exam_id=result.exam_id,
            submitted_at=result.submitted_at,
            status="submitted"
        ).first()

        result.attempt_id = (
            matching_attempt.id
            if matching_attempt else None
        )

    # ======================================
    # RENDER STUDENT DASHBOARD
    # ======================================

    return render_template(
        "student_dashboard.html",
        available_exams=available_exams,
        upcoming_exams=upcoming_exams,
        scheduled_exams=scheduled_exams,
        live_exams=live_exams,
        student_results=student_results,
        active_attempts=active_attempts
    )

# ==========================================
# STUDENT - HELP AND FAQ
# ==========================================

@app.route("/student/help")
@login_required
def student_help():

    if not student_required():
        return redirect(url_for("dashboard"))

    faqs = [

        {
            "category": "Login & Account",
            "question": "How do I log in to my student account?",
            "answer": (
                "Open the ExamPro login page. Enter your registered "
                "email address and password, then click Login. "
                "If your account is active, you will be redirected "
                "to your Student Dashboard."
            )
        },

        {
            "category": "Login & Account",
            "question": "Why can't I log in to my account?",
            "answer": (
                "First, check that your email address and password "
                "are correct. If you still cannot log in, your account "
                "may have been deactivated by the administrator. "
                "Please contact your administrator for assistance."
            )
        },

        {
            "category": "Login & Account",
            "question": "Can I change my name or password?",
            "answer": (
                "Yes. Open My Profile from the student navigation menu. "
                "You can update your name and use the Change Password "
                "section to set a new password."
            )
        },

        {
            "category": "Examinations",
            "question": "How do I start an examination?",
            "answer": (
                "Open your Student Dashboard. Find the examination "
                "under Live Examinations or Available Examinations. "
                "Click Start Exam, read the instructions, and then "
                "click the start button to begin."
            )
        },

        {
            "category": "Examinations",
            "question": "Why can't I see an examination?",
            "answer": (
                "An examination may not be published yet, may be "
                "scheduled for a future date, or may have passed "
                "its closing time. Check your dashboard again "
                "during the scheduled availability period."
            )
        },

        {
            "category": "Examinations",
            "question": "Can I start an examination before its scheduled time?",
            "answer": (
                "No. You can start a new examination only when "
                "it becomes available according to the schedule "
                "set by the administrator."
            )
        },

        {
            "category": "During an Examination",
            "question": "Are my answers saved automatically?",
            "answer": (
                "Yes. ExamPro automatically saves your selected "
                "answers. You should still ensure that the page "
                "shows that your answers have been saved."
            )
        },

        {
            "category": "During an Examination",
            "question": "What happens if my internet connection is lost?",
            "answer": (
                "Try reconnecting to the internet and reopening "
                "your examination. Your previously saved answers "
                "should remain available. However, answers that "
                "were not successfully saved before the connection "
                "was lost may not be available."
            )
        },

        {
            "category": "During an Examination",
            "question": "What happens when the examination timer reaches zero?",
            "answer": (
                "When the examination time expires, ExamPro "
                "automatically submits your attempt using the "
                "answers saved in the system."
            )
        },

        {
            "category": "During an Examination",
            "question": "What does Mark for Review mean?",
            "answer": (
                "Mark for Review helps you identify questions "
                "that you want to revisit before submitting "
                "your examination. It does not select an answer "
                "or change your score."
            )
        },

        {
            "category": "Results",
            "question": "Where can I view my examination results?",
            "answer": (
                "Your recent examination results are displayed "
                "on your Student Dashboard. You can also open "
                "the result to review your answers and explanations "
                "when they are available."
            )
        },

        {
            "category": "Results",
            "question": "Why is my result not visible?",
            "answer": (
                "Your result becomes available after your "
                "examination has been submitted successfully. "
                "Refresh your dashboard and check the Recent "
                "Results section."
            )
        },

        {
            "category": "Results",
            "question": "Can I review my answers after submitting?",
            "answer": (
                "Yes. Open a submitted examination result from "
                "your dashboard. You can review your selected "
                "answers, correct answers, and explanations "
                "where provided."
            )
        }

    ]

    return render_template(
        "student_help.html",
        faqs=faqs
    )

# ==========================================
# LOGOUT
# ==========================================

@app.route("/logout")
@login_required
def logout():

    logout_user()

    flash("You have been logged out.")

    return redirect(url_for("login"))


# ==========================================
# DATABASE INITIALIZATION
# ==========================================


with app.app_context():

    db.create_all()

    ensure_review_column()
    ensure_explanation_column()
    ensure_schedule_columns()
    ensure_user_access_columns()

    # Set up accounts inside Flask application context.
    create_default_accounts()



# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":
    app.run(debug=True)
