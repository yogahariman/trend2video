from pathlib import Path
from typing import Any
import time

import httpx


class TelegramBot:
    def __init__(self, token: str, chat_id: str, timeout: float = 60.0) -> None:
        if not token or not chat_id:
            raise ValueError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are required")
        self.base_url = f"https://api.telegram.org/bot{token}"
        self.chat_id = chat_id
        self.timeout = timeout

    def _post(self, method: str, data: dict[str, Any], files: dict | None = None) -> dict:
        response = httpx.post(
            f"{self.base_url}/{method}",
            data=data,
            files=files,
            timeout=self.timeout,
        )
        try:
            payload = response.json()
        except ValueError:
            payload = {"ok": False, "description": response.text[:500]}
        if response.is_error:
            raise RuntimeError(
                f"Telegram HTTP {response.status_code}: "
                f"{payload.get('description', response.text[:500])}"
            )
        if not payload.get("ok"):
            raise RuntimeError(payload.get("description", "Telegram API error"))
        return payload

    def send_approval(self, text: str, buttons: list[list[dict[str, str]]]) -> dict:
        # Telegram limits text messages to 4096 characters. Keep margin for
        # formatting changes and attach approval buttons only to the final part.
        chunks = [text[i : i + 3900] for i in range(0, len(text), 3900)] or [""]
        result: dict = {}
        for index, chunk in enumerate(chunks):
            data: dict[str, Any] = {"chat_id": self.chat_id, "text": chunk}
            if index == len(chunks) - 1 and buttons:
                data["reply_markup"] = __import__("json").dumps({"inline_keyboard": buttons})
            result = self._post("sendMessage", data)
        return result

    def send_video(self, path: str, caption: str) -> dict:
        video_path = Path(path)
        with video_path.open("rb") as video:
            return self._post(
                "sendVideo",
                {"chat_id": self.chat_id, "caption": caption},
                {"video": (video_path.name, video, "video/mp4")},
            )

    def get_updates(self, offset: int | None = None, timeout: int = 20) -> list[dict]:
        params: dict[str, Any] = {"timeout": timeout}
        if offset is not None:
            params["offset"] = offset
        response = httpx.get(f"{self.base_url}/getUpdates", params=params, timeout=timeout + 5)
        try:
            payload = response.json()
        except ValueError:
            payload = {"ok": False, "description": response.text[:500]}
        if response.is_error:
            raise RuntimeError(
                f"Telegram HTTP {response.status_code}: "
                f"{payload.get('description', response.text[:500])}"
            )
        if not payload.get("ok"):
            raise RuntimeError(payload.get("description", "Telegram API error"))
        return payload.get("result", [])

    def answer_callback(self, callback_id: str, text: str) -> dict:
        return self._post("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})

    def wait_for_approval(self, job_id: str, timeout_seconds: int = 300, kind: str = "script") -> str:
        deadline = time.time() + timeout_seconds
        offset: int | None = None
        while time.time() < deadline:
            for update in self.get_updates(offset=offset):
                offset = update["update_id"] + 1
                callback = update.get("callback_query", {})
                data = callback.get("data", "")
                parts = data.split(":")
                if len(parts) != 3 or parts[0] != kind or parts[1] != job_id:
                    continue
                action = parts[2]
                if action in {"approve", "reject", "regenerate"}:
                    # Callback IDs expire quickly. The update may still carry
                    # a usable action after its acknowledgement has expired.
                    try:
                        self.answer_callback(callback["id"], f"Script: {action}")
                    except RuntimeError as exc:
                        message = str(exc).lower()
                        if "query is too old" not in message and "query id is invalid" not in message:
                            raise
                    return action
        raise TimeoutError(f"No approval received for job {job_id}")
