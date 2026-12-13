
from app import app
from models import db, MathQuestion
from math_data import MATH_QUESTIONS


def seed_math_questions():
    added = 0
    skipped = 0

    with app.app_context():
        for item in MATH_QUESTIONS:
            existing = MathQuestion.query.filter_by(
                question_text=item["question_text"]
            ).first()

            if existing:
                skipped += 1
                continue

            question = MathQuestion(
                question_text=item["question_text"],
                option_a=item["option_a"],
                option_b=item["option_b"],
                option_c=item["option_c"],
                option_d=item["option_d"],
                correct_option=item["correct_option"],
                explanation=item["explanation"],
                operation=item["operation"],
                is_active=True
            )

            db.session.add(question)
            added += 1

        db.session.commit()

        total = MathQuestion.query.filter_by(is_active=True).count()

        print("MATH QUESTIONS SEEDING COMPLETED")
        print("New questions added:", added)
        print("Existing questions skipped:", skipped)
        print("Total active questions:", total)


if __name__ == "__main__":
    seed_math_questions()
