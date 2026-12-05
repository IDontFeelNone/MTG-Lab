"""Fixed two-hour budget for native isolated publication regression only.

The historical publisher and its one-hour production budget are unchanged.
This successor inherits every publication/authority/readback check. Only the
required-discovery helper is repeated to preserve the predecessor source bytes;
its syntax is independently compared with that helper in tests.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from .automatic_updates import (
    AdmissionDecision, GitHubPersistence, IsolatedAdmissionTestBoundary,
    _check_public_bytes, digest,
)
from .repository import EvidenceError

POLICY_VERSION = "isolated-admission-validation-budget-v2"
ADMISSION_VALIDATION_TIMEOUT_SECONDS = 2 * 60 * 60


def implementation_identity():
    root = Path(__file__).resolve().parent
    files = {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
             for name in ("automatic_updates.py", "admission_validation_v2.py")}
    raw = json.dumps({"policy": POLICY_VERSION, "files": files}, sort_keys=True,
                     separators=(",", ":")).encode()
    return "sha256:" + hashlib.sha256(raw).hexdigest()


class IsolatedRegressionPersistenceV2(GitHubPersistence):
    """Native disposable publication; cannot extend production admission time."""

    def publish_admission(self, engine, plan, base_revision, decision, *, repository):
        if (type(engine.review_boundary) is not IsolatedAdmissionTestBoundary
                or not isinstance(decision, AdmissionDecision)
                or decision.scope != "isolated-test"):
            return {"status": "blocked", "publication_phase": "preflight",
                    "error": "two-hour regression budget requires native isolated-test authority",
                    "automatic_merge": False}
        return super().publish_admission(engine, plan, base_revision, decision,
                                         repository=repository)

    @staticmethod
    def _required_admission_validation(root):
        """No saved/JSON success claim substitutes for this actual required suite."""
        command = ["python", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"]
        env = {k: v for k, v in os.environ.items() if k not in {
            "MTG_LAB_ADMISSION_OIDC", "GH_TOKEN", "GITHUB_TOKEN", "INPUT_GITHUB_TOKEN", "ACTIONS_ID_TOKEN_REQUEST_TOKEN"}}
        # Keep any explicit compilation or child interpreter cache out of the
        # proposed Git tree. Each validation owns a private cache in Git's
        # non-publishable metadata; never trust an inherited cache destination.
        cache = tempfile.mkdtemp(prefix="catalog-admission-pycache-", dir=root / ".git")
        env.update(PYTHONPATH=str(Path(__file__).resolve().parents[1]), PYTHONDONTWRITEBYTECODE="1",
                   PYTHONPYCACHEPREFIX=cache)
        result = subprocess.run(command, cwd=root, env=env, text=True, capture_output=True,
                                timeout=ADMISSION_VALIDATION_TIMEOUT_SECONDS)
        output = result.stdout + result.stderr
        _check_public_bytes(output.encode())
        match = re.search(r"Ran (\d+) tests? in", output)
        log = root / ".git" / "catalog-admission-validation.log"
        log.write_text(output)
        if result.returncode or not match or int(match[1]) == 0 or not re.search(r"\nOK(?: \([^\n]*\))?\s*$", output):
            raise EvidenceError(f"required local suite failed or incomplete (exit {result.returncode})")
        return {"exit_status": result.returncode, "tests": int(match[1]), "log_sha256": digest(output.encode())}
