
import os
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
import random

from dotenv import load_dotenv
from flask import Flask, render_template, redirect, url_for, flash, request, abort
from flask_login import (
    LoginManager, login_user, logout_user, login_required, current_user
)
from flask_wtf import FlaskForm, CSRFProtect
from wtforms import (
    StringField, PasswordField, SelectField,
    SubmitField, IntegerField
)
from wtforms.validators import (
    DataRequired, Email, Length, EqualTo,
    ValidationError, NumberRange
)
from models import (
    db,
    User,
    Wallet,
    WalletTransaction,
    WithdrawalRequest,
    QuizQuestion,
    DailyQuizAssignment,
    QuizAttempt,
       MathQuestion,
    DailyMathAssignment,
    MathAttempt,
     GeneralKnowledgeAssignment,
    GeneralKnowledgeAttempt,
    WordPuzzleQuestion,
    DailyWordPuzzleAssignment,
    WordPuzzleAttempt
)
load_dotenv()

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-only-change-this-key")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL", "sqlite:///nuvopoint.db"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

if not app.config["SECRET_KEY"] or app.config["SECRET_KEY"] == "dev-only-change-this-key":
    print("WARNING: Set a private SECRET_KEY in your .env file.")

db.init_app(app)

csrf = CSRFProtect(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access that page."
login_manager.login_message_category = "info"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))
def admin_required(view):
    from functools import wraps

    @wraps(view)
    @login_required
    def wrapped_view(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view


class SignupForm(FlaskForm):
    full_name = StringField("Full name", validators=[
        DataRequired(), Length(min=2, max=120)
    ])
    email = StringField("Email address", validators=[
        DataRequired(), Email(), Length(max=254)
    ])
    phone = StringField("Phone number", validators=[
        DataRequired(), Length(min=7, max=30)
    ])
    country = SelectField("Country", choices=[
        ("Rwanda", "Rwanda"),
        ("Uganda", "Uganda"),
        ("Kenya", "Kenya"),
        ("Tanzania", "Tanzania"),
        ("Other", "Other")
    ], validators=[DataRequired()])
    password = PasswordField("Password", validators=[
        DataRequired(), Length(min=8, max=128)
    ])
    confirm_password = PasswordField("Confirm password", validators=[
        DataRequired(), EqualTo("password", message="Passwords must match.")
    ])
    submit = SubmitField("Create account")

    def validate_email(self, field):
        if User.query.filter_by(email=field.data.strip().lower()).first():
            raise ValidationError("This email is already registered.")

    def validate_phone(self, field):
        if User.query.filter_by(phone=field.data.strip()).first():
            raise ValidationError("This phone number is already registered.")


class LoginForm(FlaskForm):
    identifier = StringField("Email or phone number", validators=[DataRequired()])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Log in")

class WithdrawalForm(FlaskForm):
    points = IntegerField(
        "Points to withdraw",
        validators=[
            DataRequired(),
            NumberRange(min=5000, message="Minimum withdrawal is 5,000 points.")
        ]
    )

    payment_method = SelectField(
        "Payment method",
        choices=[
            ("mobile_money", "Mobile Money"),
            ("bank_transfer", "Bank Transfer"),
            ("paypal", "PayPal")
        ],
        validators=[DataRequired()]
    )

    payment_details = StringField(
        "Payment account details",
        validators=[
            DataRequired(),
            Length(min=5, max=255)
        ]
    )

    submit = SubmitField("Request withdrawal")



@app.route("/")
def home():
    return render_template("index.html")



@app.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    form = SignupForm()

    if form.validate_on_submit():
        user = User(
            full_name=form.full_name.data.strip(),
            email=form.email.data.strip().lower(),
            phone=form.phone.data.strip(),
            country=form.country.data,
        )
        user.set_password(form.password.data)

        try:
            db.session.add(user)
            db.session.flush()

            wallet = Wallet(user_id=user.id)
            db.session.add(wallet)

            db.session.commit()

            login_user(user)
            flash("Your Nuvopoint account has been created.", "success")
            return redirect(url_for("dashboard"))

        except Exception:
            db.session.rollback()
            flash("Account creation failed. Please try again.", "danger")

    return render_template("signup.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    form = LoginForm()

    if form.validate_on_submit():
        identifier = form.identifier.data.strip()

        user = User.query.filter(
            db.or_(
                db.func.lower(User.email) == identifier.lower(),
                User.phone == identifier
            )
        ).first()

        if user and user.check_password(form.password.data):
            login_user(user, remember=True)

            next_page = request.args.get("next")
            if next_page and next_page.startswith("/") and not next_page.startswith("//"):
                return redirect(next_page)

            return redirect(url_for("dashboard"))

        flash("Incorrect email/phone or password.", "danger")

    return render_template("login.html", form=form)

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))


