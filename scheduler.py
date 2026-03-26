"""
scheduler.py — APScheduler configuration and per-booking job scheduling.

Public API:
  get_scheduler()                          -> BackgroundScheduler
  schedule_messages_for_booking(...)       -> None
"""

import logging
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Callable

from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.background import BackgroundScheduler

from models import Booking

logger = logging.getLogger(__name__)

JOBS_DB_PATH: Path = Path(__file__).parent / "data" / "jobs.sqlite"
SCHEDULER_TIMEZONE: str = "Europe/Brussels"
EXECUTOR_MAX_WORKERS: int = 4


def get_scheduler() -> BackgroundScheduler:
    """
    Create and configure an APScheduler BackgroundScheduler.

    JobStore: SQLiteJobStore at JOBS_DB_PATH (jobs survive process restart).
    Executor: ThreadPoolExecutor with EXECUTOR_MAX_WORKERS workers.
    Timezone: SCHEDULER_TIMEZONE.

    Does NOT start the scheduler — returns it ready to have jobs added.

    Returns:
        A configured (not yet started) BackgroundScheduler.
    """
    JOBS_DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    jobstores = {
        "default": SQLAlchemyJobStore(url=f"sqlite:///{JOBS_DB_PATH}"),
    }
    executors = {
        "default": ThreadPoolExecutor(max_workers=EXECUTOR_MAX_WORKERS),
    }
    job_defaults = {
        "coalesce": True,   # merge missed fire instances into one
        "max_instances": 1,
    }

    scheduler = BackgroundScheduler(
        jobstores=jobstores,
        executors=executors,
        job_defaults=job_defaults,
        timezone=SCHEDULER_TIMEZONE,
    )
    logger.debug(
        "Scheduler configured: jobstore=%s, timezone=%s, workers=%d",
        JOBS_DB_PATH,
        SCHEDULER_TIMEZONE,
        EXECUTOR_MAX_WORKERS,
    )
    return scheduler


def make_review_request_callback(booking, dispatch_fn, rendered_text, cfg, guest_email=None, smtp_config=None):
    """
    Factory function to create a conditional review-request job callback.

    The callback checks Gmail for a review notification email within 5 days of checkout.
    If found: logs and skips dispatch (review already exists).
    If not found: dispatches the review_request template.
    If Gmail is not configured: dispatches unconditionally + warns.
    If any error occurs: dispatches anyway (fail-open).

    Args:
        booking: The Booking object (used for checkout_date, platform, booking_id)
        dispatch_fn: Callable(template_name, message_text, guest_email, smtp_config) -> None
        rendered_text: The pre-rendered review_request message text
        cfg: The Config object (contains Gmail OAuth paths)
        guest_email: Guest email address for sending (optional)
        smtp_config: SmtpConfig object with Gmail SMTP credentials (optional)

    Returns:
        A zero-argument callable (closure) suitable for APScheduler.
    """
    def _callback():
        from gmail_checker import check_for_review_email, GmailNotConfiguredError

        try:
            found = check_for_review_email(
                checkout_date=booking.checkout_date,
                platform=booking.platform,
                client_secret_path=cfg.gmail_oauth_client_secret_json,
                token_path=cfg.gmail_oauth_token_json,
            )
            if found:
                logger.info(
                    "Review email detected for booking %r — skipping review_request dispatch.",
                    booking.booking_id,
                )
            else:
                logger.info(
                    "No review email found for booking %r — dispatching review_request.",
                    booking.booking_id,
                )
                dispatch_fn("review_request", rendered_text, guest_email, smtp_config)
        except GmailNotConfiguredError:
            logger.warning(
                "Gmail not configured — sending review_request unconditionally for booking %r.",
                booking.booking_id,
            )
            dispatch_fn("review_request", rendered_text, guest_email, smtp_config)
        except Exception as e:
            logger.error(
                "Gmail check failed for booking %r: %s — dispatching review_request anyway.",
                booking.booking_id,
                e,
                exc_info=True,
            )
            dispatch_fn("review_request", rendered_text, guest_email, smtp_config)

    return _callback


