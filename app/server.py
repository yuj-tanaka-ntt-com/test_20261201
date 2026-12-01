"""習熟環境向けの試験用チャットサーバ。"""

import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

STATIC_DIR = Path(__file__).resolve().parent / "static"
SYSTEM_NAME = "poirot"
DEFAULT_ENDPOINT = "https://ai-csuops3-shared.services.ai.azure.com/openai/v1"
DEFAULT_DEPLOYMENT = "gpt-6.2-astra"
TOKEN_SCOPE = "https://ai.azure.com/.default"
UNSET_DEPLOYMENTS = {"", "set-later"}
MAX_MESSAGES = 20
MAX_CONTENT_LENGTH = 4000
DEPLOYMENT_PATTERN = re.compile(r"[A-Za-z0-9._-]{1,64}")

# トークン更新は SDK が行う。初回の会話まで接続しない。
client: OpenAI | None = None


def environment_name() -> str:
    return os.environ.get("APP_ENV", "learn")


def developer_name() -> str:
    return os.environ.get("DEVELOPER_NAME", "yuj-tanaka")


def revision() -> str:
    return os.environ.get("GIT_SHA", "dev")


def deployment_name() -> str:
    value = os.environ.get("AZURE_OPENAI_DEPLOYMENT", "").strip()
    if value in UNSET_DEPLOYMENTS:
        return DEFAULT_DEPLOYMENT
    return value


def endpoint_url() -> str:
    return os.environ.get("AZURE_OPENAI_ENDPOINT", DEFAULT_ENDPOINT).strip() or DEFAULT_ENDPOINT


def get_client() -> OpenAI:
    global client
    if client is None:
        token_provider = get_bearer_token_provider(DefaultAzureCredential(), TOKEN_SCOPE)
        client = OpenAI(
            base_url=endpoint_url(),
            api_key=token_provider,
            timeout=60,
        )
    return client


def response_text(response) -> str:
    """Responses API の先頭出力から本文を取り出す。"""
    output = getattr(response, "output", None) or []
    if output:
        first = output[0]
        content = getattr(first, "content", None)
        if content is None and isinstance(first, dict):
            content = first.get("content")
        if isinstance(content, str) and content.strip():
            return content.strip()
        texts = []
        for block in content or []:
            text = getattr(block, "text", None)
            if text is None and isinstance(block, dict):
                text = block.get("text")
            if isinstance(text, str) and text.strip():
                texts.append(text.strip())
        if texts:
            return "\n".join(texts)
    output_text = getattr(response, "output_text", None)
    if isinstance(output_text, str) and output_text.strip():
        return output_text.strip()
    return "返答の本文を読み取れませんでした。"


def meta() -> dict:
    return {
        "system": SYSTEM_NAME,
        "environment": environment_name(),
        "developer": developer_name(),
        "revision": revision(),
    }


def assistant(content: str) -> dict:
    return {"role": "assistant", "content": content}


def normalize_messages(payload: dict) -> list[dict]:
    """クライアントが送った会話だけを残す。サーバには保存しない。"""
    raw_messages = payload.get("messages")
    if not isinstance(raw_messages, list) or not raw_messages:
        raise ValueError("メッセージがありません。")
    if len(raw_messages) > MAX_MESSAGES:
        raise ValueError(f"メッセージは{MAX_MESSAGES}件までです。")

    messages = []
    for item in raw_messages:
        if not isinstance(item, dict):
            raise ValueError("メッセージの形式が不正です。")
        role = item.get("role")
        content = item.get("content")
        if role not in {"user", "assistant"} or not isinstance(content, str):
            raise ValueError("メッセージの形式が不正です。")
        text = content.strip()
        if not text:
            continue
        if len(text) > MAX_CONTENT_LENGTH:
            raise ValueError(f"メッセージは{MAX_CONTENT_LENGTH}文字までです。")
        messages.append({"role": role, "content": text})

    if not messages or messages[-1]["role"] != "user":
        raise ValueError("最後のメッセージは利用者の発言にしてください。")
    return messages


def foundry_reply(messages: list[dict]) -> str:
    """Foundry の Responses API を、API キーではなく Entra ID トークンで呼ぶ。"""
    deployment = deployment_name()
    if not DEPLOYMENT_PATTERN.fullmatch(deployment):
        return "モデルデプロイ名の形式が不正なため、Foundry を呼び出していません。"
    try:
        response = get_client().responses.create(
            model=deployment,
            instructions="あなたは習熟環境の試験用アシスタントです。簡潔に日本語で答えてください。",
            input=messages,
        )
        return response_text(response)
    except Exception as error:
        status = getattr(error, "status_code", None)
        if status:
            return f"Foundry の呼び出しに失敗しました（HTTP {status}）。デプロイ名と権限を確認してください。"
        return "Foundry 用の認証トークンを取得できませんでした。Container Apps の Managed Identity、またはローカルの Azure CLI ログインを確認してください。"


class ChatHandler(BaseHTTPRequestHandler):
    server_version = "PoirotLearnChat/1.0"

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/health":
            self.send_json(200, {"status": "ok", **meta()})
            return
        if path == "/api/meta":
            self.send_json(200, meta())
            return
        if path == "/":
            path = "/index.html"
        self.serve_static(path)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path != "/api/chat":
            self.send_json(404, assistant("指定された API はありません。"))
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, assistant("リクエストの形式が不正です。"))
            return
        if length <= 0 or length > 100_000:
            self.send_json(400, assistant("送信内容の大きさが不正です。"))
            return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            messages = normalize_messages(payload)
        except (UnicodeError, json.JSONDecodeError, ValueError) as error:
            message = error.args[0] if isinstance(error, ValueError) and error.args else "リクエストの形式が不正です。"
            self.send_json(400, assistant(str(message)))
            return
        self.send_json(200, assistant(foundry_reply(messages)))

    def serve_static(self, path: str) -> None:
        relative = path.lstrip("/")
        file_path = (STATIC_DIR / relative).resolve()
        try:
            file_path.relative_to(STATIC_DIR.resolve())
        except ValueError:
            self.send_error(404, "Not found")
            return
        if not file_path.is_file():
            self.send_error(404, "Not found")
            return
        content_type = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
        }.get(file_path.suffix, "application/octet-stream")
        body = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), ChatHandler)
    print(f"チャットサーバを起動しました。ポート {port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