@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")


@app.route("/compete")
@login_required
def compete():
    return render_template("compete.html")

RWANDA_TZ = ZoneInfo("Africa/Kigali")


def get_today_rwanda():
    return datetime.now(RWANDA_TZ).date()


def get_daily_earned_points(wallet):
    today = get_today_rwanda()

    start_local = datetime.combine(
        today, datetime.min.time(), tzinfo=RWANDA_TZ
    )
    end_local = datetime.combine(
        today + timedelta(days=1),
        datetime.min.time(),
        tzinfo=RWANDA_TZ
    )

    start_utc = start_local.astimezone(
        ZoneInfo("UTC")
    ).replace(tzinfo=None)

    end_utc = end_local.astimezone(
        ZoneInfo("UTC")
    ).replace(tzinfo=None)

    transactions = WalletTransaction.query.filter(
        WalletTransaction.wallet_id == wallet.id,
        WalletTransaction.points_delta > 0,
        WalletTransaction.created_at >= start_utc,
        WalletTransaction.created_at < end_utc
    ).all()

    return sum(item.points_delta for item in transactions)


def get_or_create_daily_assignments(user_id):
    today = get_today_rwanda()

    assignments = (
        DailyQuizAssignment.query
        .filter_by(user_id=user_id, quiz_date=today)
        .order_by(DailyQuizAssignment.position.asc())
        .all()
    )

    if len(assignments) >= 10:
        return assignments

    already_assigned = {item.question_id for item in assignments}

    recent_date = today - timedelta(days=7)

    recent_assignments = (
        DailyQuizAssignment.query
        .filter(
            DailyQuizAssignment.user_id == user_id,
            DailyQuizAssignment.quiz_date >= recent_date
        )
        .all()
    )

    recently_used_ids = {
        item.question_id for item in recent_assignments
    }

    available_questions = QuizQuestion.query.filter(
    QuizQuestion.is_active.is_(True),
    db.or_(
        QuizQuestion.category.is_(None),
        QuizQuestion.category != "general_knowledge"
    )
).all()

    preferred_questions = [
        question for question in available_questions
        if question.id not in recently_used_ids
        and question.id not in already_assigned
    ]

    fallback_questions = [
        question for question in available_questions
        if question.id not in already_assigned
    ]

    remaining = 10 - len(assignments)

    selected_questions = preferred_questions

    if len(selected_questions) < remaining:
        selected_questions = fallback_questions

    random.shuffle(selected_questions)

    selected_questions = selected_questions[:remaining]

    for question in selected_questions:
        assignment = DailyQuizAssignment(
            user_id=user_id,
            question_id=question.id,
            quiz_date=today,
            position=len(assignments) + 1
        )

        db.session.add(assignment)
        assignments.append(assignment)

    db.session.commit()

    return assignments


@app.route("/daily-quiz")
@login_required
def daily_quiz():
    wallet = Wallet.query.filter_by(
        user_id=current_user.id
    ).first()

    if wallet is None:
        wallet = Wallet(user_id=current_user.id)
        db.session.add(wallet)
        db.session.commit()

    assignments = get_or_create_daily_assignments(
        current_user.id
    )

    unanswered_assignment = None

    for assignment in assignments:
        attempt = QuizAttempt.query.filter_by(
            assignment_id=assignment.id
        ).first()

        if attempt is None:
            unanswered_assignment = assignment
            break

    daily_points = get_daily_earned_points(wallet)

    if unanswered_assignment is None:
        return render_template(
            "daily_quiz.html",
            completed=True,
            total_questions=len(assignments),
            daily_points=daily_points,
            wallet=wallet
        )

    question = QuizQuestion.query.get_or_404(
        unanswered_assignment.question_id
    )

    return render_template(
        "daily_quiz.html",
        completed=False,
        assignment=unanswered_assignment,
        question=question,
        question_number=unanswered_assignment.position,
        total_questions=len(assignments),
        daily_points=daily_points,
        wallet=wallet
    )