def schedule_messages_for_booking(
    scheduler: BackgroundScheduler,
    booking: Booking,
    dispatch_fn: Callable[[str, str], None],
    renderer_fn: Callable[[str, dict], str],
    template_context: dict[str, str | int | float],
    cfg,
    guest_email: str = None,
    smtp_config=None,
) -> None:
    """
    Schedule 3 delayed message-dispatch jobs for one booking.

    Job 1 — Pre-arrival (id: "pre_arrival_{booking_id}"):
      run_date = checkin_date - 2 days at 09:00
      calls: dispatch_fn("pre_arrival", renderer_fn("pre_arrival", template_context), guest_email, smtp_config)

    Job 2 — Checkout reminder (id: "checkout_reminder_{booking_id}"):
      run_date = checkout_date - 1 day at 09:00
      calls: dispatch_fn("checkout_reminder", ..., guest_email, smtp_config)

    Job 3 — Review request (id: "review_request_{booking_id}"):
      run_date = checkout_date + 5 days at 10:00
      calls: make_review_request_callback() — conditional dispatch based on Gmail check

    All jobs use replace_existing=True (safe to re-run on same booking).
    If run_date is in the past: logs a warning and skips that job.

    The confirmation message is NOT scheduled here — it fires immediately in main.py.

    Args:
        scheduler: A started or not-yet-started BackgroundScheduler.
        booking: The Booking to schedule messages for.
        dispatch_fn: Callable(template_name, message_text, guest_email, smtp_config) -> None
        renderer_fn: Callable(template_name, context) -> str
        template_context: Pre-built Jinja2 context dict for this booking.
        cfg: The Config object (contains Gmail OAuth config).
        guest_email: Guest email address for sending (optional).
        smtp_config: SmtpConfig object with Gmail SMTP credentials (optional).
    """
    now = datetime.now()

    # Schedule pre_arrival and checkout_reminder (standard dispatch)
    job_specs = [
        {
            "id": f"pre_arrival_{booking.booking_id}",
            "run_date": datetime.combine(
                booking.checkin_date - timedelta(days=2),
                time(9, 0),
            ),
            "template_name": "pre_arrival",
        },
        {
            "id": f"checkout_reminder_{booking.booking_id}",
            "run_date": datetime.combine(
                booking.checkout_date - timedelta(days=1),
                time(9, 0),
            ),
            "template_name": "checkout_reminder",
        },
    ]

    for spec in job_specs:
        run_date: datetime = spec["run_date"]
        template_name: str = spec["template_name"]
        job_id: str = spec["id"]

        if run_date <= now:
            logger.warning(
                "Skipping job %r: run_date %s is in the past (booking_id=%r)",
                job_id,
                run_date.date(),
                booking.booking_id,
            )
            continue

        scheduler.add_job(
            func=dispatch_fn,
            trigger="date",
            run_date=run_date,
            args=[
                template_name,
                renderer_fn(template_name, template_context),
                guest_email,
                smtp_config,
            ],
            id=job_id,
            replace_existing=True,
            name=f"Message: {template_name} for {booking.guest_first_name}",
        )
        logger.info(
            "Scheduled job %r for booking %r at %s",
            job_id,
            booking.booking_id,
            run_date.strftime("%Y-%m-%d %H:%M"),
        )

    # Schedule review_request (conditional dispatch based on Gmail check)
    # Changed from checkout_date + 1 day to checkout_date + 5 days
    review_run_date = datetime.combine(
        booking.checkout_date + timedelta(days=5),
        time(10, 0),
    )
    review_job_id = f"review_request_{booking.booking_id}"

    if review_run_date <= now:
        logger.warning(
            "Skipping job %r: run_date %s is in the past (booking_id=%r)",
            review_job_id,
            review_run_date.date(),
            booking.booking_id,
        )
    else:
        rendered_review_text = renderer_fn("review_request", template_context)
        scheduler.add_job(
            func=make_review_request_callback(
                booking,
                dispatch_fn,
                rendered_review_text,
                cfg,
                guest_email,
                smtp_config,
            ),
            trigger="date",
            run_date=review_run_date,
            args=[],
            id=review_job_id,
            replace_existing=True,
            name=f"Review request (conditional) for {booking.guest_first_name}",
        )
        logger.info(
            "Scheduled job %r for booking %r at %s",
            review_job_id,
            booking.booking_id,
            review_run_date.strftime("%Y-%m-%d %H:%M"),
        )


