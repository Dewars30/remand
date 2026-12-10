"""Locked configuration constants and SubQ API specifications for Remand."""

from __future__ import annotations

from pathlib import Path

# Repository paths
REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PRIVATE_DATA_DIR = DATA_DIR / "private"
PUBLIC_DATA_DIR = DATA_DIR / "public"
PUBLIC_MISSIONS_DIR = PUBLIC_DATA_DIR / "missions"

# SubQ API endpoints & mandatory versioned model IDs (separate rate pools)
SUBQ_BASE_URL = "https://api.subq.ai/v1"
SUBQ_DECISIONS_URL = f"{SUBQ_BASE_URL}/systemone"
SUBQ_CHAT_URL = f"{SUBQ_BASE_URL}/chat/completions"
SUBQ_FILES_URL = f"{SUBQ_BASE_URL}/files"
SUBQ_MODELS_URL = f"{SUBQ_BASE_URL}/models"

SAVANT_MODEL_ID = "subq-savant-1.4"
SNAP_MODEL_ID = "subq-snap-1.3"

# Verified context & request limits (docs.subq.ai, Dec 2026)
SAVANT_MAX_CONTEXT_TOKENS = 4_000_000
SAVANT_MIN_AUDIT_MAX_TOKENS = 24_000
SAVANT_DEFAULT_AUDIT_MAX_TOKENS = 32_768
SAVANT_VALID_REASONING_EFFORTS = frozenset({"low", "high", "max"})

SNAP_MAX_CONTEXT_TOKENS = 384_000
SNAP_HARD_TOKEN_LIMIT = 393_216
SNAP_MAX_QUESTIONS = 256
SNAP_MAX_CHOICE_OPTIONS = 2_500
SNAP_MAX_IMAGES = 16

# Post-free-window pricing (USD per 1M tokens, used for transparent cost reporting)
SAVANT_PRICE_INPUT_PER_M = 0.10
SAVANT_PRICE_CACHED_INPUT_PER_M = 0.01
SAVANT_PRICE_OUTPUT_PER_M = 0.50
SNAP_PRICE_TEXT_INPUT_PER_M = 0.04
SNAP_PRICE_IMAGE_INPUT_PER_M = 0.08

# Token accounting
TOKENIZER_ENCODING = "o200k_base"
DEDUP_MIN_BYTES = 1024

# Provenance matrix geometry (locked in docs/DESIGN_SPEC.md)
MATRIX_COLS = 80
MATRIX_ROWS = 20
MATRIX_CELLS = MATRIX_COLS * MATRIX_ROWS
