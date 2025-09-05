# src/musr_case/logging_utils.py

from __future__ import annotations  # future-proof type hints
import logging                     # stdlib logging

def setup_logger(name: str = "musr") -> logging.Logger:
    """
    Create a colored console logger with a consistent formatter.
    """
    logger = logging.getLogger(name)             # get/create logger
    if logger.handlers:                          # avoid double handlers on re-import
        return logger
    logger.setLevel(logging.INFO)                # default level

    handler = logging.StreamHandler()            # console handler
    fmt = "[%(levelname)s] %(name)s: %(message)s"  # simple format
    handler.setFormatter(logging.Formatter(fmt))   # attach formatter
    logger.addHandler(handler)                   # attach handler
    return logger