@app.route(
    "/daily-quiz/answer/<int:assignment_id>",
    methods=["POST"]
)
@login_required
def submit_daily_quiz_answer(assignment_id):
    assignment = DailyQuizAssignment.query.filter_by(
        id=assignment_id,
        user_id=current_user.id,
        quiz_date=get_today_rwanda()
    ).first_or_404()

    existing_attempt = QuizAttempt.query.filter_by(
        assignment_id=assignment.id
    ).first()

    if existing_attempt:
        flash("You have already answered this question.", "info")
        return redirect(url_for("daily_quiz"))

    selected_option = request.form.get(
        "selected_option", ""
    ).strip().upper()

    if selected_option not in ["A", "B", "C", "D"]:
        flash("Please select one answer.", "danger")
        return redirect(url_for("daily_quiz"))

    question = QuizQuestion.query.get_or_404(
        assignment.question_id
    )

    is_correct = selected_option == question.correct_option

    wallet = Wallet.query.filter_by(
        user_id=current_user.id
    ).first()

    if wallet is None:
        wallet = Wallet(user_id=current_user.id)
        db.session.add(wallet)
        db.session.flush()

    points_awarded = 0
    feedback_message = ""

    if is_correct:
        daily_points = get_daily_earned_points(wallet)

        if daily_points + 5 <= 97:
            points_awarded = 5
            wallet.points_balance += points_awarded
            wallet.total_points_earned += points_awarded

            transaction = WalletTransaction(
                wallet_id=wallet.id,
                transaction_type="daily_quiz",
                points_delta=points_awarded,
                description="Correct answer in Daily Quiz.",
                reference=f"daily_quiz_{assignment.id}"
            )
            db.session.add(transaction)

            feedback_message = (
                "Correct! You earned 5 points."
            )
        else:
            feedback_message = (
                "Correct answer, but you have reached "
                "today's 97-point earning limit."
            )
    else:
        feedback_message = (
            "Incorrect answer. The correct answer is "
            f"{question.correct_option}: "
            f"{getattr(question, 'option_' + question.correct_option.lower())}"
        )

    attempt = QuizAttempt(
        assignment_id=assignment.id,
        selected_option=selected_option,
        is_correct=is_correct,
        points_awarded=points_awarded
    )

    try:
        db.session.add(attempt)
        db.session.commit()
    except Exception:
        db.session.rollback()
        flash("Your answer could not be saved. Please try again.", "danger")
        return redirect(url_for("daily_quiz"))

    return render_template(
        "daily_quiz.html",
        answered=True,
        completed=False,
        assignment=assignment,
        question=question,
        selected_option=selected_option,
        is_correct=is_correct,
        points_awarded=points_awarded,
        feedback_message=feedback_message,
        next_url=url_for("daily_quiz"),
        total_questions=10,
        question_number=assignment.position,
        daily_points=get_daily_earned_points(wallet),
        wallet=wallet
    )

def get_or_create_daily_math_assignments(user_id):
    today = get_today_rwanda()

    assignments = (
        DailyMathAssignment.query
        .filter_by(user_id=user_id, math_date=today)
        .order_by(DailyMathAssignment.position.asc())
        .all()
    )

    if len(assignments) >= 5:
        return assignments

    already_assigned = {item.question_id for item in assignments}

    recent_date = today - timedelta(days=7)

    recent_assignments = (
        DailyMathAssignment.query
        .filter(
            DailyMathAssignment.user_id == user_id,
            DailyMathAssignment.math_date >= recent_date
        )
        .all()
    )

    recently_used_ids = {
        item.question_id for item in recent_assignments
    }

    available_questions = MathQuestion.query.filter_by(
        is_active=True
    ).all()

    preferred_questions = [
        question for question in available_questions
        if question.id not in recently_used_ids
        and question.id not in already_assigned
    ]

    fallback_questions = [
        question for question in available_questions
        if question.id not in already_assigned
    ]

    remaining = 5 - len(assignments)

    selected_questions = preferred_questions

    if len(selected_questions) < remaining:
        selected_questions = fallback_questions

    random.shuffle(selected_questions)
    selected_questions = selected_questions[:remaining]

    for question in selected_questions:
        assignment = DailyMathAssignment(
            user_id=user_id,
            question_id=question.id,
            math_date=today,
            position=len(assignments) + 1
        )

        db.session.add(assignment)
        assignments.append(assignment)

    db.session.commit()

    return assignments


