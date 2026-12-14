import os
import urllib.request 
import tempfile    
from sqlalchemy.orm import joinedload
from datetime import datetime, timedelta, timezone

from app.core.database import SessionLocal
from app.core.AI.speaking_grading import IELTS_Speaking_Grader
from app.modules.IELTS.speaking.models import SpeakingSubmission, SpeakingQuestionAnswer, SpeakingQuestion, SpeakingStatus
from .utils import SpeakingUtils 

class SpeakingGradingService:
    @staticmethod
    def recover_expired_jobs():
        """Resume submitted jobs whose request background task was interrupted."""
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=5)
        db = SessionLocal()
        try:
            submission_ids = [row[0] for row in db.query(SpeakingSubmission.id).filter(
                SpeakingSubmission.status == SpeakingStatus.SUBMITTED.value,
                SpeakingSubmission.submitted_at <= cutoff,
            ).order_by(SpeakingSubmission.submitted_at.asc()).limit(100).all()]
        except Exception as e:
            print(f"[AI RECOVERY ERROR] Could not find pending Speaking submissions: {e}")
            return
        finally:
            db.close()

        if submission_ids:
            print(f"[AI RECOVERY] Resuming {len(submission_ids)} pending Speaking submission(s)...")

        for submission_id in submission_ids:
            SpeakingGradingService.process_ai_grading(submission_id)

    @staticmethod
    def process_ai_grading(submission_id: int):
        print(f"[AI START] Grading Speaking Submission #{submission_id}...")
        db = SessionLocal()
        sub = None
        try:
            # Claim the submission atomically so the request task and recovery
            # scheduler cannot grade the same submission at the same time.
            claimed = db.query(SpeakingSubmission).filter(
                SpeakingSubmission.id == submission_id,
                SpeakingSubmission.status == SpeakingStatus.SUBMITTED.value,
            ).update(
                {SpeakingSubmission.status: SpeakingStatus.GRADING.value},
                synchronize_session=False,
            )
            db.commit()
            if not claimed:
                print(f"[AI SKIP] Speaking Submission #{submission_id} is no longer pending.")
                return

            sub = db.query(SpeakingSubmission).options(
                joinedload(SpeakingSubmission.answers)
                .joinedload(SpeakingQuestionAnswer.question)
                .joinedload(SpeakingQuestion.part)
            ).filter(SpeakingSubmission.id == submission_id).first()

            if not sub:
                return

            grader = IELTS_Speaking_Grader()

            total_fluency, total_lexical, total_grammar, total_pron = 0.0, 0.0, 0.0, 0.0
            question_count = 0
            combined_feedback = ""

            for answer in sub.answers:
                question_text = answer.question.question_text
                part_number = answer.question.part.part_number

                if not answer.audio_url:
                    print(f"[ERROR] Audio URL empty for Question {answer.question_id}")
                    continue

                temp_path = ""
                try:

                    fd, temp_path = tempfile.mkstemp(suffix=".webm")
                    os.close(fd)
                    urllib.request.urlretrieve(answer.audio_url, temp_path)

                    ai_result = grader.grade_single_part(
                        audio_path=temp_path,
                        question_text=question_text,
                        part_number=part_number
                    )

                    os.remove(temp_path)

                except Exception as e:
                    print(f"[ERROR] Could not download/grade audio: {e}")
                    answer.transcript = "(System Error: Could not process audio)"
                    answer.feedback = "We couldn't process your audio file. Please try recording again."
                    if temp_path and os.path.exists(temp_path):
                        os.remove(temp_path)
                    continue
                # ==========================================

                answer.transcript = ai_result.get("transcript", "")
                ans_feedback = ai_result.get("feedback", "")
                answer.feedback = ans_feedback
                combined_feedback += f"**Part {part_number} - Q:** {question_text}\n{ans_feedback}\n\n"

                scores = ai_result.get("scores", {})
                answer.score_fluency = scores.get("fluency", 0.0)
                answer.score_lexical = scores.get("lexical", 0.0)
                answer.score_grammar = scores.get("grammar", 0.0)
                answer.score_pronunciation = scores.get("pronunciation", 0.0)

                answer.correction = ai_result.get("correction", [])

                total_fluency += answer.score_fluency
                total_lexical += answer.score_lexical
                total_grammar += answer.score_grammar
                total_pron += answer.score_pronunciation
                question_count += 1

            if question_count > 0:
                sub.score_fluency = SpeakingUtils.round_ielts_score(total_fluency / question_count)
                sub.score_lexical = SpeakingUtils.round_ielts_score(total_lexical / question_count)
                sub.score_grammar = SpeakingUtils.round_ielts_score(total_grammar / question_count)
                sub.score_pronunciation = SpeakingUtils.round_ielts_score(total_pron / question_count)

                raw_band = (sub.score_fluency + sub.score_lexical + sub.score_grammar + sub.score_pronunciation) / 4
                sub.band_score = SpeakingUtils.round_ielts_score(raw_band)

                sub.overall_feedback = combined_feedback.strip()
                sub.status = SpeakingStatus.GRADED.value
                sub.graded_at = datetime.now()
            else:
                sub.status = SpeakingStatus.ERROR.value
                sub.overall_feedback = "All questions failed to process. Audio files might be missing or empty."

            db.commit()
            print(f"[AI DONE] Speaking Graded. Band: {sub.band_score}")

        except Exception as e:
            print(f"[AI ERROR] Speaking Grading: {e}")
            try:
                if sub:
                    sub.status = SpeakingStatus.ERROR.value
                    sub.overall_feedback = f"System Error during grading: {str(e)}"
                else:
                    db.query(SpeakingSubmission).filter(
                        SpeakingSubmission.id == submission_id,
                        SpeakingSubmission.status == SpeakingStatus.GRADING.value,
                    ).update({
                        SpeakingSubmission.status: SpeakingStatus.ERROR.value,
                        SpeakingSubmission.overall_feedback: f"System Error during grading: {str(e)}",
                    }, synchronize_session=False)
                db.commit()
            except:
                db.rollback()
        finally:
            db.close()
