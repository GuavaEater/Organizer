"""
Task operations module.
Provides business logic for task management with approval workflow.
"""

import json
from datetime import datetime, timedelta
from typing import Any, Optional

from backend.src.db import (
    approve_task as db_approve_task,
    create_reminder,
    create_task as db_create_task,
    delete_task as db_delete_task,
    get_reminders_for_task,
    get_task,
    get_tasks as db_get_tasks,
    update_task as db_update_task,
)


def get_tasks(
    status: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """
    Get tasks with optional filtering.
    
    Args:
        status: Filter by status ('pending_review', 'approved', 'completed', 'dismissed')
        limit: Maximum number of tasks to return
        offset: Offset for pagination
    
    Returns:
        List of task dicts with parsed critical_dates
    """
    tasks = db_get_tasks(status=status, limit=limit, offset=offset)
    
    # Parse critical_dates JSON for each task
    for task in tasks:
        if task.get("critical_dates"):
            try:
                task["critical_dates"] = json.loads(task["critical_dates"])
            except json.JSONDecodeError:
                task["critical_dates"] = []
        else:
            task["critical_dates"] = []
        
        # Add reminders
        task["reminders"] = get_reminders_for_task(task["id"])
    
    return tasks


def get_task_by_id(task_id: int) -> Optional[dict[str, Any]]:
    """Get a single task with its reminders."""
    task = get_task(task_id)
    if task:
        if task.get("critical_dates"):
            try:
                task["critical_dates"] = json.loads(task["critical_dates"])
            except json.JSONDecodeError:
                task["critical_dates"] = []
        task["reminders"] = get_reminders_for_task(task_id)
    return task


def create_task(
    title: str,
    description: str = "",
    priority: int = 2,
    due_date: str | None = None,
    category: str = "action",
    source_email_id: str | None = None,
    critical_dates: list[dict] | None = None,
) -> dict[str, Any]:
    """
    Create a new task.
    
    Returns:
        The created task dict
    """
    critical_dates_json = json.dumps(critical_dates or [])
    
    task_id = db_create_task(
        title=title,
        description=description,
        priority=priority,
        due_date=due_date,
        category=category,
        source_email_id=source_email_id,
        critical_dates=critical_dates_json,
    )
    
    return get_task_by_id(task_id)  # type: ignore


def update_task(task_id: int, **updates: Any) -> Optional[dict[str, Any]]:
    """
    Update a task's fields.
    
    Args:
        task_id: The task ID
        **updates: Fields to update
    
    Returns:
        The updated task or None if not found
    """
    # Handle critical_dates serialization
    if "critical_dates" in updates and isinstance(updates["critical_dates"], list):
        updates["critical_dates"] = json.dumps(updates["critical_dates"])
    
    success = db_update_task(task_id, **updates)
    return get_task_by_id(task_id) if success else None


def approve_task(
    task_id: int,
    reminder_datetime: str | None = None,
) -> Optional[dict[str, Any]]:
    """
    Approve a pending task and optionally set a reminder.
    
    Args:
        task_id: The task ID
        reminder_datetime: When to remind (ISO format or 'YYYY-MM-DD HH:MM')
    
    Returns:
        The updated task or None if not found
    """
    task = get_task(task_id)
    if not task:
        return None
    
    # If no reminder specified but task has a due date, create default reminder
    if not reminder_datetime and task.get("due_date"):
        try:
            due = datetime.fromisoformat(task["due_date"])
            priority = task.get("priority", 2)
            days_before = 1 if priority == 1 else 2
            remind_at = due - timedelta(days=days_before)
            reminder_datetime = remind_at.strftime("%Y-%m-%d 09:00")
        except Exception:
            pass
    
    success = db_approve_task(task_id, reminder_datetime)
    return get_task_by_id(task_id) if success else None


def dismiss_task(task_id: int) -> bool:
    """Dismiss a task (mark as dismissed)."""
    return db_update_task(task_id, status="dismissed")


def complete_task(task_id: int) -> bool:
    """Mark a task as completed."""
    return db_update_task(task_id, status="completed")


def delete_task(task_id: int) -> bool:
    """Delete a task permanently."""
    return db_delete_task(task_id)


def add_reminder(task_id: int, remind_at: str) -> Optional[int]:
    """
    Add a reminder to an existing task.
    
    Args:
        task_id: The task ID
        remind_at: When to remind (ISO format)
    
    Returns:
        The reminder ID or None if task not found
    """
    task = get_task(task_id)
    if not task:
        return None
    
    return create_reminder(task_id, remind_at)


def get_task_stats() -> dict[str, int]:
    """Get task statistics by status."""
    all_tasks = db_get_tasks(limit=10000)
    
    stats = {
        "total": len(all_tasks),
        "pending_review": 0,
        "approved": 0,
        "completed": 0,
        "dismissed": 0,
    }
    
    for task in all_tasks:
        status = task.get("status", "pending_review")
        if status in stats:
            stats[status] += 1
    
    return stats
