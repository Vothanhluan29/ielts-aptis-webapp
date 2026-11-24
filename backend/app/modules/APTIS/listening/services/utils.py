from fastapi import UploadFile

from app.core.storage import upload_file 

class AptisListeningUtils:
    @staticmethod
    async def save_audio_file(file: UploadFile) -> str:
        return await upload_file(file, folder_name="aptis_listening")

    @staticmethod
    def normalize_answer(text: str) -> str:
        if not text: return ""
        cleaned = str(text).strip().lower()
        if cleaned.endswith('.'): cleaned = cleaned[:-1]
        return " ".join(cleaned.split())

    @staticmethod
    def calculate_aptis_score_and_cefr(correct_count: int, total_questions: int = 25) -> dict:
        if total_questions > 0:
            scale_score = round((correct_count / total_questions) * 50)
        else:
            scale_score = 0

        cefr = "A0"
        if scale_score >= 42:      cefr = "C"
        elif scale_score >= 34:    cefr = "B2"
        elif scale_score >= 24:    cefr = "B1"
        elif scale_score >= 12:    cefr = "A2"
        elif scale_score >= 2:     cefr = "A1"
            
        return {
            "score": scale_score,
            "cefr_level": cefr
        }