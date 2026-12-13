
from datetime import datetime, timezone
import secrets

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import CheckConstraint
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


def utc_now():
    return datetime.now(timezone.utc)


def create_referral_code():
    return secrets.token_urlsafe(6).replace("-", "").replace("_", "")[:8].upper()


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)

    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(30), unique=True, nullable=False, index=True)
    country = db.Column(db.String(80), nullable=False)

    password_hash = db.Column(db.String(255), nullable=False)
    referral_code = db.Column(
        db.String(12), unique=True, nullable=False, default=create_referral_code
    )
    referred_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)

    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    is_active_account = db.Column(db.Boolean, default=True, nullable=False)
    email_verified = db.Column(db.Boolean, default=False, nullable=False)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_active(self):
        return self.is_active_account

    def __repr__(self):
        return f"<User {self.email}>"


class Wallet(db.Model):
    __tablename__ = "wallets"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        unique=True,
        nullable=False,
        index=True
    )

    points_balance = db.Column(db.Integer, default=0, nullable=False)
    total_points_earned = db.Column(db.Integer, default=0, nullable=False)

    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    user = db.relationship("User", backref=db.backref("wallet", uselist=False))

    __table_args__ = (
        CheckConstraint("points_balance >= 0", name="check_wallet_balance_nonnegative"),
        CheckConstraint("total_points_earned >= 0", name="check_wallet_earned_nonnegative"),
    )

    def __repr__(self):
        return f"<Wallet user_id={self.user_id} balance={self.points_balance}>"


class WalletTransaction(db.Model):
    __tablename__ = "wallet_transactions"

    id = db.Column(db.Integer, primary_key=True)

    wallet_id = db.Column(
        db.Integer,
        db.ForeignKey("wallets.id"),
        nullable=False,
        index=True
    )

    transaction_type = db.Column(db.String(30), nullable=False)
    points_delta = db.Column(db.Integer, nullable=False)
    description = db.Column(db.String(255), nullable=False)

    reference = db.Column(db.String(100), nullable=True, index=True)

    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)

    wallet = db.relationship(
        "Wallet",
        backref=db.backref("transactions", lazy=True, cascade="all, delete-orphan")
    )

    def __repr__(self):
        return f"<WalletTransaction {self.transaction_type} {self.points_delta}>"


class WithdrawalRequest(db.Model):
    __tablename__ = "withdrawal_requests"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    wallet_id = db.Column(
        db.Integer,
        db.ForeignKey("wallets.id"),
        nullable=False,
        index=True
    )

    points_requested = db.Column(db.Integer, nullable=False)
    amount_usd_cents = db.Column(db.Integer, nullable=False)

    payment_method = db.Column(db.String(30), nullable=False)
    payment_details = db.Column(db.Text, nullable=False)

    status = db.Column(
        db.String(20),
        default="pending",
        nullable=False,
        index=True
    )

    admin_note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    user = db.relationship("User", backref="withdrawal_requests")
    wallet = db.relationship("Wallet", backref="withdrawal_requests")

    __table_args__ = (
        CheckConstraint("points_requested >= 5000", name="check_withdrawal_minimum"),
        CheckConstraint("amount_usd_cents >= 500", name="check_withdrawal_amount"),
    )

    @property
    def amount_usd(self):
        return self.amount_usd_cents / 100

    def __repr__(self):
        return f"<WithdrawalRequest id={self.id} status={self.status}>"

class QuizQuestion(db.Model):
    __tablename__ = "quiz_questions"

    id = db.Column(db.Integer, primary_key=True)

    question_text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(500), nullable=False)
    option_b = db.Column(db.String(500), nullable=False)
    option_c = db.Column(db.String(500), nullable=False)
    option_d = db.Column(db.String(500), nullable=False)

    correct_option = db.Column(db.String(1), nullable=False)
    explanation = db.Column(db.Text, nullable=True)

    category = db.Column(db.String(80), nullable=False, index=True)
    difficulty = db.Column(db.String(20), default="medium", nullable=False)
    language = db.Column(db.String(10), default="en", nullable=False)

    is_active = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "correct_option IN ('A', 'B', 'C', 'D')",
            name="check_quiz_correct_option"
        ),
    )

    def __repr__(self):
        return f"<QuizQuestion {self.id} - {self.category}>"


