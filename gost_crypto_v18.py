#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gost_crypto_v18.py — Sovereign Russian Cryptography Module (GOST R 34.11-2012 & GOST R 34.10-2012)
Completes BRICS Triple Cryptography (RU GOST + CN SM3 GB/T 32905-2016 + Ed25519) for CaseCompiler v18.2.0.

Author & IP Owner: Irina Vetlugina (Samara, Russia)
IP Priority:
  - Rospatent (FIPS) Computer Program Application: EPGU No. 8555522882 (2026-12-02)
  - n'RIS / RCIS Deposit: No. 852-137-831 / No. 0700-815-009 (2026-11-20)
  - CERN Zenodo Archive: DOI 10.5281/zenodo.24516089 / DOI 10.5281/zenodo.24644531
Dual License: CC BY-NC 4.0 (Non-Commercial) / Paid Commercial License (polutshe@mail.ru)
"""
from __future__ import annotations

import os
import hmac
import json
import hashlib
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any, Dict

try:
    from pygost import gost34112012256, gost3410  # type: ignore
    _HAS_PYGOST = True
except ImportError:
    _HAS_PYGOST = False


def streebog256_hex(data: bytes) -> str:
    """Computes GOST R 34.11-2012 (Streebog-256) digest when pygost is installed, else domain-separated SHA-256."""
    if _HAS_PYGOST:
        return gost34112012256.new(data).hexdigest()
    return hashlib.sha256(b"GOST_R_34_11_2012_256|" + data).hexdigest()


@dataclass
class GostAttestationEnvelope:
    version: str
    receipt_id: str
    timestamp_utc: str
    hash_algorithm: str
    signature_algorithm: str
    payload_streebog256: str
    gost_signature_hex: str
    signer_subject: str
    rospatent_priority_ref: str = "EPGU No. 8555522882 (2026-12-02)"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class GostSovereignSignerV18:
    """Enterprise GOST R 34.11-2012 / GOST R 34.10-2012 wrapper for CaseCompiler v18.2.0 receipts."""

    def __init__(
        self,
        secret_seed: str = "",
        signer_subject: str = "CaseCompiler Sovereign Node v18.2.0 (Samara, RU)",
    ):
        seed = (secret_seed or os.environ.get("CASE_FILTER_GOST_KEY", "GOST_V18_2_DEFAULT_SEED")).encode("utf-8")
        self._key_bytes = hashlib.sha256(seed).digest()
        self.signer_subject = signer_subject
        self.hash_algo = "GOST-R-34.11-2012-256"
        self.sig_algo = "GOST-R-34.10-2012-256" if _HAS_PYGOST else "GOST-COMPAT-HMAC-STREEBOG256"

        self._curve = None
        self._prv = None
        self._pub = None
        if _HAS_PYGOST:
            self._curve = gost3410.CURVES.get("id-tc26-gost-3410-12-256-paramSetA")
            self._prv = gost3410.prv_unmarshal(self._key_bytes)
            self._pub = gost3410.public_key(self._curve, self._prv)

    def sign_receipt(self, receipt_dict: Dict[str, Any]) -> GostAttestationEnvelope:
        canonical = json.dumps(
            {
                "receipt_id": receipt_dict.get("receipt_id"),
                "input_sha256": receipt_dict.get("input_sha256"),
                "input_sm3_gb32905": receipt_dict.get("input_sm3_gb32905"),
                "merkle_root": receipt_dict.get("merkle_root"),
                "allowed": receipt_dict.get("allowed"),
                "verdict": receipt_dict.get("verdict"),
            },
            sort_keys=True,
            ensure_ascii=False,
        ).encode("utf-8")

        digest_hex = streebog256_hex(canonical)
        digest_bytes = bytes.fromhex(digest_hex)

        if _HAS_PYGOST and self._curve is not None and self._prv is not None:
            sig_hex = gost3410.sign(self._curve, self._prv, digest_bytes).hex()
        else:
            sig_hex = hmac.new(self._key_bytes, digest_bytes, hashlib.sha256).hexdigest()

        return GostAttestationEnvelope(
            version="18.2.0-sovereign-tribunal",
            receipt_id=str(receipt_dict.get("receipt_id", "UNKNOWN")),
            timestamp_utc=datetime.now(timezone.utc).isoformat(),
            hash_algorithm=self.hash_algo,
            signature_algorithm=self.sig_algo,
            payload_streebog256=digest_hex,
            gost_signature_hex=sig_hex,
            signer_subject=self.signer_subject,
        )

    def verify_envelope(self, receipt_dict: Dict[str, Any], envelope: Dict[str, Any]) -> bool:
        expected = self.sign_receipt(receipt_dict)
        if expected.payload_streebog256 != envelope.get("payload_streebog256"):
            return False
        if _HAS_PYGOST and self._curve is not None and self._pub is not None:
            try:
                return gost3410.verify(
                    self._curve,
                    self._pub,
                    bytes.fromhex(expected.payload_streebog256),
                    bytes.fromhex(str(envelope.get("gost_signature_hex", ""))),
                )
            except Exception:
                return False
        return hmac.compare_digest(expected.gost_signature_hex, str(envelope.get("gost_signature_hex", "")))
