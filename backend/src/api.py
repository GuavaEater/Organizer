"""
FastAPI backend for Organizer.
Provides REST API endpoints for the Electron frontend.
"""

from contextlib import asynccontextmanager
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.src.config import (
    LLMSettings,
    OrganizerConfig,
    get_config,
    load_config,
    reload_config,
    save_config,
)
from backend.src.db import get_processing_stats, get_processed_emails, init_db
from backend.src.llm.factory import test_provider
from backend.src.processor import process_emails
from backend.src.reminders import (
    is_reminder_scheduler_running,
    start_reminder_scheduler,
    stop_reminder_scheduler,
)
from backend.src.scheduler import (
    get_scheduler_status,
    is_scheduler_running,
    run_now,
    start_scheduler,
    stop_scheduler,
    update_polling_interval,
)
from backend.src.tasks import (
    add_reminder,
    approve_task,
    complete_task,
    create_task,
    delete_task,
    dismiss_task,
    get_task_by_id,
    get_task_stats,
    get_tasks,
    update_task,
)


# --- Pydantic Models ---

class TaskCreate(BaseModel):
    title: str
    description: str = ""
    priority: int = Field(default=2, ge=1, le=3)
    due_date: Optional[str] = None
    category: str = "action"
    critical_dates: list[dict] = Field(default_factory=list)


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[int] = Field(default=None, ge=1, le=3)
    due_date: Optional[str] = None
    status: Optional[str] = None
    category: Optional[str] = None
    critical_dates: Optional[list[dict]] = None


class TaskApprove(BaseModel):
    reminder_datetime: Optional[str] = None


class ReminderCreate(BaseModel):
    remind_at: str


class ConfigUpdate(BaseModel):
    llm_provider: Optional[str] = None
    llm_settings: Optional[dict[str, dict]] = None
    key_people: Optional[list[str]] = None
    keywords: Optional[list[str]] = None
    outlook_folders: Optional[list[str]] = None
    polling_interval_minutes: Optional[int] = None
    max_emails_per_run: Optional[int] = None
    auto_start_polling: Optional[bool] = None
    show_notifications: Optional[bool] = None


class LLMTestRequest(BaseModel):
    provider: Optional[str] = None
    settings: Optional[dict] = None


# --- Lifespan ---

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    # Startup
    init_db()
    
    config = get_config()
    
    # Start reminder scheduler
    start_reminder_scheduler()
    
    # Start email processing scheduler if configured
    if config.auto_start_polling:
        from backend.src.processor import process_emails_sync
        start_scheduler(process_emails_sync)
    
    yield
    
    # Shutdown
    stop_scheduler()
    stop_reminder_scheduler()


# --- App ---

app = FastAPI(
    title="Organizer API",
    description="Backend API for the Organizer email productivity app",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS for Electron
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Status Endpoints ---

@app.get("/api/status")
async def get_status() -> dict[str, Any]:
    """Get overall application status."""
    return {
        "status": "running",
        "scheduler": get_scheduler_status(),
        "reminders_active": is_reminder_scheduler_running(),
        "processing_stats": get_processing_stats(),
        "task_stats": get_task_stats(),
    }


# --- Email Processing Endpoints ---

@app.post("/api/emails/process")
async def trigger_processing() -> dict[str, Any]:
    """Manually trigger email processing."""
    result = await process_emails()
    return result


@app.get("/api/emails/status")
async def get_email_status() -> dict[str, Any]:
    """Get email processing status and stats."""
    return {
        "scheduler": get_scheduler_status(),
        "stats": get_processing_stats(),
    }


@app.get("/api/emails/processed")
async def list_processed_emails(
    limit: int = Query(default=50, le=500),
    offset: int = Query(default=0, ge=0),
    relevant_only: bool = False,
) -> list[dict[str, Any]]:
    """List processed emails."""
    return get_processed_emails(limit=limit, offset=offset, relevant_only=relevant_only)


# --- Outlook Endpoints ---

@app.get("/api/outlook/folders")
async def list_outlook_folders() -> list[dict[str, Any]]:
    """List available Outlook folders."""
    try:
        from backend.src.outlook import get_outlook_folders
        return get_outlook_folders()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not connect to Outlook: {str(e)}")


# --- Task Endpoints ---

@app.get("/api/tasks")
async def list_tasks(
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=100, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[dict[str, Any]]:
    """List tasks with optional filtering."""
    return get_tasks(status=status, limit=limit, offset=offset)


@app.get("/api/tasks/stats")
async def task_stats() -> dict[str, int]:
    """Get task statistics."""
    return get_task_stats()


@app.post("/api/tasks")
async def create_new_task(task: TaskCreate) -> dict[str, Any]:
    """Create a new task manually."""
    result = create_task(
        title=task.title,
        description=task.description,
        priority=task.priority,
        due_date=task.due_date,
        category=task.category,
        critical_dates=task.critical_dates,
    )
    if not result:
        raise HTTPException(status_code=500, detail="Failed to create task")
    return result


@app.get("/api/tasks/{task_id}")
async def get_task(task_id: int) -> dict[str, Any]:
    """Get a single task by ID."""
    task = get_task_by_id(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.patch("/api/tasks/{task_id}")
async def update_task_endpoint(task_id: int, updates: TaskUpdate) -> dict[str, Any]:
    """Update a task."""
    update_data = updates.model_dump(exclude_unset=True)
    result = update_task(task_id, **update_data)
    if not result:
        raise HTTPException(status_code=404, detail="Task not found")
    return result


@app.post("/api/tasks/{task_id}/approve")
async def approve_task_endpoint(task_id: int, data: TaskApprove) -> dict[str, Any]:
    """Approve a task."""
    result = approve_task(task_id, reminder_datetime=data.reminder_datetime)
    if not result:
        raise HTTPException(status_code=404, detail="Task not found")
    return result


@app.post("/api/tasks/{task_id}/dismiss")
async def dismiss_task_endpoint(task_id: int) -> dict[str, bool]:
    """Dismiss a task."""
    success = dismiss_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"success": True}


@app.post("/api/tasks/{task_id}/complete")
async def complete_task_endpoint(task_id: int) -> dict[str, bool]:
    """Mark a task as completed."""
    success = complete_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"success": True}


@app.delete("/api/tasks/{task_id}")
async def delete_task_endpoint(task_id: int) -> dict[str, bool]:
    """Delete a task."""
    success = delete_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"success": True}


