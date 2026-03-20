"""
Windows toast notification reminders module.
Uses winotify for native Windows notifications.
"""

import platform
from datetime import datetime
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from backend.src.db import get_pending_reminders, mark_reminder_fired

# Global reminder scheduler
_reminder_scheduler: Optional[BackgroundScheduler] = None
_reminder_job_id = "reminder_check_job"


def _show_notification(title: str, message: str, task_id: int) -> None:
    """Show a Windows toast notification."""
    if platform.system() != "Windows":
        # On non-Windows, just print
        print(f"[REMINDER] {title}: {message}")
        return
    
    try:
        from winotify import Notification, audio
        
        toast = Notification(
            app_id="Organizer",
            title=title,
            msg=message[:200],  # Windows limits message length
            duration="long",
        )
        
        # Add sound
        toast.set_audio(audio.Reminder, loop=False)
        
        # Show the notification
        toast.show()
    except ImportError:
        print(f"[REMINDER] {title}: {message}")
    except Exception as e:
        print(f"Failed to show notification: {e}")


def check_and_fire_reminders() -> int:
    """
    Check for due reminders and fire them.
    
    Returns:
        Number of reminders fired
    """
    now = datetime.now().isoformat()
    
    # Get all pending reminders that are due
    pending = get_pending_reminders(before=now)
    
    fired_count = 0
    
    for reminder in pending:
        # Show notification
        _show_notification(
            title=f"Task Reminder: {reminder['task_title'][:50]}",
            message=reminder.get("task_description", "")[:150] or "You have a task to complete.",
            task_id=reminder["task_id"],
        )
        
        # Mark as fired
        mark_reminder_fired(reminder["id"])
        fired_count += 1
    
    if fired_count > 0:
        print(f"Fired {fired_count} reminder(s)")
    
    return fired_count


def start_reminder_scheduler() -> None:
    """Start the reminder checking scheduler."""
    global _reminder_scheduler
    
    if _reminder_scheduler is not None and _reminder_scheduler.running:
        return
    
    _reminder_scheduler = BackgroundScheduler(
        job_defaults={
            "coalesce": True,
            "max_instances": 1,
        }
    )
    
    _reminder_scheduler.add_job(
        check_and_fire_reminders,
        trigger=IntervalTrigger(minutes=1),
        id=_reminder_job_id,
        name="Reminder Check",
        replace_existing=True,
    )
    
    _reminder_scheduler.start()
    print("Reminder scheduler started")


def stop_reminder_scheduler() -> None:
    """Stop the reminder scheduler."""
    global _reminder_scheduler
    
    if _reminder_scheduler is not None and _reminder_scheduler.running:
        _reminder_scheduler.shutdown(wait=False)
        _reminder_scheduler = None
        print("Reminder scheduler stopped")


def is_reminder_scheduler_running() -> bool:
    """Check if the reminder scheduler is running."""
    return _reminder_scheduler is not None and _reminder_scheduler.running
