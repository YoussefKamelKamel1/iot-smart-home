"""
Smart Home Standalone - Telegram Bot
--------------------------------------
Sends real-time alerts and responds to remote control commands
via Telegram. Controls actuators directly via GPIO (no Arduino serial).

Setup:
  1. Create bot via @BotFather on Telegram → get token
  2. Paste token into config.py (TELEGRAM_TOKEN)
  3. Start the system — bot starts polling
  4. Send /start to your bot in Telegram
  5. Chat ID is auto-detected
"""

import threading
import asyncio
import logging
import config

# Suppress verbose PTB network tracebacks — we handle the error ourselves
logging.getLogger("telegram").setLevel(logging.CRITICAL)
logging.getLogger("httpx").setLevel(logging.CRITICAL)
logging.getLogger("httpcore").setLevel(logging.CRITICAL)


class TelegramBot(threading.Thread):
    def __init__(self, state_ref=None, actuator_ref=None, mqtt_ref=None):
        super().__init__(daemon=True)
        self.running = False
        self.bot = None
        self.app = None
        self._loop = None
        self.chat_id = (
            config.TELEGRAM_CHAT_ID
            if config.TELEGRAM_CHAT_ID != "YOUR_CHAT_ID_HERE"
            else ""
        )

        self.state_ref = state_ref or {}
        self.actuator_ref = actuator_ref
        self.mqtt_ref = mqtt_ref

    def _setup_bot(self):
        if config.TELEGRAM_TOKEN == "YOUR_BOT_TOKEN_HERE":
            print("[TelegramBot] Token not configured; bot disabled")
            return

        try:
            from telegram.ext import (
                ApplicationBuilder,
                CommandHandler,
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
            self.app.add_handler(CommandHandler("lights", self._cmd_lights))

            self.bot = self.app.bot
            print("[TelegramBot] Initialized — send /start to your bot")
        except ImportError as e:
            print(f"[TelegramBot] python-telegram-bot not installed ({e})")
            self.bot = None

    async def _cmd_start(self, update, _context):
        self.chat_id = str(update.effective_chat.id)
        await update.message.reply_text(
            "Smart Home Standalone\n\n"
            "Commands:\n"
            "/status — Sensor readings\n"
            "/lock — Lock door\n"
            "/unlock — Unlock door\n"
            "/lights on — Lights ON\n"
            "/lights off — Lights OFF\n\n"
            f"Chat ID: {self.chat_id}"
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
        if self.actuator_ref:
            self.actuator_ref.lock_door()
            await update.message.reply_text("Door locked.")
        else:
            await update.message.reply_text("Actuator not connected.")

    async def _cmd_unlock(self, update, _context):
        if self.actuator_ref:
            self.actuator_ref.unlock_door()
            await update.message.reply_text("Door unlocked.")
        else:
            await update.message.reply_text("Actuator not connected.")

    async def _cmd_lights(self, update, _context):
        args = update.message.text.strip().lower()
        if not self.actuator_ref:
            await update.message.reply_text("Actuator not connected.")
            return
        if "on" in args:
            self.actuator_ref.led_on("red")
            self.actuator_ref.led_on("green")
            await update.message.reply_text("Lights turned ON.")
        elif "off" in args:
            self.actuator_ref.leds_off()
            await update.message.reply_text("Lights turned OFF.")
        else:
            await update.message.reply_text("Usage: /lights on  or  /lights off")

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
            self.bot = None  # disable send_alert so dead loop isn't used
            self.running = False

    def stop(self):
        self.running = False
        if self.app and self._loop:
            try:
                self._loop.call_soon_threadsafe(self.app.stop)
            except Exception:
                pass
