"""
Tests for the FastAPI backend endpoints.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
import tempfile
import os
from pathlib import Path

# Set up test database before importing
test_db_dir = tempfile.mkdtemp()
os.environ['ORGANIZER_DB_PATH'] = str(Path(test_db_dir) / 'test_api.db')


@pytest.fixture
def client():
    """Create a test client with mocked dependencies."""
    # Mock the Outlook and scheduler modules to avoid Windows-specific imports
    with patch('backend.src.api.start_reminder_scheduler'), \
         patch('backend.src.api.stop_reminder_scheduler'), \
         patch('backend.src.api.start_scheduler'), \
         patch('backend.src.api.stop_scheduler'), \
         patch('backend.src.api.get_config') as mock_config:
        
        mock_config.return_value = MagicMock(
            auto_start_polling=False,
            llm_provider='openai',
            llm_settings={},
            key_people=[],
            keywords=[],
            outlook_folders=['Inbox'],
            polling_interval_minutes=15,
        )
        
        from backend.src.api import app
        from backend.src.db import init_db
        
        init_db()
        
        with TestClient(app) as test_client:
            yield test_client


class TestStatusEndpoint:
    """Tests for the /api/status endpoint."""
    
    def test_status_returns_ok(self, client):
        """Test that status endpoint returns successfully."""
        response = client.get('/api/status')
        
        assert response.status_code == 200
        data = response.json()
        assert 'status' in data
        assert data['status'] == 'running'


class TestTaskEndpoints:
    """Tests for task-related endpoints."""
    
    def test_create_task(self, client):
        """Test creating a task via API."""
        response = client.post('/api/tasks', json={
            'title': 'Test Task',
            'description': 'Test description',
            'priority': 1,
            'category': 'action',
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data['title'] == 'Test Task'
        assert data['priority'] == 1
    
    def test_get_tasks(self, client):
        """Test listing tasks."""
        # Create a task first
        client.post('/api/tasks', json={'title': 'Task 1'})
        client.post('/api/tasks', json={'title': 'Task 2'})
        
        response = client.get('/api/tasks')
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 2
    
    def test_get_task_by_id(self, client):
        """Test getting a single task."""
        create_response = client.post('/api/tasks', json={'title': 'Single Task'})
        task_id = create_response.json()['id']
        
        response = client.get(f'/api/tasks/{task_id}')
        
        assert response.status_code == 200
        assert response.json()['title'] == 'Single Task'
    
    def test_update_task(self, client):
        """Test updating a task."""
        create_response = client.post('/api/tasks', json={'title': 'Original'})
        task_id = create_response.json()['id']
        
        response = client.patch(f'/api/tasks/{task_id}', json={
            'title': 'Updated',
            'priority': 3,
        })
        
        assert response.status_code == 200
        assert response.json()['title'] == 'Updated'
        assert response.json()['priority'] == 3
    
    def test_approve_task(self, client):
        """Test approving a task."""
        create_response = client.post('/api/tasks', json={'title': 'To Approve'})
        task_id = create_response.json()['id']
        
        response = client.post(f'/api/tasks/{task_id}/approve', json={})
        
        assert response.status_code == 200
        assert response.json()['status'] == 'approved'
    
    def test_complete_task(self, client):
        """Test completing a task."""
        create_response = client.post('/api/tasks', json={'title': 'To Complete'})
        task_id = create_response.json()['id']
        client.post(f'/api/tasks/{task_id}/approve', json={})
        
        response = client.post(f'/api/tasks/{task_id}/complete')
        
        assert response.status_code == 200
    
    def test_delete_task(self, client):
        """Test deleting a task."""
        create_response = client.post('/api/tasks', json={'title': 'To Delete'})
        task_id = create_response.json()['id']
        
        response = client.delete(f'/api/tasks/{task_id}')
        
        assert response.status_code == 200
        
        # Verify it's gone
        get_response = client.get(f'/api/tasks/{task_id}')
        assert get_response.status_code == 404
    
    def test_task_not_found(self, client):
        """Test 404 for non-existent task."""
        response = client.get('/api/tasks/99999')
        assert response.status_code == 404


class TestConfigEndpoints:
    """Tests for configuration endpoints."""
    
    def test_get_config(self, client):
        """Test getting configuration."""
        response = client.get('/api/config')
        
        assert response.status_code == 200
        data = response.json()
        assert 'llm_provider' in data
        assert 'key_people' in data


class TestTaskStats:
    """Tests for task statistics."""
    
    def test_get_stats(self, client):
        """Test getting task statistics."""
        # Create some tasks
        client.post('/api/tasks', json={'title': 'Task 1'})
        create_response = client.post('/api/tasks', json={'title': 'Task 2'})
        task_id = create_response.json()['id']
        client.post(f'/api/tasks/{task_id}/approve', json={})
        
        response = client.get('/api/tasks/stats')
        
        assert response.status_code == 200
        data = response.json()
        assert 'total' in data
        assert 'pending_review' in data
        assert 'approved' in data