@app.route("/math-challenge")
@login_required
def math_challenge():
    wallet = Wallet.query.filter_by(
        user_id=current_user.id
    ).first()

    if wallet is None:
        wallet = Wallet(user_id=current_user.id)
        db.session.add(wallet)
        db.session.commit()

    assignments = get_or_create_daily_math_assignments(
        current_user.id
    )

    unanswered_assignment = None

    for assignment in assignments:
        attempt = MathAttempt.query.filter_by(
            assignment_id=assignment.id
        ).first()

        if attempt is None:
            unanswered_assignment = assignment
            break

    daily_points = get_daily_earned_points(wallet)

    if unanswered_assignment is None:
        return render_template(
            "math_challenge.html",
            completed=True,
            total_questions=len(assignments),
            daily_points=daily_points,
            wallet=wallet
        )

    question = MathQuestion.query.get_or_404(
        unanswered_assignment.question_id
    )

    return render_template(
        "math_challenge.html",
        completed=False,
        assignment=unanswered_assignment,
        question=question,
        question_number=unanswered_assignment.position,
        total_questions=len(assignments),
        daily_points=daily_points,
        wallet=wallet
    )


@app.route(
    "/math-challenge/answer/<int:assignment_id>",
    methods=["POST"]
)
@login_required
def submit_math_challenge_answer(assignment_id):
    assignment = DailyMathAssignment.query.filter_by(
        id=assignment_id,
        user_id=current_user.id,
        math_date=get_today_rwanda()
    ).first_or_404()

    existing_attempt = MathAttempt.query.filter_by(
        assignment_id=assignment.id
    ).first()

    if existing_attempt:
        flash("You have already answered this question.", "info")
        return redirect(url_for("math_challenge"))

    selected_option = request.form.get(
        "selected_option", ""
    ).strip().upper()

    if selected_option not in ["A", "B", "C", "D"]:
        flash("Please select one answer.", "danger")
        return redirect(url_for("math_challenge"))

    question = MathQuestion.query.get_or_404(
        assignment.question_id
    )

    is_correct = selected_option == question.correct_option

    wallet = Wallet.query.filter_by(
        user_id=current_user.id
    ).first()

    if wallet is None:
        wallet = Wallet(user_id=current_user.id)
        db.session.add(wallet)
        db.session.flush()

    points_awarded = 0

    if is_correct:
        daily_points = get_daily_earned_points(wallet)

        if daily_points + 1 <= 97:
            points_awarded = 1

            wallet.points_balance += 1
            wallet.total_points_earned += 1

            transaction = WalletTransaction(
                wallet_id=wallet.id,
                transaction_type="math_challenge",
                points_delta=1,
                description="Correct answer in Math Challenge.",
                reference=f"math_challenge_{assignment.id}"
            )

            db.session.add(transaction)

            feedback_message = "Correct! You earned 1 point."
        else:
            feedback_message = (
                "Correct answer, but you have reached "
                "today's 97-point earning limit."
            )
    else:
        correct_answer = getattr(
            question,
            "option_" + question.correct_option.lower()
        )

        feedback_message = (
            "Incorrect answer. The correct answer is "
            f"{question.correct_option}: {correct_answer}"
        )

    attempt = MathAttempt(
        assignment_id=assignment.id,
        selected_option=selected_option,
        is_correct=is_correct,
        points_awarded=points_awarded
    )

    try:
        db.session.add(attempt)
        db.session.commit()

    except Exception:
        db.session.rollback()
        flash(
            "Your answer could not be saved. Please try again.",
            "danger"
        )
        return redirect(url_for("math_challenge"))

    return render_template(
        "math_challenge.html",
        answered=True,
        completed=False,
        assignment=assignment,
        question=question,
        selected_option=selected_option,
        is_correct=is_correct,
        points_awarded=points_awarded,
        feedback_message=feedback_message,
        next_url=url_for("math_challenge"),
        total_questions=5,
        question_number=assignment.position,
        daily_points=get_daily_earned_points(wallet),
        wallet=wallet
    )

def get_or_create_daily_general_knowledge_assignments(user_id):
    today = get_today_rwanda()

    assignments = (
        GeneralKnowledgeAssignment.query
        .filter_by(user_id=user_id, activity_date=today)
        .order_by(GeneralKnowledgeAssignment.position.asc())
        .all()
    )

    if len(assignments) >= 10:
        return assignments

    already_assigned = {item.question_id for item in assignments}

    recent_date = today - timedelta(days=7)

    recent_assignments = (
        GeneralKnowledgeAssignment.query
        .filter(
            GeneralKnowledgeAssignment.user_id == user_id,
            GeneralKnowledgeAssignment.activity_date >= recent_date
        )
        .all()
    )

    recently_used_ids = {
        item.question_id for item in recent_assignments
    }

    available_questions = QuizQuestion.query.filter_by(
        is_active=True,
        category="general_knowledge"
    ).all()

    preferred_questions = [
        question for question in available_questions
        if question.id not in recently_used_ids
        and question.id not in already_assigned
    ]

    fallback_questions = [
        question for question in available_questions
        if question.id not in already_assigned
    ]

    remaining = 10 - len(assignments)

    selected_questions = preferred_questions

    if len(selected_questions) < remaining:
        selected_questions = fallback_questions

    random.shuffle(selected_questions)
    selected_questions = selected_questions[:remaining]

    for question in selected_questions:
        assignment = GeneralKnowledgeAssignment(
            user_id=user_id,
            question_id=question.id,
            activity_date=today,
            position=len(assignments) + 1
        )

        db.session.add(assignment)
        assignments.append(assignment)

    db.session.commit()

    return assignments


