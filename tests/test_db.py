"""
Tests for the database module.
"""

import pytest
import tempfile
import os
from pathlib import Path

# Set up test database path before importing db module
test_db_dir = tempfile.mkdtemp()
os.environ['ORGANIZER_DB_PATH'] = str(Path(test_db_dir) / 'test.db')

from backend.src import db


@pytest.fixture(autouse=True)
def setup_db():
    """Initialize a fresh database for each test."""
    # Re-initialize for each test
    db.init_db()
    yield
    # Cleanup is handled by temp directory


class TestTasks:
    """Tests for task operations."""
    
    def test_create_task(self):
        """Test creating a task."""
        task_id = db.create_task(
            title="Test Task",
            description="A test description",
            priority=1,
            due_date="2026-03-25",
            category="action",
        )
        
        assert task_id is not None
        assert task_id > 0
    
    def test_get_task(self):
        """Test retrieving a task."""
        task_id = db.create_task(title="Get Test")
        task = db.get_task(task_id)
        
        assert task is not None
        assert task['title'] == "Get Test"
        assert task['status'] == 'pending_review'
    
    def test_update_task(self):
        """Test updating a task."""
        task_id = db.create_task(title="Original")
        
        success = db.update_task(task_id, title="Updated", priority=3)
        
        assert success
        task = db.get_task(task_id)
        assert task['title'] == "Updated"
        assert task['priority'] == 3
    
    def test_delete_task(self):
        """Test deleting a task."""
        task_id = db.create_task(title="To Delete")
        
        success = db.delete_task(task_id)
        
        assert success
        assert db.get_task(task_id) is None
    
    def test_approve_task(self):
        """Test approving a task with a reminder."""
        task_id = db.create_task(title="To Approve")
        
        success = db.approve_task(task_id, reminder_datetime="2026-03-24 09:00")
        
        assert success
        task = db.get_task(task_id)
        assert task['status'] == 'approved'
        
        # Check reminder was created
        reminders = db.get_reminders_for_task(task_id)
        assert len(reminders) == 1
        assert reminders[0]['remind_at'] == "2026-03-24 09:00"
    
    def test_get_tasks_by_status(self):
        """Test filtering tasks by status."""
        db.create_task(title="Pending 1")
        db.create_task(title="Pending 2")
        task_id = db.create_task(title="Approved")
        db.approve_task(task_id)
        
        pending = db.get_tasks(status='pending_review')
        approved = db.get_tasks(status='approved')
        
        assert len(pending) == 2
        assert len(approved) == 1


class TestReminders:
    """Tests for reminder operations."""
    
    def test_create_reminder(self):
        """Test creating a reminder."""
        task_id = db.create_task(title="With Reminder")
        
        reminder_id = db.create_reminder(task_id, "2026-03-24 10:00")
        
        assert reminder_id is not None
        assert reminder_id > 0
    
    def test_get_pending_reminders(self):
        """Test getting pending reminders before a datetime."""
        task_id = db.create_task(title="Task")
        db.create_reminder(task_id, "2026-03-20 09:00")  # Should be included
        db.create_reminder(task_id, "2026-03-25 09:00")  # Should be excluded
        
        pending = db.get_pending_reminders(before="2026-03-21 00:00")
        
        assert len(pending) == 1
        assert pending[0]['remind_at'] == "2026-03-20 09:00"
    
    def test_mark_reminder_fired(self):
        """Test marking a reminder as fired."""
        task_id = db.create_task(title="Task")
        reminder_id = db.create_reminder(task_id, "2026-03-20 09:00")
        
        success = db.mark_reminder_fired(reminder_id)
        
        assert success
        pending = db.get_pending_reminders()
        assert len(pending) == 0


class TestProcessedEmails:
    """Tests for processed email operations."""
    
    def test_mark_email_processed(self):
        """Test marking an email as processed."""
        db.mark_email_processed(
            email_id="test-email-123",
            subject="Test Subject",
            sender="John Doe",
            sender_email="john@example.com",
            received_at="2026-03-20 10:00",
            relevance_score=75,
            relevant=True,
        )
        
        emails = db.get_processed_emails()
        assert len(emails) == 1
        assert emails[0]['email_id'] == "test-email-123"
        assert emails[0]['relevant'] == 1
    
    def test_is_email_processed(self):
        """Test checking if an email was processed."""
        db.mark_email_processed(
            email_id="processed-email",
            subject="Test",
            sender="Test",
            sender_email="test@test.com",
            received_at="2026-03-20",
        )
        
        assert db.is_email_processed("processed-email")
        assert not db.is_email_processed("not-processed")
    
    def test_get_processing_stats(self):
        """Test getting processing statistics."""
        db.mark_email_processed(
            email_id="email-1", subject="", sender="", sender_email="",
            received_at="2026-03-20", relevant=True, relevance_score=80
        )
        db.mark_email_processed(
            email_id="email-2", subject="", sender="", sender_email="",
            received_at="2026-03-20", relevant=False, relevance_score=20
        )
        
        stats = db.get_processing_stats()
        
        assert stats['total_processed'] == 2
        assert stats['relevant_count'] == 1
