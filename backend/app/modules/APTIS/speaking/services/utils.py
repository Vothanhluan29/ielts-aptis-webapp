from fastapi import UploadFile
from app.core.storage import upload_file


class AptisSpeakingUtils:
    @staticmethod
    async def save_audio_file(file: UploadFile) -> str:
        return await upload_file(file, folder_name="aptis_speaking_audio", min_size=1024)

    @staticmethod
    async def upload_image(file: UploadFile) -> str:
        return await upload_file(file, folder_name="aptis_speaking_images")