@app.route("/general-knowledge")
@login_required
def general_knowledge():
    assignments = get_or_create_daily_general_knowledge_assignments(
        current_user.id
    )

    completed_attempts = GeneralKnowledgeAttempt.query.filter(
        GeneralKnowledgeAttempt.assignment_id.in_(
            [item.id for item in assignments]
        )
    ).all() if assignments else []

    answered_ids = {
        attempt.assignment_id for attempt in completed_attempts
    }

    next_assignment = next(
        (
            item for item in assignments
            if item.id not in answered_ids
        ),
        None
    )

    wallet = Wallet.query.filter_by(
        user_id=current_user.id
    ).first()

    if wallet is None:
        wallet = Wallet(user_id=current_user.id)
        db.session.add(wallet)
        db.session.commit()

    if next_assignment is None:
        return render_template(
            "general_knowledge.html",
            completed=True,
            assignments=assignments,
            total_questions=10,
            answered_count=len(answered_ids),
            daily_points=get_daily_earned_points(wallet),
            wallet=wallet
        )

    question = QuizQuestion.query.get_or_404(
        next_assignment.question_id
    )

    return render_template(
        "general_knowledge.html",
        completed=False,
        assignment=next_assignment,
        question=question,
        total_questions=10,
        question_number=next_assignment.position,
        answered_count=len(answered_ids),
        daily_points=get_daily_earned_points(wallet),
        wallet=wallet
    )


@app.route(
    "/general-knowledge/answer/<int:assignment_id>",
    methods=["POST"]
)
@login_required
def submit_general_knowledge_answer(assignment_id):
    assignment = GeneralKnowledgeAssignment.query.filter_by(
        id=assignment_id,
        user_id=current_user.id,
        activity_date=get_today_rwanda()
    ).first_or_404()

    existing_attempt = GeneralKnowledgeAttempt.query.filter_by(
        assignment_id=assignment.id
    ).first()

    if existing_attempt:
        flash("You have already answered this question.", "info")
        return redirect(url_for("general_knowledge"))

    selected_option = request.form.get(
        "selected_option", ""
    ).strip().upper()

    if selected_option not in ["A", "B", "C", "D"]:
        flash("Please select one answer.", "danger")
        return redirect(url_for("general_knowledge"))

    question = QuizQuestion.query.get_or_404(
        assignment.question_id
    )

    is_correct = selected_option == question.correct_option

    wallet = Wallet.query.filter_by(
        user_id=current_user.id
    ).first()

    if wallet is None:
        wallet = Wallet(user_id=current_user.id)
        db.session.add(wallet)
        db.session.flush()

    points_awarded = 0

    if is_correct:
        daily_points = get_daily_earned_points(wallet)

        if daily_points + 3 <= 97:
            points_awarded = 3
            wallet.points_balance += 3
            wallet.total_points_earned += 3

            transaction = WalletTransaction(
                wallet_id=wallet.id,
                transaction_type="general_knowledge",
                points_delta=3,
                description="Correct answer in General Knowledge.",
                reference=f"general_knowledge_{assignment.id}"
            )

            db.session.add(transaction)

            feedback_message = "Correct! You earned 3 points."

        else:
            feedback_message = (
                "Correct answer, but you have reached "
                "today's 97-point earning limit."
            )

    else:
        correct_answer = getattr(
            question,
            "option_" + question.correct_option.lower()
        )

        feedback_message = (
            "Incorrect answer. The correct answer is "
            f"{question.correct_option}: {correct_answer}"
        )

    attempt = GeneralKnowledgeAttempt(
        assignment_id=assignment.id,
        selected_option=selected_option,
        is_correct=is_correct,
        points_awarded=points_awarded
    )

    try:
        db.session.add(attempt)
        db.session.commit()

    except Exception:
        db.session.rollback()
        flash(
            "Your answer could not be saved. Please try again.",
            "danger"
        )
        return redirect(url_for("general_knowledge"))

    return render_template(
        "general_knowledge.html",
        answered=True,
        completed=False,
        assignment=assignment,
        question=question,
        selected_option=selected_option,
        is_correct=is_correct,
        points_awarded=points_awarded,
        feedback_message=feedback_message,
        next_url=url_for("general_knowledge"),
        total_questions=10,
        question_number=assignment.position,
        daily_points=get_daily_earned_points(wallet),
        wallet=wallet
    )

