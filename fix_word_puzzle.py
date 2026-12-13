
from app import app
from models import db, WordPuzzleQuestion

FIXES = {
    "NIAHR": "NIRAB",
    "NIDRA": "RINAB",
    "LIFEMA": "YFAMIL",
    "RTEACH": "HCAET",
    "NIMAG": "OGNAM",
    "CLOD": "DULOC",
    "NREUGO": "DROGNU",
    "NUPETR": "TANREP",
    "CILPEAN": "CILPEN",
    "NURSE": "SENUR",
}

with app.app_context():
    updated = 0

    for old, new in FIXES.items():
        question = WordPuzzleQuestion.query.filter_by(
            scrambled_word=old
        ).first()

        if question:
            question.scrambled_word = new
            updated += 1

    db.session.commit()

    print("WORD PUZZLE DATABASE FIXED")
    print(f"Questions updated: {updated}")