@app.post("/api/tasks/{task_id}/reminders")
async def add_task_reminder(task_id: int, data: ReminderCreate) -> dict[str, Any]:
    """Add a reminder to a task."""
    reminder_id = add_reminder(task_id, data.remind_at)
    if reminder_id is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"reminder_id": reminder_id}


# --- Config Endpoints ---

@app.get("/api/config")
async def get_configuration() -> dict[str, Any]:
    """Get current configuration (API keys masked)."""
    config = load_config()
    data = config.model_dump()
    
    # Mask API keys
    for provider, settings in data.get("llm_settings", {}).items():
        if settings.get("api_key"):
            key = settings["api_key"]
            if len(key) > 8:
                settings["api_key"] = key[:4] + "****" + key[-4:]
            else:
                settings["api_key"] = "****"
    
    return data


@app.put("/api/config")
async def update_configuration(updates: ConfigUpdate) -> dict[str, Any]:
    """Update configuration."""
    config = load_config()
    
    update_data = updates.model_dump(exclude_unset=True)
    
    for key, value in update_data.items():
        if key == "llm_settings" and value:
            # Merge LLM settings
            for provider, settings in value.items():
                if provider in config.llm_settings:
                    existing = config.llm_settings[provider]
                    for setting_key, setting_value in settings.items():
                        setattr(existing, setting_key, setting_value)
                else:
                    config.llm_settings[provider] = LLMSettings(**settings)
        elif hasattr(config, key):
            setattr(config, key, value)
    
    save_config(config)
    reload_config()
    
    # Update polling interval if changed
    if "polling_interval_minutes" in update_data:
        update_polling_interval(update_data["polling_interval_minutes"])
    
    return {"success": True}


@app.post("/api/config/test-llm")
async def test_llm_connection(request: LLMTestRequest) -> dict[str, Any]:
    """Test the LLM provider connection."""
    settings = None
    if request.settings:
        settings = LLMSettings(**request.settings)
    
    success, message = await test_provider(request.provider, settings)
    return {
        "success": success,
        "message": message,
    }


# --- Scheduler Control ---

@app.post("/api/scheduler/start")
async def start_email_scheduler() -> dict[str, bool]:
    """Start the email processing scheduler."""
    from backend.src.processor import process_emails_sync
    start_scheduler(process_emails_sync)
    return {"success": True}


@app.post("/api/scheduler/stop")
async def stop_email_scheduler() -> dict[str, bool]:
    """Stop the email processing scheduler."""
    stop_scheduler()
    return {"success": True}


@app.post("/api/scheduler/run-now")
async def run_scheduler_now() -> dict[str, Any]:
    """Trigger immediate processing."""
    if is_scheduler_running():
        run_now()
        return {"success": True, "message": "Processing triggered"}
    else:
        # Run directly if scheduler not running
        result = await process_emails()
        return result