# =========================================
# NUVOPOINT WORD PUZZLE
# =========================================

def get_or_create_daily_word_puzzle_assignments(user_id):
    today = get_today_rwanda()

    assignments = (
        DailyWordPuzzleAssignment.query
        .filter_by(user_id=user_id, activity_date=today)
        .order_by(DailyWordPuzzleAssignment.position.asc())
        .all()
    )

    if len(assignments) >= 10:
        return assignments

    already_assigned = {item.question_id for item in assignments}

    recent_date = today - timedelta(days=7)

    recent_assignments = DailyWordPuzzleAssignment.query.filter(
        DailyWordPuzzleAssignment.user_id == user_id,
        DailyWordPuzzleAssignment.activity_date >= recent_date
    ).all()

    recently_used_ids = {
        item.question_id for item in recent_assignments
    }

    available_questions = WordPuzzleQuestion.query.filter_by(
        is_active=True
    ).all()

    preferred_questions = [
        q for q in available_questions
        if q.id not in recently_used_ids
        and q.id not in already_assigned
    ]

    fallback_questions = [
        q for q in available_questions
        if q.id not in already_assigned
    ]

    remaining = 10 - len(assignments)

    selected_questions = preferred_questions

    if len(selected_questions) < remaining:
        selected_questions = fallback_questions

    random.shuffle(selected_questions)
    selected_questions = selected_questions[:remaining]

    for question in selected_questions:
        assignment = DailyWordPuzzleAssignment(
            user_id=user_id,
            question_id=question.id,
            activity_date=today,
            position=len(assignments) + 1
        )

        db.session.add(assignment)
        assignments.append(assignment)

    db.session.commit()

    return assignments


@app.route("/word-puzzle")
@login_required
def word_puzzle():

    assignments = get_or_create_daily_word_puzzle_assignments(
        current_user.id
    )

    completed_attempts = WordPuzzleAttempt.query.filter(
        WordPuzzleAttempt.assignment_id.in_(
            [item.id for item in assignments]
        )
    ).all() if assignments else []

    answered_ids = {
        attempt.assignment_id for attempt in completed_attempts
    }

    next_assignment = next(
        (
            item for item in assignments
            if item.id not in answered_ids
        ),
        None
    )

    wallet = Wallet.query.filter_by(
        user_id=current_user.id
    ).first()

    if wallet is None:
        wallet = Wallet(user_id=current_user.id)
        db.session.add(wallet)
        db.session.commit()

    if next_assignment is None:
        return render_template(
            "word_puzzle.html",
            completed=True,
            total_questions=10,
            answered_count=len(answered_ids),
            daily_points=get_daily_earned_points(wallet),
            wallet=wallet
        )

    question = WordPuzzleQuestion.query.get_or_404(
        next_assignment.question_id
    )

    return render_template(
        "word_puzzle.html",
        completed=False,
        assignment=next_assignment,
        question=question,
        total_questions=10,
        question_number=next_assignment.position,
        answered_count=len(answered_ids),
        daily_points=get_daily_earned_points(wallet),
        wallet=wallet
    )


