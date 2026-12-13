
from app import app
from models import db, QuizQuestion
from quiz_data import QUIZ_QUESTIONS


def seed_quiz_questions():
    added = 0
    skipped = 0

    with app.app_context():
        for item in QUIZ_QUESTIONS:
            question_text = item["question_text"].strip()

            existing = QuizQuestion.query.filter_by(
                question_text=question_text
            ).first()

            if existing:
                skipped += 1
                continue

            question = QuizQuestion(
                question_text=question_text,
                option_a=item["option_a"].strip(),
                option_b=item["option_b"].strip(),
                option_c=item["option_c"].strip(),
                option_d=item["option_d"].strip(),
                correct_option=item["correct_option"].strip().upper(),
                explanation=item.get("explanation", "").strip(),
                category=item.get("category", "General Knowledge"),
                difficulty=item.get("difficulty", "easy"),
                language=item.get("language", "en"),
                is_active=True
            )

            db.session.add(question)
            added += 1

        try:
            db.session.commit()

            print("Quiz questions imported successfully!")
            print(f"New questions added: {added}")
            print(f"Existing questions skipped: {skipped}")
            print(f"Total questions in database: {QuizQuestion.query.count()}")

        except Exception:
            db.session.rollback()
            raise


if __name__ == "__main__":
    seed_quiz_questions()
