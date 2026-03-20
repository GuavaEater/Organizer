"""
Email processing pipeline.
Orchestrates the triage and task generation workflow using LLM providers.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from backend.src.config import get_config
from backend.src.db import (
    create_task,
    get_processed_emails,
    is_email_processed,
    mark_email_processed,
)
from backend.src.llm.factory import get_provider
from backend.src.outlook import get_outlook_emails

# Prompt templates directory
PROMPTS_DIR = Path(__file__).parent / "prompts"


def load_prompt(name: str) -> str:
    """Load a prompt template from the prompts directory."""
    prompt_file = PROMPTS_DIR / f"{name}.txt"
    if prompt_file.exists():
        return prompt_file.read_text(encoding="utf-8")
    raise FileNotFoundError(f"Prompt template not found: {name}")


def _parse_json_response(response: str) -> Any:
    """Parse JSON from LLM response, handling markdown code blocks."""
    response = response.strip()
    
    # Remove markdown code blocks if present
    if response.startswith("```"):
        lines = response.split("\n")
        # Remove first line (```json or ```)
        lines = lines[1:]
        # Remove last line (```)
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        response = "\n".join(lines)
    
    return json.loads(response)


async def triage_emails(emails: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Run the triage prompt to identify relevant emails.
    
    Args:
        emails: List of email dicts from Outlook
    
    Returns:
        List of triage results with relevance scores
    """
    if not emails:
        return []
    
    config = get_config()
    provider = get_provider()
    
    # Load and format the triage prompt
    prompt_template = load_prompt("triage")
    
    # Format emails for the prompt
    email_summaries = []
    for email in emails:
        summary = (
            f"EMAIL_ID: {email['id']}\n"
            f"From: {email['sender']} <{email['sender_email']}>\n"
            f"Subject: {email['subject']}\n"
            f"Received: {email['received_at']}\n"
            f"Body Preview: {email['body_text'][:1500]}\n"
            f"---"
        )
        email_summaries.append(summary)
    
    prompt = prompt_template.format(
        key_people="\n".join(f"- {p}" for p in config.key_people) or "- (none configured)",
        keywords="\n".join(f"- {k}" for k in config.keywords) or "- (none configured)",
        emails="\n\n".join(email_summaries),
    )
    
    system = "You are an email triage assistant. Respond only with valid JSON."
    
    response = await provider.complete(prompt, system=system, temperature=0.3)
    
    try:
        results = _parse_json_response(response)
        return results if isinstance(results, list) else []
    except json.JSONDecodeError as e:
        print(f"Failed to parse triage response: {e}")
        print(f"Response was: {response[:500]}")
        return []


async def generate_tasks_for_email(
    email: dict[str, Any],
    triage_info: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Generate tasks for a single relevant email.
    
    Args:
        email: The email dict
        triage_info: The triage result for this email
    
    Returns:
        List of generated task dicts
    """
    provider = get_provider()
    
    # Load and format the task generation prompt
    prompt_template = load_prompt("task_generation")
    
    prompt = prompt_template.format(
        subject=email["subject"],
        sender=email["sender"],
        sender_email=email["sender_email"],
        received_at=email["received_at"],
        body=email["body_text"][:3000],  # Limit body size
        relevance_score=triage_info.get("relevance_score", 50),
        matched_people=", ".join(triage_info.get("matched_people", [])) or "none",
        matched_keywords=", ".join(triage_info.get("matched_keywords", [])) or "none",
        urgency_signals=", ".join(triage_info.get("urgency_signals", [])) or "none",
    )
    
    system = "You are a productivity assistant. Respond only with valid JSON."
    
    response = await provider.complete(prompt, system=system, temperature=0.3)
    
    try:
        result = _parse_json_response(response)
        tasks = result.get("tasks", []) if isinstance(result, dict) else []
        return tasks
    except json.JSONDecodeError as e:
        print(f"Failed to parse task generation response: {e}")
        return []


async def process_emails() -> dict[str, Any]:
    """
    Main email processing pipeline.
    
    1. Fetches new emails from Outlook
    2. Runs triage to identify relevant emails
    3. Generates tasks for relevant emails
    4. Stores tasks in the database
    
    Returns:
        Processing summary dict
    """
    config = get_config()
    
    # Get already processed email IDs
    processed = get_processed_emails(limit=1000)
    processed_ids = {e["email_id"] for e in processed}
    
    # Calculate 'since' date (last 7 days by default)
    since = datetime.now() - timedelta(days=7)
    
    # Fetch emails from Outlook
    try:
        emails = get_outlook_emails(
            folder_paths=config.outlook_folders,
            since=since,
            limit=config.max_emails_per_run,
            processed_ids=processed_ids,
        )
    except Exception as e:
        return {
            "success": False,
            "error": f"Failed to fetch emails: {str(e)}",
            "emails_fetched": 0,
            "emails_relevant": 0,
            "tasks_created": 0,
        }
    
    if not emails:
        return {
            "success": True,
            "emails_fetched": 0,
            "emails_relevant": 0,
            "tasks_created": 0,
            "message": "No new emails to process",
        }
    
    # Create lookup for quick access
    email_by_id = {e["id"]: e for e in emails}
    
    # Triage emails
    triage_results = await triage_emails(emails)
    
    # Create lookup for triage results
    triage_by_id = {t["email_id"]: t for t in triage_results if "email_id" in t}
    
    # Process relevant emails
    tasks_created = 0
    relevant_count = 0
    
    for email in emails:
        email_id = email["id"]
        triage = triage_by_id.get(email_id, {"relevant": False, "relevance_score": 0})
        
        is_relevant = triage.get("relevant", False)
        relevance_score = triage.get("relevance_score", 0)
        
        if is_relevant:
            relevant_count += 1
            
            # Generate tasks
            tasks = await generate_tasks_for_email(email, triage)
            
            for task_data in tasks:
                # Calculate reminder time
                reminder = None
                if task_data.get("suggested_reminder"):
                    reminder = task_data["suggested_reminder"]
                elif task_data.get("due_date"):
                    # Default: remind 1 day before for high priority, 2 days for others
                    try:
                        due = datetime.fromisoformat(task_data["due_date"])
                        days_before = 1 if task_data.get("priority", 2) == 1 else 2
                        remind_at = due - timedelta(days=days_before)
                        reminder = remind_at.strftime("%Y-%m-%d 09:00")
                    except Exception:
                        pass
                
                # Create the task
                task_id = create_task(
                    title=task_data.get("title", "Review email")[:200],
                    description=task_data.get("description", ""),
                    priority=task_data.get("priority", 2),
                    due_date=task_data.get("due_date"),
                    category=task_data.get("category", "review"),
                    source_email_id=email_id,
                    critical_dates=json.dumps(task_data.get("critical_dates", [])),
                )
                
                tasks_created += 1
        
        # Mark email as processed
        mark_email_processed(
            email_id=email_id,
            subject=email["subject"],
            sender=email["sender"],
            sender_email=email["sender_email"],
            received_at=email["received_at"],
            relevance_score=relevance_score,
            relevant=is_relevant,
        )
    
    return {
        "success": True,
        "emails_fetched": len(emails),
        "emails_relevant": relevant_count,
        "tasks_created": tasks_created,
        "processed_at": datetime.now().isoformat(),
    }


# Synchronous wrapper for the scheduler
def process_emails_sync() -> dict[str, Any]:
    """Synchronous wrapper for process_emails to use with APScheduler."""
    import asyncio
    
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(process_emails())