@app.route(
    "/word-puzzle/answer/<int:assignment_id>",
    methods=["POST"]
)
@login_required
def submit_word_puzzle_answer(assignment_id):

    assignment = DailyWordPuzzleAssignment.query.filter_by(
        id=assignment_id,
        user_id=current_user.id,
        activity_date=get_today_rwanda()
    ).first_or_404()

    existing_attempt = WordPuzzleAttempt.query.filter_by(
        assignment_id=assignment.id
    ).first()

    if existing_attempt:
        flash("You have already answered this question.", "info")
        return redirect(url_for("word_puzzle"))

    selected_option = request.form.get(
        "selected_option", ""
    ).strip().upper()

    if selected_option not in ["A", "B", "C", "D"]:
        flash("Please select one answer.", "danger")
        return redirect(url_for("word_puzzle"))

    question = WordPuzzleQuestion.query.get_or_404(
        assignment.question_id
    )

    is_correct = selected_option == question.correct_option

    wallet = Wallet.query.filter_by(
        user_id=current_user.id
    ).first()

    if wallet is None:
        wallet = Wallet(user_id=current_user.id)
        db.session.add(wallet)
        db.session.flush()

    points_awarded = 0
    bonus_awarded = 0

    daily_points = get_daily_earned_points(wallet)

    if is_correct:
        if daily_points + 2 <= 97:
            points_awarded = 2
            wallet.points_balance += 2
            wallet.total_points_earned += 2

            db.session.add(WalletTransaction(
                wallet_id=wallet.id,
                transaction_type="word_puzzle",
                points_delta=2,
                description="Correct Word Puzzle answer.",
                reference=f"word_puzzle_{assignment.id}"
            ))

            feedback_message = "Correct! You earned 2 points."
        else:
            feedback_message = (
                "Correct answer, but you have reached "
                "today's 97-point earning limit."
            )
    else:
        correct_answer = getattr(
            question,
            "option_" + question.correct_option.lower()
        )

        feedback_message = (
            "Incorrect. The correct answer is "
            f"{question.correct_option}: {correct_answer}"
        )

    attempt = WordPuzzleAttempt(
        assignment_id=assignment.id,
        selected_option=selected_option,
        is_correct=is_correct,
        points_awarded=points_awarded
    )

    db.session.add(attempt)
    db.session.flush()

    all_assignments = DailyWordPuzzleAssignment.query.filter_by(
        user_id=current_user.id,
        activity_date=get_today_rwanda()
    ).all()

    answered_count = WordPuzzleAttempt.query.filter(
        WordPuzzleAttempt.assignment_id.in_(
            [item.id for item in all_assignments]
        )
    ).count()

    bonus_reference = (
        f"word_puzzle_daily_bonus_{current_user.id}_"
        f"{get_today_rwanda()}"
    )

    bonus_exists = WalletTransaction.query.filter_by(
        reference=bonus_reference
    ).first()

    if (
        len(all_assignments) == 10
        and answered_count == 10
        and not bonus_exists
    ):
        current_daily_points = get_daily_earned_points(wallet)

        if current_daily_points + 2 <= 97:
            bonus_awarded = 2
            wallet.points_balance += 2
            wallet.total_points_earned += 2

            db.session.add(WalletTransaction(
                wallet_id=wallet.id,
                transaction_type="word_puzzle",
                points_delta=2,
                description="Completed all 10 daily Word Puzzle questions.",
                reference=bonus_reference
            ))

    try:
        db.session.commit()

    except Exception:
        db.session.rollback()
        flash("Your answer could not be saved. Please try again.", "danger")
        return redirect(url_for("word_puzzle"))

    if bonus_awarded:
        feedback_message += " You also earned a 2-point completion bonus!"

    return render_template(
        "word_puzzle.html",
        answered=True,
        completed=False,
        assignment=assignment,
        question=question,
        selected_option=selected_option,
        is_correct=is_correct,
        points_awarded=points_awarded,
        bonus_awarded=bonus_awarded,
        feedback_message=feedback_message,
        next_url=url_for("word_puzzle"),
        total_questions=10,
        question_number=assignment.position,
        daily_points=get_daily_earned_points(wallet),
        wallet=wallet
    )




@app.route("/wallet", methods=["GET", "POST"])
@login_required
def wallet():
    wallet = Wallet.query.filter_by(user_id=current_user.id).first()

    if wallet is None:
        wallet = Wallet(user_id=current_user.id)
        db.session.add(wallet)
        db.session.commit()

    form = WithdrawalForm()

    if form.validate_on_submit():
        points = form.points.data
        payment_method = form.payment_method.data
        payment_details = form.payment_details.data.strip()

        if points < 5000 or wallet.points_balance < 5000:
            flash(
                "Withdrawal denied. You must have at least 5,000 points.",
                "danger"
            )

        elif points > wallet.points_balance:
            flash(
                "You do not have enough available points.",
                "danger"
            )

        else:
            try:
                amount_usd_cents = points // 10

                withdrawal = WithdrawalRequest(
                    user_id=current_user.id,
                    wallet_id=wallet.id,
                    points_requested=points,
                    amount_usd_cents=amount_usd_cents,
                    payment_method=payment_method,
                    payment_details=payment_details,
                    status="pending"
                )

                wallet.points_balance -= points

                transaction = WalletTransaction(
                    wallet_id=wallet.id,
                    transaction_type="withdrawal_reserved",
                    points_delta=-points,
                    description="Points reserved for withdrawal request."
                )

                db.session.add(withdrawal)
                db.session.add(transaction)
                db.session.commit()

                flash(
                    "Your withdrawal request has been submitted for review.",
                    "success"
                )
                return redirect(url_for("wallet"))

            except Exception:
                db.session.rollback()
                flash(
                    "We could not process your request. Please try again.",
                    "danger"
                )

    withdrawals = (
        WithdrawalRequest.query
        .filter_by(user_id=current_user.id)
        .order_by(WithdrawalRequest.created_at.desc())
        .all()
    )

    pending_withdrawals = sum(
        1 for item in withdrawals if item.status == "pending"
    )

    return render_template(
        "wallet.html",
        wallet=wallet,
        form=form,
        withdrawals=withdrawals,
        pending_withdrawals=pending_withdrawals
    )
