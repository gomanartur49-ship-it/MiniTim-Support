import asyncio
import html
import json
import logging
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone


def ensure_deps():
    try:
        from aiogram.client.default import DefaultBotProperties  # noqa: F401
        return
    except ImportError:
        pass
    print("📦 Устанавливаю aiogram, подожди минуту...")
    cmd = [sys.executable, "-m", "pip", "install", "-q", "-U", "aiogram>=3.13,<4"]
    try:
        subprocess.check_call(cmd)
    except subprocess.CalledProcessError:
        try:
            subprocess.check_call([sys.executable, "-m", "ensurepip", "--upgrade"])
        except Exception:
            pass
        try:
            subprocess.check_call(cmd)
        except subprocess.CalledProcessError:
            subprocess.check_call(cmd + ["--break-system-packages"])
    print("✅ Всё установлено.")


ensure_deps()

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
