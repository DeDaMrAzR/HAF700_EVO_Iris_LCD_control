# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Bounded, previewable housekeeping for workspace-local diagnostic logs."""

from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

MAX_LOG_AGE_SECONDS = 2 * 24 * 60 * 60
LOG_PATTERNS = (
    "session_*.jsonl",
    "lhm_frequency_stream_*.jsonl",
    "lhm_telemetry_stream_*.jsonl",
    "cpu_probe_*.jsonl",
    "windows_cpu_counters_*.json",
)


def expire_logs(log_dir: Path) -> float:
    """Remove expired log files and return seconds until the next check."""
    now = time.time()
    next_check = now + 3600  # Discover new files and allow for clock changes.
    for pattern in LOG_PATTERNS:
        for path in log_dir.glob(pattern):
            try:
                oldest = path.stat().st_mtime
                if path.suffix == ".jsonl":
                    # Rotation preserves records verbatim. The first record
                    # bounds their age even when the file was recently written.
                    with path.open(encoding="utf-8-sig") as stream:
                        try:
                            stamp = json.loads(stream.readline()).get("timestamp")
                            oldest = min(oldest, datetime.fromisoformat(stamp).timestamp())
                        except (AttributeError, ValueError, TypeError):
                            pass
                expires_at = oldest + MAX_LOG_AGE_SECONDS
                if expires_at <= now:
                    path.unlink()
                else:
                    next_check = min(next_check, expires_at)
            except FileNotFoundError:
                continue
    return next_check - now


def cleanup_candidates(
    log_dir: Path,
    *,
    keep_sessions: int = 10,
    keep_streams: int = 5,
    keep_probes: int = 5,
    protected: tuple[Path, ...] = (),
) -> list[Path]:
    """Return exact files eligible for removal; never delete from this function."""
    protected_resolved = {path.resolve() for path in protected}
    candidates: list[Path] = []
    for pattern, keep in zip(LOG_PATTERNS, (keep_sessions, keep_streams, keep_streams, keep_probes, keep_probes)):
        # Timestamped filenames are the deterministic tie-breaker when NTFS
        # gives several rapidly-created files the same modification timestamp.
        files = sorted(
            log_dir.glob(pattern),
            key=lambda path: (path.stat().st_mtime_ns, path.name),
            reverse=True,
        )
        candidates.extend(path for path in files[keep:] if path.resolve() not in protected_resolved)
    # A stop sentinel has no diagnostic content once its process is gone. Active
    # stream sentinels are protected by the caller.
    candidates.extend(
        path for path in log_dir.glob("*.stop") if path.resolve() not in protected_resolved
    )
    return sorted(set(candidates), key=lambda path: path.name)


def remove_candidates(paths: list[Path]) -> tuple[int, int]:
    """Remove only the already-previewed exact paths and return files/bytes."""
    removed = 0
    bytes_removed = 0
    for path in paths:
        try:
            size = path.stat().st_size
            path.unlink()
        except FileNotFoundError:
            continue
        removed += 1
        bytes_removed += size
    return removed, bytes_removed