@app.route("/admin")
@admin_required
def admin_dashboard():
    users = User.query.order_by(User.created_at.desc()).all()

    withdrawals = (
        WithdrawalRequest.query
        .order_by(WithdrawalRequest.created_at.desc())
        .all()
    )

    pending_count = WithdrawalRequest.query.filter_by(
        status="pending"
    ).count()

    return render_template(
        "admin_dashboard.html",
        users=users,
        withdrawals=withdrawals,
        pending_count=pending_count
    )
@app.route(
    "/admin/withdrawal/<int:withdrawal_id>/<action>",
    methods=["POST"]
)
@admin_required
def admin_withdrawal_action(withdrawal_id, action):
    withdrawal = db.session.get(WithdrawalRequest, withdrawal_id)

    if withdrawal is None:
        flash("Withdrawal request not found.", "danger")
        return redirect(url_for("admin_dashboard"))

    if withdrawal.status != "pending":
        flash("This request has already been processed.", "warning")
        return redirect(url_for("admin_dashboard"))

    if action not in ("approve", "reject"):
        abort(404)

    try:
        if action == "approve":
            withdrawal.status = "approved"
            withdrawal.admin_note = "Approved by admin."

            flash(
                "Withdrawal request approved. Payment must be handled separately.",
                "success"
            )

        elif action == "reject":
            wallet = withdrawal.wallet

            wallet.points_balance += withdrawal.points_requested

            transaction = WalletTransaction(
                wallet_id=wallet.id,
                transaction_type="withdrawal_refund",
                points_delta=withdrawal.points_requested,
                description="Points refunded after withdrawal rejection.",
                reference=f"withdrawal_rejected_{withdrawal.id}"
            )

            withdrawal.status = "rejected"
            withdrawal.admin_note = "Rejected by admin."

            db.session.add(transaction)

            flash(
                "Withdrawal rejected. Points have been returned to the user's wallet.",
                "success"
            )

        db.session.commit()

    except Exception:
        db.session.rollback()
        flash("An error occurred. No changes were saved.", "danger")

    return redirect(url_for("admin_dashboard"))



@app.route("/profile")
@login_required
def profile():
    return render_template("profile.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contact")
def contact():
    return render_template("contact.html")


@app.route("/privacy-policy")
def privacy_policy():
    return render_template("privacy_policy.html")


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/rewards-policy")
def rewards_policy():
    return render_template("rewards_policy.html")


@app.route("/faq")
def faq():
    return render_template("faq.html")


@app.route("/robots.txt")
def robots_txt():
    content = (
        "User-agent: *\n"
        "Allow: /\n"
        "User-agent: OAI-SearchBot\n"
        "Allow: /\n"
        "Disallow: /dashboard\n"
        "Disallow: /compete\n"
        "Disallow: /wallet\n"
        "Disallow: /profile\n"
        "Disallow: /admin\n"
        "Sitemap: " + request.url_root.rstrip("/") + "/sitemap.xml\n"
    )
    return app.response_class(content, mimetype="text/plain")
@app.route("/service-worker.js")
def service_worker():
    response = app.send_static_file("service-worker.js")
    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache"
    return response

@app.route("/sitemap.xml")
def sitemap():
    pages = [
        "home",
        "about",
        "contact",
        "privacy_policy",
        "faq"
    ]

    urls = []
    for page in pages:
        urls.append(
            f"<url><loc>{url_for(page, _external=True)}</loc></url>"
        )

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(urls) +
        "</urlset>"
    )

    return app.response_class(xml, mimetype="application/xml")

@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    if request.endpoint in {
        "dashboard", "compete", "wallet", "profile", "login", "signup"
    }:
        response.headers["X-Robots-Tag"] = "noindex, nofollow"

    return response


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")
