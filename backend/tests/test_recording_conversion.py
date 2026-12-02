import asyncio
from io import BytesIO
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from starlette.datastructures import UploadFile

from backend.routes.recordings import convert_recording_to_mp3


class TestRecordingConversion(unittest.TestCase):
    def test_convert_returns_mp3_audio_response(self):
        uploaded_file = UploadFile(
            filename="recording.webm",
            file=BytesIO(b"browser recording")
        )
        with patch(
            "backend.routes.recordings.run_in_threadpool",
            new_callable=AsyncMock,
            return_value=b"converted mp3 bytes"
        ) as transcode:
            response = asyncio.run(convert_recording_to_mp3(uploaded_file))

        self.assertEqual(response.media_type, "audio/mpeg")
        self.assertEqual(response.body, b"converted mp3 bytes")
        transcode.assert_awaited_once()

    def test_rejects_unsupported_file_extension(self):
        uploaded_file = UploadFile(
            filename="recording.txt",
            file=BytesIO(b"not audio")
        )

        with self.assertRaises(HTTPException) as error:
            asyncio.run(convert_recording_to_mp3(uploaded_file))

        self.assertEqual(error.exception.status_code, 415)


if __name__ == "__main__":
    unittest.main()
