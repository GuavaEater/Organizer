"""
APScheduler-based polling scheduler for Organizer.
Handles automatic email processing at configured intervals.
"""

from datetime import datetime
from typing import Callable, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from backend.src.config import get_config, reload_config

# Global scheduler instance
_scheduler: Optional[BackgroundScheduler] = None
_job_id = "email_processing_job"


def get_scheduler() -> BackgroundScheduler:
    """Get or create the global scheduler instance."""
    global _scheduler
    if _scheduler is None:
        _scheduler = BackgroundScheduler(
            job_defaults={
                "coalesce": True,
                "max_instances": 1,
                "misfire_grace_time": 60,
            }
        )
    return _scheduler


def start_scheduler(process_func: Callable[[], None]) -> None:
    """
    Start the scheduler with the email processing job.
    
    Args:
        process_func: The function to call for processing emails.
    """
    scheduler = get_scheduler()
    config = get_config()
    
    # Remove existing job if any
    if scheduler.get_job(_job_id):
        scheduler.remove_job(_job_id)
    
    # Add the processing job
    scheduler.add_job(
        process_func,
        trigger=IntervalTrigger(minutes=config.polling_interval_minutes),
        id=_job_id,
        name="Email Processing",
        replace_existing=True,
    )
    
    if not scheduler.running:
        scheduler.start()
    
    print(f"Scheduler started, polling every {config.polling_interval_minutes} minutes")


def stop_scheduler() -> None:
    """Stop the scheduler."""
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        print("Scheduler stopped")


def update_polling_interval(minutes: int) -> None:
    """Update the polling interval for the email processing job."""
    scheduler = get_scheduler()
    job = scheduler.get_job(_job_id)
    
    if job:
        scheduler.reschedule_job(
            _job_id,
            trigger=IntervalTrigger(minutes=minutes),
        )
        print(f"Polling interval updated to {minutes} minutes")


def run_now() -> None:
    """Trigger an immediate processing run."""
    scheduler = get_scheduler()
    job = scheduler.get_job(_job_id)
    
    if job:
        # Modify the job to run immediately
        scheduler.modify_job(_job_id, next_run_time=datetime.now())
        print("Manual processing triggered")
    else:
        print("No processing job configured")


def get_scheduler_status() -> dict:
    """Get the current scheduler status."""
    scheduler = get_scheduler()
    job = scheduler.get_job(_job_id)
    
    status = {
        "running": scheduler.running,
        "job_exists": job is not None,
        "next_run": None,
        "interval_minutes": None,
    }
    
    if job:
        status["next_run"] = job.next_run_time.isoformat() if job.next_run_time else None
        
        # Try to get interval from trigger
        if hasattr(job.trigger, "interval"):
            status["interval_minutes"] = job.trigger.interval.total_seconds() / 60
    
    return status


def is_scheduler_running() -> bool:
    """Check if the scheduler is currently running."""
    return _scheduler is not None and _scheduler.running
