"""Threading and queue bridge for the attendguard GUI.

All long-running operations (file loading, auditing, alert sending) run on
a worker thread, with progress and results communicated to the UI thread via
queue + after() polling. The UI never freezes.
"""

from __future__ import annotations

import queue
import threading
import time
from typing import Any, Callable, Optional


class JobResult:
    """Result returned from a background job.

    Attributes
    ----------
    success : bool
        Whether the job completed successfully.
    data : Any
        The result data (dict, list, etc.).
    error : Optional[str]
        Error message if the job failed.
    """
    def __init__(self, success: bool, data: Any = None, error: Optional[str] = None):
        self.success = success
        self.data = data
        self.error = error

    @property
    def is_ok(self) -> bool:
        return self.success and self.error is None

    @property
    def is_error(self) -> bool:
        return not self.success


class JobThread:
    """Manages a single background job with cancellation support.

    Parameters
    ----------
    target : callable
        The function to run in the background.
    args : tuple
        Positional arguments for the target function.
    kwargs : dict
        Keyword arguments for the target function.
    on_progress : callable, optional
        Callback(job_progress: float, message: str) for progress updates.
    on_result : callable, optional
        Callback(result: JobResult) called when the job finishes.
    """

    def __init__(
        self,
        target: Callable[..., Any],
        args: tuple = (),
        kwargs: dict | None = None,
        on_progress: Callable[[float, str], None] | None = None,
        on_result: Callable[[JobResult], None] | None = None,
    ):
        self.target = target
        self.args = args
        self.kwargs = kwargs or {}
        self.on_progress = on_progress
        self.on_result = on_result

        self._thread: threading.Thread | None = None
        self._cancelled = False
        self._result: JobResult | None = None
        self._progress = 0.0
        self._progress_message = ""

    def start(self) -> None:
        """Start the background thread."""
        self._cancelled = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        """Run the target function in the background thread."""
        try:
            # Call the target with progress callback wrapper
            def progress_callback(value: float, message: str = "") -> None:
                if not self._cancelled:
                    self._progress = value
                    self._progress_message = message
                    if self.on_progress:
                        try:
                            self.on_progress(value, message)
                        except Exception:
                            pass

            result = self.target(
                progress_callback=progress_callback,
                **self.kwargs,
            )
            # If result is a JobResult, use it directly; otherwise wrap it
            if isinstance(result, JobResult):
                self._result = result
            else:
                self._result = JobResult(True, result)
        except Exception as e:
            self._result = JobResult(False, error=str(e))

        # Check if cancelled mid-flight
        if self._cancelled:
            self._result = JobResult(False, error="Operation cancelled")

        # Call the result callback on the UI thread (schedule via after)
        if self.on_result and self._thread == threading.current_thread():
            # We're already in the UI thread (unlikely but safe)
            try:
                self.on_result(self._result)
            except Exception:
                pass

    cancel = property(lambda self: self._cancelled)

    def request_cancel(self) -> None:
        """Request that the job cancel at the next opportunity."""
        self._cancelled = True


class JobPool:
    """Pool of background jobs, managing multiple concurrent threads.

    Uses a simple threading model - suitable for the attendguard GUI where
    operations are typically sequential rather than truly parallel.
    """

    def __init__(self):
        self._jobs: dict[str, JobThread] = {}
        self._queue: "queue.Queue[tuple[str, JobResult]]" = queue.Queue()
        self._poll_interval = 100  # milliseconds

    def submit(
        self,
        name: str,
        target: Callable[..., Any],
        args: tuple = (),
        kwargs: dict | None = None,
        on_progress: Callable[[float, str], None] | None = None,
        on_result: Callable[[JobResult], None] | None = None,
    ) -> None:
        """Submit a new background job.

        Parameters
        ----------
        name : str
            Unique identifier for this job (used to track/cancel).
        target : callable
            The function to run in the background.
        args : tuple
            Positional arguments for the target function.
        kwargs : dict, optional
            Keyword arguments for the target function.
        on_progress : callable, optional
            Callback(progress_float, message_str) for progress updates.
        on_result : callable, optional
            Callback(result: JobResult) called when the job finishes.
        """
        if name in self._jobs:
            # Already have a job with this name; cancel the old one first
            self._jobs[name].cancel()

        job = JobThread(
            target=target,
            args=args,
            kwargs=kwargs,
            on_progress=on_progress,
            on_result=lambda r: (self._queue.put((name, r)), None),
        )
        self._jobs[name] = job
        job.start()

    def cancel(self, name: str) -> None:
        """Request cancellation of a specific job."""
        if name in self._jobs:
            self._jobs[name].cancel()

    def poll(self) -> dict[str, JobResult]:
        """Poll for completed job results.

        Returns a dict mapping job names to their JobResult.
        This should be called periodically from the UI thread (e.g., via after()).
        """
        results: dict[str, JobResult] = {}
        while True:
            try:
                name, result = self._queue.get_nowait()
                results[name] = result
            except Exception:
                break
        return results


# ──────────────────────────────────────────────────────────────────────
# Convenience: run a function in background and return immediately
# ──────────────────────────────────────────────────────────────────────

def run_in_background(
    target: Callable[..., Any],
    args: tuple = (),
    kwargs: dict | None = None,
    on_progress: Callable[[float, str], None] | None = None,
    on_result: Callable[[JobResult], None] | None = None,
) -> JobPool:
    """Create a JobPool and submit a single job to it.

    This is a convenience function for running one-off background operations.

    Returns
    -------
    JobPool
        The pool containing the submitted job. Call pool.poll() periodically
        to check for completion.
    """
    pool = JobPool()
    pool.submit(
        name="default",
        target=target,
        args=args,
        kwargs=kwargs,
        on_progress=on_progress,
        on_result=on_result,
    )
    return pool