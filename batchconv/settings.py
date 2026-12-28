from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    """Runtime paths and resource limits. All mutable data stays app-private."""

    data_dir: Path
    max_file_bytes: int = 500 * 1024 * 1024
    max_batch_files: int = 20
    max_queue_size: int = 20
    max_active_jobs: int = 50
    max_pending_bytes: int = 1024 * 1024 * 1024
    max_archive_bytes: int = 1024 * 1024 * 1024
    max_output_bytes: int = 1024 * 1024 * 1024
    min_free_bytes: int = 100 * 1024 * 1024
    process_timeout_seconds: int = 60 * 60
    max_image_pixels: int = 40_000_000
    allow_dev_token_endpoint: bool = False

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def work_dir(self) -> Path:
        return self.data_dir / "work"

    @property
    def result_dir(self) -> Path:
        return self.data_dir / "results"

    @property
    def import_dir(self) -> Path:
        return self.data_dir / "imports"

    @property
    def archive_dir(self) -> Path:
        return self.data_dir / "archives"

    @property
    def log_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def database_path(self) -> Path:
        return self.data_dir / "history.sqlite3"

    def prepare(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        for folder in (
            self.upload_dir,
            self.work_dir,
            self.import_dir,
            self.result_dir,
            self.archive_dir,
            self.log_dir,
        ):
            folder.mkdir(parents=True, exist_ok=True)
        # SQLite and user files must not be world-readable on platforms that support modes.
        try:
            self.data_dir.chmod(0o700)
            for folder in (
                self.upload_dir,
                self.work_dir,
                self.import_dir,
                self.result_dir,
                self.archive_dir,
                self.log_dir,
            ):
                folder.chmod(0o700)
        except OSError:
            pass
        self.prune_stale_work()

    def prune_stale_work(self, max_age_hours: int = 24) -> None:
        """Remove only stale private work and temporary archive files; never touch results/."""
        import shutil
        import time

        cutoff = time.time() - max_age_hours * 3600
        for root in (self.work_dir, self.upload_dir, self.import_dir, self.archive_dir):
            try:
                entries = list(root.iterdir())
            except OSError:
                continue
            for entry in entries:
                try:
                    if entry.stat().st_mtime < cutoff:
                        if entry.is_dir() and not entry.is_symlink():
                            shutil.rmtree(entry, ignore_errors=True)
                        elif entry.is_file() or entry.is_symlink():
                            entry.unlink(missing_ok=True)
                except OSError:
                    continue

    @classmethod
    def for_desktop(cls, data_dir: str | Path | None = None) -> Settings:
        configured = data_dir or os.environ.get("BATCHCONV_DATA_DIR")
        root = Path(configured).expanduser() if configured else Path.home() / ".local" / "share" / "batchconv"
        settings = cls(data_dir=root.resolve(), allow_dev_token_endpoint=True)
        settings.prepare()
        return settings

    @classmethod
    def for_android(cls, app_user_data_dir: str | Path) -> Settings:
        settings = cls(
            data_dir=(Path(app_user_data_dir) / "batchconv").resolve(), allow_dev_token_endpoint=False
        )
        settings.prepare()
        return settings
