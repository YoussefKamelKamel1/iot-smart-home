"""
Smart Home Command Center - Telegram Bot
------------------------------------------
Sends real-time alerts and responds to remote control commands
via Telegram. Runs as a background thread.

Setup:
  1. Create bot via @BotFather on Telegram → get token
  2. Paste token into config.py (TELEGRAM_TOKEN)
  3. Start the system — bot starts polling
  4. Send /start to your bot in Telegram
  5. Chat ID is auto-detected and stored in config memory
"""

import threading
import asyncio
import config


class TelegramBot(threading.Thread):
    def __init__(self, state_ref=None, serial_ref=None, mqtt_ref=None):
        super().__init__(daemon=True)
        self.running = False
        self.bot = None
        self.app = None
        self._loop = None
        self.chat_id = config.TELEGRAM_CHAT_ID if config.TELEGRAM_CHAT_ID != "YOUR_CHAT_ID_HERE" else ""

        self.state_ref = state_ref or {}
        self.serial_ref = serial_ref
        self.mqtt_ref = mqtt_ref

    def _setup_bot(self):
        if config.TELEGRAM_TOKEN == "YOUR_BOT_TOKEN_HERE":
            print("[TelegramBot] Token not configured; bot disabled")
            return

        try:
            from telegram.ext import (
                ApplicationBuilder,
                CommandHandler,
                MessageHandler,
                filters,
            )

            self.app = (
                ApplicationBuilder()
                .token(config.TELEGRAM_TOKEN)
                .concurrent_updates(True)
                .build()
            )

            self.app.add_handler(CommandHandler("start", self._cmd_start))
            self.app.add_handler(CommandHandler("status", self._cmd_status))
            self.app.add_handler(CommandHandler("lock", self._cmd_lock))
            self.app.add_handler(CommandHandler("unlock", self._cmd_unlock))
            self.app.add_handler(CommandHandler("snapshot", self._cmd_snapshot))
            self.app.add_handler(CommandHandler("lights", self._cmd_lights))

            self.bot = self.app.bot
            print("[TelegramBot] Initialized — send /start to your bot")
        except ImportError as e:
            print(f"[TelegramBot] python-telegram-bot not installed ({e})")
            self.bot = None

    # ---- Command Handlers ----

    async def _cmd_start(self, update, _context):
        self.chat_id = str(update.effective_chat.id)
        await update.message.reply_text(
            "Smart Home Command Center\n\n"
            "Commands:\n"
            "/status — Sensor readings\n"
            "/lock — Lock door\n"
            "/unlock — Unlock door\n"
            "/snapshot — Camera photo\n"
            "/lights on — Lights ON\n"
            "/lights off — Lights OFF\n\n"
            f"Chat ID: {self.chat_id}\n"
            "Paste this into config.py: TELEGRAM_CHAT_ID"
        )

    async def _cmd_status(self, update, _context):
        s = self.state_ref
        if not s:
            await update.message.reply_text("Sensor data unavailable.")
            return
        msg = (
            f"Door Distance: {s.get('door_dist', 'N/A')} cm\n"
            f"Room Distance: {s.get('room_dist', 'N/A')} cm\n"
            f"IR Motion: {'Yes' if s.get('ir_motion') else 'No'}\n"
            f"Door Locked: {'Yes' if s.get('door_locked') else 'No'}\n"
            f"Room Occupied: {'Yes' if s.get('room_occupied') else 'No'}"
        )
        await update.message.reply_text(msg)

    async def _cmd_lock(self, update, _context):
        if self.serial_ref:
            self.serial_ref.send_command("LOCK")
            await update.message.reply_text("Door locking...")
        else:
            await update.message.reply_text("Not connected to Arduino.")

    async def _cmd_unlock(self, update, _context):
        if self.serial_ref:
            self.serial_ref.send_command("UNLOCK")
            await update.message.reply_text("Door unlocking...")
        else:
            await update.message.reply_text("Not connected to Arduino.")

    async def _cmd_snapshot(self, update, _context):
        try:
            import requests
            from io import BytesIO

            resp = requests.get(config.ESP32_CAM_CAPTURE_URL, timeout=5)
            if resp.status_code == 200:
                await update.message.reply_photo(
                    photo=BytesIO(resp.content),
                    caption="Latest camera snapshot",
                )
            else:
                await update.message.reply_text("Failed to capture snapshot.")
        except Exception as e:
            await update.message.reply_text(f"Error: {e}")

    async def _cmd_lights(self, update, _context):
        args = update.message.text.strip().lower()
        if "on" in args:
            if self.serial_ref:
                self.serial_ref.send_command("LED_RED")
                self.serial_ref.send_command("LED_GREEN")
                await update.message.reply_text("Lights turned ON.")
            else:
                await update.message.reply_text("Not connected to Arduino.")
        elif "off" in args:
            if self.serial_ref:
                self.serial_ref.send_command("LED_OFF")
                await update.message.reply_text("Lights turned OFF.")
            else:
                await update.message.reply_text("Not connected to Arduino.")
        else:
            await update.message.reply_text("Usage: /lights on  or  /lights off")

    # ---- Alert Methods (called from app.py main thread) ----

    def send_alert(self, message):
        if not self.bot or not self.chat_id:
            print(f"[TelegramBot] ALERT (no bot): {message}")
            return

        try:
            asyncio.run_coroutine_threadsafe(
                self.bot.send_message(chat_id=self.chat_id, text=message),
                self._loop,
            )
        except Exception as e:
            print(f"[TelegramBot] Send error: {e}")

    def send_photo(self, photo_path, caption=""):
        if not self.bot or not self.chat_id:
            print(f"[TelegramBot] PHOTO (no bot): {photo_path} - {caption}")
            return

        try:
            with open(photo_path, "rb") as f:
                asyncio.run_coroutine_threadsafe(
                    self.bot.send_photo(chat_id=self.chat_id, photo=f, caption=caption),
                    self._loop,
                )
        except Exception as e:
            print(f"[TelegramBot] Photo send error: {e}")

    # ---- Thread Lifecycle ----

    def run(self):
        self._setup_bot()
        if self.bot is None:
            print("[TelegramBot] No bot available; alerts logged to console only")
            while True:
                import time
                time.sleep(60)
            return

        self.running = True
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        print("[TelegramBot] Polling started — send /start on Telegram")

        try:
            self.app.run_polling(stop_signals=None)
        except Exception as e:
            print(f"[TelegramBot] Polling error: {e}")

    def stop(self):
        self.running = False
        if self.app and self._loop:
            try:
                self._loop.call_soon_threadsafe(
                    self.app.stop
                )
            except Exception:
                pass