class DailyQuizAssignment(db.Model):
    __tablename__ = "daily_quiz_assignments"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    question_id = db.Column(
        db.Integer,
        db.ForeignKey("quiz_questions.id"),
        nullable=False,
        index=True
    )

    quiz_date = db.Column(db.Date, nullable=False, index=True)
    position = db.Column(db.Integer, nullable=False)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    user = db.relationship("User")
    question = db.relationship("QuizQuestion")

    __table_args__ = (
        db.UniqueConstraint(
            "user_id", "quiz_date", "question_id",
            name="unique_user_daily_quiz_question"
        ),
        db.UniqueConstraint(
            "user_id", "quiz_date", "position",
            name="unique_user_daily_quiz_position"
        ),
    )


class QuizAttempt(db.Model):
    __tablename__ = "quiz_attempts"

    id = db.Column(db.Integer, primary_key=True)

    assignment_id = db.Column(
        db.Integer,
        db.ForeignKey("daily_quiz_assignments.id"),
        nullable=False,
        unique=True,
        index=True
    )

    selected_option = db.Column(db.String(1), nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False)
    points_awarded = db.Column(db.Integer, default=0, nullable=False)

    answered_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    assignment = db.relationship(
        "DailyQuizAssignment",
        backref=db.backref("attempt", uselist=False)
    )

    __table_args__ = (
        CheckConstraint(
            "selected_option IN ('A', 'B', 'C', 'D')",
            name="check_quiz_selected_option"
        ),
        CheckConstraint(
            "points_awarded >= 0",
            name="check_quiz_points_nonnegative"
        ),
    )

# =========================================
# NUVOPOINT MATH CHALLENGE
# =========================================

class MathQuestion(db.Model):
    __tablename__ = "math_questions"

    id = db.Column(db.Integer, primary_key=True)

    question_text = db.Column(db.String(255), nullable=False)

    option_a = db.Column(db.String(100), nullable=False)
    option_b = db.Column(db.String(100), nullable=False)
    option_c = db.Column(db.String(100), nullable=False)
    option_d = db.Column(db.String(100), nullable=False)

    correct_option = db.Column(db.String(1), nullable=False)
    explanation = db.Column(db.String(255), nullable=True)

    operation = db.Column(db.String(20), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "correct_option IN ('A', 'B', 'C', 'D')",
            name="check_math_correct_option"
        ),
        CheckConstraint(
            "operation IN ('addition', 'subtraction')",
            name="check_math_operation"
        ),
    )

    def __repr__(self):
        return f"<MathQuestion {self.id} - {self.operation}>"


class DailyMathAssignment(db.Model):
    __tablename__ = "daily_math_assignments"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    question_id = db.Column(
        db.Integer,
        db.ForeignKey("math_questions.id"),
        nullable=False,
        index=True
    )

    math_date = db.Column(db.Date, nullable=False, index=True)
    position = db.Column(db.Integer, nullable=False)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    user = db.relationship("User")
    question = db.relationship("MathQuestion")

    __table_args__ = (
        db.UniqueConstraint(
            "user_id", "math_date", "question_id",
            name="unique_user_daily_math_question"
        ),
        db.UniqueConstraint(
            "user_id", "math_date", "position",
            name="unique_user_daily_math_position"
        ),
    )


