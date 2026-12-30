# KiteBot (c) 2026 KiteGaming_Dev. See LICENSE.
__version__ = "1.0"
"""Writes warnings and crashes to kitebot.log, even without a console."""
import logging, sys, threading
from logging.handlers import RotatingFileHandler
from pathlib import Path
from version import VERSION

handler = RotatingFileHandler(Path(__file__).parent / "kitebot.log", maxBytes=500_000,
                              backupCount=2, encoding="utf-8")
handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
logging.getLogger().addHandler(handler)
log = logging.getLogger("kitebot")
log.setLevel(logging.INFO)
log.info("KiteBot %s starting", VERSION)

sys.excepthook = lambda *exc: log.critical("Crash", exc_info=exc)
threading.excepthook = lambda a: log.critical("Thread crash", exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
