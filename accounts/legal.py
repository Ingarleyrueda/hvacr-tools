"""Versioned commercial disclosures, kept in review until explicitly approved."""
import os

LEGAL_VERSION = "ignicion-2026-12-30-v1"
OPERATOR = "AR Engineering LLC"
SUPPORT_EMAIL = "a.r-ingenieria@outlook.com"


def approved():
    return os.getenv("IGNICION_LEGAL_APPROVED_VERSION") == LEGAL_VERSION


def context():
    return {"legal_version": LEGAL_VERSION, "operator": OPERATOR,
            "support_email": SUPPORT_EMAIL, "legal_approved": approved()}
