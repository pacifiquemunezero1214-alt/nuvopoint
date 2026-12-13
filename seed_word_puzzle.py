
from app import app
from models import db, WordPuzzleQuestion
from word_puzzle_data import WORD_PUZZLE_QUESTIONS


def seed_word_puzzle():
    added = 0
    skipped = 0

    with app.app_context():
        for item in WORD_PUZZLE_QUESTIONS:
            scrambled_word = item["scrambled_word"].strip().upper()

            existing = WordPuzzleQuestion.query.filter_by(
                scrambled_word=scrambled_word
            ).first()

            if existing:
                skipped += 1
                continue

            question = WordPuzzleQuestion(
                scrambled_word=scrambled_word,
                option_a=item["option_a"].strip(),
                option_b=item["option_b"].strip(),
                option_c=item["option_c"].strip(),
                option_d=item["option_d"].strip(),
                correct_option=item["correct_option"].strip().upper(),
                explanation=item.get("explanation", "").strip(),
                is_active=True
            )

            db.session.add(question)
            added += 1

        try:
            db.session.commit()

            total = WordPuzzleQuestion.query.filter_by(
                is_active=True
            ).count()

            print("WORD PUZZLE SEEDING COMPLETED")
            print(f"New questions added: {added}")
            print(f"Existing questions skipped: {skipped}")
            print(f"Total active Word Puzzle questions: {total}")

        except Exception:
            db.session.rollback()
            raise


if __name__ == "__main__":
    seed_word_puzzle()