if __name__ == "__main__":
    import tempfile
    from datetime import date

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s — %(message)s")

    print("scheduler.py smoke test")

    # --- Test 1: Scheduler creation ---
    with tempfile.TemporaryDirectory() as tmpdir:
        # Override JOBS_DB_PATH for test isolation
        import scheduler as sched_module
        original_path = sched_module.JOBS_DB_PATH
        sched_module.JOBS_DB_PATH = Path(tmpdir) / "test_jobs.sqlite"

        sched = get_scheduler()
        assert not sched.running, "Scheduler should not be running yet"
        print("  Scheduler created (not started): OK")

        # --- Test 2: Schedule jobs for a future booking ---
        dispatched: list[tuple[str, str]] = []

        def mock_dispatch(template_name: str, message_text: str) -> None:
            dispatched.append((template_name, message_text))

        def mock_renderer(template_name: str, context: dict) -> str:
            return f"[{template_name}] Hello {context.get('guest_first_name', '?')}"

        future_checkin = date.today() + timedelta(days=30)
        future_checkout = future_checkin + timedelta(days=3)

        future_booking = Booking.from_ical_event(
            uid="sched-test-001",
            platform="airbnb",
            summary="Reserved - Future Guest",
            checkin=future_checkin,
            checkout=future_checkout,
        )

        context = {"guest_first_name": "Future", "nights": 3}

        # Mock config with empty Gmail fields (Gmail disabled for this test)
        from dataclasses import dataclass

        @dataclass(frozen=True)
        class MockConfig:
            gmail_oauth_client_secret_json: str = ""
            gmail_oauth_token_json: str = ""

        mock_cfg = MockConfig()

        sched.start()
        try:
            schedule_messages_for_booking(
                sched,
                future_booking,
                mock_dispatch,
                mock_renderer,
                context,
                mock_cfg,
            )

            jobs = sched.get_jobs()
            assert len(jobs) == 3, f"Expected 3 jobs, got {len(jobs)}: {[j.id for j in jobs]}"

            job_ids = {j.id for j in jobs}
            assert "pre_arrival_sched-test-001" in job_ids
            assert "checkout_reminder_sched-test-001" in job_ids
            assert "review_request_sched-test-001" in job_ids
            print(f"  3 jobs scheduled with correct IDs: OK")

            # Verify run dates
            for job in jobs:
                assert job.next_run_time > datetime.now(job.next_run_time.tzinfo), \
                    f"Job {job.id} has past run_date: {job.next_run_time}"
            print("  All job run_dates are in the future: OK")

            # --- Test 3: replace_existing — re-schedule same booking ---
            schedule_messages_for_booking(
                sched,
                future_booking,
                mock_dispatch,
                mock_renderer,
                context,
                mock_cfg,
            )
            jobs_after = sched.get_jobs()
            assert len(jobs_after) == 3, f"replace_existing should keep 3 jobs, got {len(jobs_after)}"
            print("  replace_existing (no duplicates on re-run): OK")

            # --- Test 4: Past booking skips all jobs ---
            past_booking = Booking.from_ical_event(
                uid="sched-past-002",
                platform="airbnb",
                summary="Reserved - Past Guest",
                checkin=date(2020, 1, 1),
                checkout=date(2020, 1, 5),
            )
            before_count = len(sched.get_jobs())
            schedule_messages_for_booking(sched, past_booking, mock_dispatch, mock_renderer, {}, mock_cfg)
            after_count = len(sched.get_jobs())
            assert after_count == before_count, \
                f"Past booking should add 0 jobs, but count went {before_count} -> {after_count}"
            print("  Past booking skips all 3 jobs: OK")

        finally:
            sched.shutdown(wait=False)
            sched_module.JOBS_DB_PATH = original_path

    print("scheduler smoke test PASSED")
