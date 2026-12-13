from app import app
from models import db, QuizQuestion
from general_knowledge_data import GENERAL_KNOWLEDGE_QUESTIONS


def seed_general_knowledge():
    added = 0
    skipped = 0

    with app.app_context():
        for item in GENERAL_KNOWLEDGE_QUESTIONS:
            question_text = item["question_text"].strip()

            existing = QuizQuestion.query.filter_by(
                question_text=question_text,
                category="general_knowledge"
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
                category="general_knowledge",
                difficulty="easy",
                language="en",
                is_active=True
            )

            db.session.add(question)
            added += 1

        try:
            db.session.commit()

            print("GENERAL KNOWLEDGE SEEDING COMPLETED")
            print(f"New questions added: {added}")
            print(f"Existing questions skipped: {skipped}")

            total = QuizQuestion.query.filter_by(
                category="general_knowledge",
                is_active=True
            ).count()

            print(f"Total active General Knowledge questions: {total}")

        except Exception:
            db.session.rollback()
            raise


if __name__ == "__main__":
    seed_general_knowledge()