class MathAttempt(db.Model):
    __tablename__ = "math_attempts"

    id = db.Column(db.Integer, primary_key=True)

    assignment_id = db.Column(
        db.Integer,
        db.ForeignKey("daily_math_assignments.id"),
        nullable=False,
        unique=True,
        index=True
    )

    selected_option = db.Column(db.String(1), nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False)
    points_awarded = db.Column(db.Integer, default=0, nullable=False)

    answered_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    assignment = db.relationship(
        "DailyMathAssignment",
        backref=db.backref("attempt", uselist=False)
    )

    __table_args__ = (
        CheckConstraint(
            "selected_option IN ('A', 'B', 'C', 'D')",
            name="check_math_selected_option"
        ),
        CheckConstraint(
            "points_awarded IN (0, 1)",
            name="check_math_points_limit"
        ),
    )

class GeneralKnowledgeAssignment(db.Model):
    __tablename__ = "general_knowledge_assignments"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=False
    )
    question_id = db.Column(
        db.Integer, db.ForeignKey("quiz_questions.id"), nullable=False
    )
    activity_date = db.Column(db.Date, nullable=False)
    position = db.Column(db.Integer, nullable=False)

    __table_args__ = (
        db.UniqueConstraint(
            "user_id", "activity_date", "question_id",
            name="uq_gk_user_date_question"
        ),
        db.UniqueConstraint(
            "user_id", "activity_date", "position",
            name="uq_gk_user_date_position"
        ),
    )


class GeneralKnowledgeAttempt(db.Model):
    __tablename__ = "general_knowledge_attempts"

    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(
        db.Integer,
        db.ForeignKey("general_knowledge_assignments.id"),
        nullable=False,
        unique=True
    )
    selected_option = db.Column(db.String(1), nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)
    points_awarded = db.Column(db.Integer, nullable=False, default=0)
    answered_at = db.Column(db.DateTime, default=utc_now, nullable=False)

# =========================================
# NUVOPOINT WORD PUZZLE
# =========================================

class WordPuzzleQuestion(db.Model):
    __tablename__ = "word_puzzle_questions"

    id = db.Column(db.Integer, primary_key=True)

    scrambled_word = db.Column(db.String(100), nullable=False)
    option_a = db.Column(db.String(100), nullable=False)
    option_b = db.Column(db.String(100), nullable=False)
    option_c = db.Column(db.String(100), nullable=False)
    option_d = db.Column(db.String(100), nullable=False)

    correct_option = db.Column(db.String(1), nullable=False)
    explanation = db.Column(db.String(255), nullable=True)

    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "correct_option IN ('A', 'B', 'C', 'D')",
            name="check_word_puzzle_correct_option"
        ),
    )


class DailyWordPuzzleAssignment(db.Model):
    __tablename__ = "daily_word_puzzle_assignments"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    question_id = db.Column(
        db.Integer,
        db.ForeignKey("word_puzzle_questions.id"),
        nullable=False,
        index=True
    )

    activity_date = db.Column(db.Date, nullable=False, index=True)
    position = db.Column(db.Integer, nullable=False)

    __table_args__ = (
        db.UniqueConstraint(
            "user_id", "activity_date", "question_id",
            name="uq_word_puzzle_user_date_question"
        ),
        db.UniqueConstraint(
            "user_id", "activity_date", "position",
            name="uq_word_puzzle_user_date_position"
        ),
    )


class WordPuzzleAttempt(db.Model):
    __tablename__ = "word_puzzle_attempts"

    id = db.Column(db.Integer, primary_key=True)

    assignment_id = db.Column(
        db.Integer,
        db.ForeignKey("daily_word_puzzle_assignments.id"),
        nullable=False,
        unique=True,
        index=True
    )

    selected_option = db.Column(db.String(1), nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)
    points_awarded = db.Column(db.Integer, nullable=False, default=0)

    answered_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "selected_option IN ('A', 'B', 'C', 'D')",
            name="check_word_puzzle_selected_option"
        ),
        CheckConstraint(
            "points_awarded IN (0, 2)",
            name="check_word_puzzle_points"
        ),
    )

