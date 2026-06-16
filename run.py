"""Run The Odd Foundation with: python3 run.py"""

import os
import socket

from dotenv import load_dotenv

load_dotenv()

from app import app
import database as db


def _local_ip():
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except OSError:
        return None


if __name__ == "__main__":
    db.init_db()

    port = int(os.environ.get("PORT", 5001))
    host = os.environ.get("HOST", "127.0.0.1")
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"

    print(f"Starting The Odd Foundation at http://127.0.0.1:{port}")
    if host == "0.0.0.0":
        local_ip = _local_ip()
        if local_ip:
            print(f"On your Wi-Fi network: http://{local_ip}:{port}")

    if os.environ.get("OPENAI_API_KEY", "").strip():
        print("Odd Bot: OpenAI enabled (gpt-4o-mini)")
    else:
        print("Odd Bot: built-in assistant (add OPENAI_API_KEY to .env for GPT)")

    app.run(debug=debug, host=host, port=port)
