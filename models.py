
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime, timezone


db = SQLAlchemy()


# ==========================================
# 1. USER MODEL
# ==========================================

class User(UserMixin, db.Model):

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100), nullable=False)

    email = db.Column(db.String(120), unique=True, nullable=False)

    password = db.Column(db.String(255), nullable=False)

    role = db.Column(
        db.String(20),
        default="student",
        nullable=False
    )
    account_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    subscription_plan = db.Column(
        db.String(20),
        default="free",
        nullable=False
    )

    subscription_expires_at = db.Column(
        db.DateTime,
        nullable=True
    )
    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )

    results = db.relationship(
        "Result",
        backref="student",
        lazy=True
    )

    attempts = db.relationship(
        "ExamAttempt",
        backref="student",
        lazy=True,
        cascade="all, delete-orphan"
    )


# ==========================================
# 2. EXAM MODEL
# ==========================================

class Exam(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(150), nullable=False)

    description = db.Column(db.Text)

    duration = db.Column(db.Integer, nullable=False)

    is_active = db.Column(
        db.Boolean,
        default=True
    )

    # NEW: Exam availability schedule.
    # These dates are stored in UTC.
    available_from = db.Column(
        db.DateTime,
        nullable=True
    )

    available_until = db.Column(
        db.DateTime,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )

    questions = db.relationship(
        "Question",
        backref="exam",
        lazy=True,
        cascade="all, delete-orphan"
    )

    results = db.relationship(
        "Result",
        backref="exam",
        lazy=True
    )

    attempts = db.relationship(
        "ExamAttempt",
        backref="exam",
        lazy=True,
        cascade="all, delete-orphan"
    )


# ==========================================
# 3. QUESTION MODEL
# ==========================================

class Question(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    exam_id = db.Column(
        db.Integer,
        db.ForeignKey("exam.id"),
        nullable=False
    )

    question_text = db.Column(
        db.Text,
        nullable=False
    )

    option_a = db.Column(
        db.String(255),
        nullable=False
    )

    option_b = db.Column(
        db.String(255),
        nullable=False
    )

    option_c = db.Column(
        db.String(255),
        nullable=False
    )

    option_d = db.Column(
        db.String(255),
        nullable=False
    )

    correct_option = db.Column(
        db.String(1),
        nullable=False
    )

    marks = db.Column(
        db.Integer,
        default=1
    )

    explanation = db.Column(
        db.Text,
        nullable=True
    )

    attempt_answers = db.relationship(
        "AttemptAnswer",
        backref="question",
        lazy=True
    )


# ==========================================
# 4. RESULT MODEL
# ==========================================

class Result(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    exam_id = db.Column(
        db.Integer,
        db.ForeignKey("exam.id"),
        nullable=False
    )

    score = db.Column(
        db.Integer,
        nullable=False
    )

    total_marks = db.Column(
        db.Integer,
        nullable=False
    )

    submitted_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )


# ==========================================
# 5. EXAM ATTEMPT MODEL
# ==========================================

class ExamAttempt(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    exam_id = db.Column(
        db.Integer,
        db.ForeignKey("exam.id"),
        nullable=False
    )

    started_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    expires_at = db.Column(
        db.DateTime,
        nullable=False
    )

    submitted_at = db.Column(
        db.DateTime,
        nullable=True
    )

    status = db.Column(
        db.String(20),
        default="in_progress",
        nullable=False
    )

    score = db.Column(
        db.Integer,
        nullable=True
    )

    total_marks = db.Column(
        db.Integer,
        nullable=True
    )

    answers = db.relationship(
        "AttemptAnswer",
        backref="attempt",
        lazy=True,
        cascade="all, delete-orphan"
    )


# ==========================================
# 6. ATTEMPT ANSWER MODEL
# ==========================================

class AttemptAnswer(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    attempt_id = db.Column(
        db.Integer,
        db.ForeignKey("exam_attempt.id"),
        nullable=False
    )

    question_id = db.Column(
        db.Integer,
        db.ForeignKey("question.id"),
        nullable=False
    )

    selected_option = db.Column(
        db.String(1),
        nullable=True
    )

    is_marked_for_review = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    __table_args__ = (
        db.UniqueConstraint(
            "attempt_id",
            "question_id",
            name="unique_attempt_question"
        ),
    )
