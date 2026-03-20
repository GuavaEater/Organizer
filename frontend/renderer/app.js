/**
 * Organizer Frontend Application
 * Handles all UI interactions and API communication.
 */

// ===== Configuration =====
let API_BASE = 'http://127.0.0.1:8000';
let config = {};

// ===== Initialize =====
document.addEventListener('DOMContentLoaded', async () => {
    // Get backend port from Electron
    if (window.electronAPI) {
        const port = window.electronAPI.getBackendPort();
        if (port) {
            API_BASE = `http://127.0.0.1:${port}`;
        }
    }
    
    // Initialize navigation
    initNavigation();
    
    // Initialize modals
    initModals();
    
    // Initialize event listeners
    initEventListeners();
    
    // Check backend connection
    await checkConnection();
    
    // Load initial data
    await loadDashboard();
});

// ===== API Helper =====
async function api(endpoint, options = {}) {
    const url = `${API_BASE}/api${endpoint}`;
    
    const defaultOptions = {
        headers: {
            'Content-Type': 'application/json',
        },
    };
    
    const response = await fetch(url, { ...defaultOptions, ...options });
    
    if (!response.ok) {
        const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
        throw new Error(error.detail || `HTTP ${response.status}`);
    }
    
    return response.json();
}

// ===== Connection Check =====
async function checkConnection() {
    const indicator = document.getElementById('status-indicator');
    
    try {
        await api('/status');
        indicator.classList.add('online');
        indicator.classList.remove('offline');
        indicator.querySelector('.text').textContent = 'Connected';
        return true;
    } catch (e) {
        indicator.classList.remove('online');
        indicator.classList.add('offline');
        indicator.querySelector('.text').textContent = 'Disconnected';
        return false;
    }
}

// ===== Navigation =====
function initNavigation() {
    const navLinks = document.querySelectorAll('.nav-links a');
    
    navLinks.forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            const page = link.dataset.page;
            navigateTo(page);
        });
    });
}

function navigateTo(pageName) {
    // Update nav links
    document.querySelectorAll('.nav-links a').forEach(link => {
        link.classList.toggle('active', link.dataset.page === pageName);
    });
    
    // Update pages
    document.querySelectorAll('.page').forEach(page => {
        page.classList.toggle('active', page.id === `page-${pageName}`);
    });
    
    // Load page data
    switch (pageName) {
        case 'dashboard':
            loadDashboard();
            break;
        case 'triage':
            loadEmailTriage();
            break;
        case 'review':
            loadTaskReview();
            break;
        case 'tasks':
            loadTaskManager();
            break;
        case 'settings':
            loadSettings();
            break;
    }
}

// ===== Toast Notifications =====
function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    
    setTimeout(() => {
        toast.remove();
    }, 4000);
}

// ===== Modal Management =====
function initModals() {
    const modal = document.getElementById('task-modal');
    const closeBtn = modal.querySelector('.modal-close');
    const cancelBtn = modal.querySelector('.modal-cancel');
    
    closeBtn.addEventListener('click', () => closeModal(modal));
    cancelBtn.addEventListener('click', () => closeModal(modal));
    
    modal.addEventListener('click', (e) => {
        if (e.target === modal) closeModal(modal);
    });
    
    // Task form submission
    document.getElementById('task-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        await saveTask();
    });
}

function openModal(modal) {
    modal.classList.add('active');
}

function closeModal(modal) {
    modal.classList.remove('active');
}

// ===== Event Listeners =====
function initEventListeners() {
    // Dashboard
    document.getElementById('btn-run-now').addEventListener('click', runProcessing);
    
    // Email Triage
    document.getElementById('btn-refresh-emails').addEventListener('click', loadEmailTriage);
    document.getElementById('filter-relevant').addEventListener('change', loadEmailTriage);
    
    // Task Manager
    document.getElementById('btn-add-task').addEventListener('click', () => openAddTaskModal());
    document.getElementById('filter-status').addEventListener('change', loadTaskManager);
    
    // Settings
    document.getElementById('btn-test-llm').addEventListener('click', testLLMConnection);
    document.getElementById('btn-refresh-folders').addEventListener('click', loadOutlookFolders);
    document.getElementById('btn-save-settings').addEventListener('click', saveSettings);
    document.getElementById('llm-provider').addEventListener('change', onProviderChange);
    
    // Tag inputs
    initTagInput('key-people');
    initTagInput('keywords');
}

// ===== Dashboard =====
async function loadDashboard() {
    try {
        const status = await api('/status');
        
        // Update stats
        document.getElementById('stat-pending').textContent = status.task_stats?.pending_review || 0;
        document.getElementById('stat-approved').textContent = status.task_stats?.approved || 0;
        document.getElementById('stat-completed').textContent = status.task_stats?.completed || 0;
        document.getElementById('stat-emails').textContent = status.processing_stats?.total_processed || 0;
        
        // Update scheduler status
        document.getElementById('scheduler-running').textContent = 
            status.scheduler?.running ? 'Running' : 'Stopped';
        document.getElementById('scheduler-next').textContent = 
            status.scheduler?.next_run ? new Date(status.scheduler.next_run).toLocaleString() : 'N/A';
        document.getElementById('scheduler-interval').textContent = 
            status.scheduler?.interval_minutes || 'N/A';
        
        // Load recent activity
        loadRecentActivity();
    } catch (e) {
        showToast('Failed to load dashboard: ' + e.message, 'error');
    }
}

async function loadRecentActivity() {
    const container = document.getElementById('recent-activity');
    
    try {
        const emails = await api('/emails/processed?limit=10');
        
        if (emails.length === 0) {
            container.innerHTML = '<p class="placeholder">No recent activity</p>';
            return;
        }
        
        container.innerHTML = emails.map(email => `
            <div class="activity-item">
                <div>
                    <strong>${escapeHtml(email.subject || '(No Subject)')}</strong>
                    <br>
                    <small>From: ${escapeHtml(email.sender || 'Unknown')}</small>
                </div>
                <span class="time">${formatDate(email.processed_at)}</span>
            </div>
        `).join('');
    } catch (e) {
        container.innerHTML = '<p class="placeholder">Failed to load activity</p>';
    }
}

async function runProcessing() {
    const btn = document.getElementById('btn-run-now');
    btn.disabled = true;
    btn.textContent = '⏳ Processing...';
    
    try {
        const result = await api('/emails/process', { method: 'POST' });
        
        if (result.success) {
            showToast(`Processed ${result.emails_fetched} emails, created ${result.tasks_created} tasks`, 'success');
            loadDashboard();
        } else {
            showToast(result.error || 'Processing failed', 'error');
        }
    } catch (e) {
        showToast('Failed to process: ' + e.message, 'error');
    } finally {
        btn.disabled = false;
        btn.textContent = '▶️ Process Emails Now';
    }
}

// ===== Email Triage =====
async function loadEmailTriage() {
    const tbody = document.getElementById('emails-tbody');
    const relevantOnly = document.getElementById('filter-relevant').checked;
    
    tbody.innerHTML = '<tr><td colspan="5" class="placeholder">Loading...</td></tr>';
    
    try {
        const emails = await api(`/emails/processed?limit=100&relevant_only=${relevantOnly}`);
        
        if (emails.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" class="placeholder">No emails found</td></tr>';
            return;
        }
        
        tbody.innerHTML = emails.map(email => `
            <tr>
                <td>${email.relevance_score || 0}</td>
                <td>${escapeHtml(email.sender || 'Unknown')}</td>
                <td>${escapeHtml(email.subject || '(No Subject)')}</td>
                <td>${formatDate(email.received_at)}</td>
                <td>${email.relevant ? '✅' : '❌'}</td>
            </tr>
        `).join('');
    } catch (e) {
        tbody.innerHTML = '<tr><td colspan="5" class="placeholder">Failed to load emails</td></tr>';
    }
}

// ===== Task Review =====
async function loadTaskReview() {
    const container = document.getElementById('review-tasks');
    const countBadge = document.getElementById('review-count');
    
    container.innerHTML = '<p class="placeholder">Loading...</p>';
    
    try {
        const tasks = await api('/tasks?status=pending_review');
        countBadge.textContent = `${tasks.length} pending`;
        
        if (tasks.length === 0) {
            container.innerHTML = '<p class="placeholder">No tasks pending review</p>';
            return;
        }
        
        container.innerHTML = tasks.map(task => `
            <div class="task-card priority-${task.priority}" data-id="${task.id}">
                <div class="task-card-header">
                    <span class="task-card-title">${escapeHtml(task.title)}</span>
                    <span class="badge priority-${task.priority}">P${task.priority}</span>
                </div>
                <div class="task-card-meta">
                    ${task.due_date ? `Due: ${formatDate(task.due_date)}` : 'No due date'} 
                    | Category: ${task.category || 'action'}
                </div>
                <div class="task-card-description">${escapeHtml(task.description || '')}</div>
                <div class="task-card-actions">
                    <button class="btn btn-success btn-sm" onclick="approveTask(${task.id})">✓ Approve</button>
                    <button class="btn btn-secondary btn-sm" onclick="editTask(${task.id})">✏️ Edit</button>
                    <button class="btn btn-danger btn-sm" onclick="dismissTask(${task.id})">✗ Dismiss</button>
                </div>
            </div>
        `).join('');
    } catch (e) {
        container.innerHTML = '<p class="placeholder">Failed to load tasks</p>';
    }
}

async function approveTask(taskId) {
    try {
        await api(`/tasks/${taskId}/approve`, { method: 'POST', body: '{}' });
        showToast('Task approved', 'success');
        loadTaskReview();
        loadDashboard();
    } catch (e) {
        showToast('Failed to approve task: ' + e.message, 'error');
    }
}

async function dismissTask(taskId) {
    try {
        await api(`/tasks/${taskId}/dismiss`, { method: 'POST' });
        showToast('Task dismissed', 'success');
        loadTaskReview();
    } catch (e) {
        showToast('Failed to dismiss task: ' + e.message, 'error');
    }
}

// ===== Task Manager =====
async function loadTaskManager() {
    const tbody = document.getElementById('tasks-tbody');
    const status = document.getElementById('filter-status').value;
    
    tbody.innerHTML = '<tr><td colspan="5" class="placeholder">Loading...</td></tr>';
    
    try {
        const url = status ? `/tasks?status=${status}` : '/tasks';
        const tasks = await api(url);
        
        if (tasks.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" class="placeholder">No tasks found</td></tr>';
            return;
        }
        
        tbody.innerHTML = tasks.map(task => `
            <tr class="priority-${task.priority}">
                <td><span class="priority-indicator"></span></td>
                <td>${escapeHtml(task.title)}</td>
                <td>${task.due_date ? formatDate(task.due_date) : '-'}</td>
                <td>${formatStatus(task.status)}</td>
                <td>
                    ${task.status === 'approved' ? 
                        `<button class="btn btn-success btn-sm" onclick="completeTask(${task.id})">✓</button>` : ''}
                    <button class="btn btn-secondary btn-sm" onclick="editTask(${task.id})">✏️</button>
                    <button class="btn btn-danger btn-sm" onclick="deleteTask(${task.id})">🗑️</button>
                </td>
            </tr>
        `).join('');
    } catch (e) {
        tbody.innerHTML = '<tr><td colspan="5" class="placeholder">Failed to load tasks</td></tr>';
    }
}

function openAddTaskModal() {
    document.getElementById('modal-title').textContent = 'Add Task';
    document.getElementById('task-form').reset();
    document.getElementById('task-id').value = '';
    openModal(document.getElementById('task-modal'));
}

async function editTask(taskId) {
    try {
        const task = await api(`/tasks/${taskId}`);
        
        document.getElementById('modal-title').textContent = 'Edit Task';
        document.getElementById('task-id').value = task.id;
        document.getElementById('task-title').value = task.title || '';
        document.getElementById('task-description').value = task.description || '';
        document.getElementById('task-priority').value = task.priority || 2;
        document.getElementById('task-due-date').value = task.due_date || '';
        document.getElementById('task-category').value = task.category || 'action';
        
        openModal(document.getElementById('task-modal'));
    } catch (e) {
        showToast('Failed to load task: ' + e.message, 'error');
    }
}

async function saveTask() {
    const taskId = document.getElementById('task-id').value;
    const data = {
        title: document.getElementById('task-title').value,
        description: document.getElementById('task-description').value,
        priority: parseInt(document.getElementById('task-priority').value),
        due_date: document.getElementById('task-due-date').value || null,
        category: document.getElementById('task-category').value,
    };
    
    try {
        if (taskId) {
            await api(`/tasks/${taskId}`, {
                method: 'PATCH',
                body: JSON.stringify(data),
            });
            showToast('Task updated', 'success');
        } else {
            await api('/tasks', {
                method: 'POST',
                body: JSON.stringify(data),
            });
            showToast('Task created', 'success');
        }
        
        closeModal(document.getElementById('task-modal'));
        loadTaskManager();
        loadTaskReview();
    } catch (e) {
        showToast('Failed to save task: ' + e.message, 'error');
    }
}

async function completeTask(taskId) {
    try {
        await api(`/tasks/${taskId}/complete`, { method: 'POST' });
        showToast('Task completed', 'success');
        loadTaskManager();
        loadDashboard();
    } catch (e) {
        showToast('Failed to complete task: ' + e.message, 'error');
    }
}

async function deleteTask(taskId) {
    if (!confirm('Are you sure you want to delete this task?')) return;
    
    try {
        await api(`/tasks/${taskId}`, { method: 'DELETE' });
        showToast('Task deleted', 'success');
        loadTaskManager();
    } catch (e) {
        showToast('Failed to delete task: ' + e.message, 'error');
    }
}

// ===== Settings =====
async function loadSettings() {
    try {
        config = await api('/config');
        
        // LLM settings
        document.getElementById('llm-provider').value = config.llm_provider || 'openai';
        onProviderChange();
        
        // Key people
        setTags('key-people', config.key_people || []);
        
        // Keywords
        setTags('keywords', config.keywords || []);
        
        // Polling settings
        document.getElementById('polling-interval').value = config.polling_interval_minutes || 15;
        document.getElementById('max-emails').value = config.max_emails_per_run || 50;
        document.getElementById('auto-start').checked = config.auto_start_polling !== false;
        
        // Load folders
        loadOutlookFolders();
    } catch (e) {
        showToast('Failed to load settings: ' + e.message, 'error');
    }
}

function onProviderChange() {
    const provider = document.getElementById('llm-provider').value;
    const settings = config.llm_settings?.[provider] || {};
    
    document.getElementById('llm-api-key').value = settings.api_key || '';
    document.getElementById('llm-base-url').value = settings.base_url || '';
    document.getElementById('llm-model').value = settings.model || '';
}

async function testLLMConnection() {
    const btn = document.getElementById('btn-test-llm');
    const result = document.getElementById('llm-test-result');
    
    btn.disabled = true;
    result.textContent = 'Testing...';
    result.className = 'test-result';
    
    const provider = document.getElementById('llm-provider').value;
    const settings = {
        api_key: document.getElementById('llm-api-key').value,
        base_url: document.getElementById('llm-base-url').value,
        model: document.getElementById('llm-model').value,
    };
    
    try {
        const response = await api('/config/test-llm', {
            method: 'POST',
            body: JSON.stringify({ provider, settings }),
        });
        
        result.textContent = response.message;
        result.className = `test-result ${response.success ? 'success' : 'error'}`;
    } catch (e) {
        result.textContent = e.message;
        result.className = 'test-result error';
    } finally {
        btn.disabled = false;
    }
}

async function loadOutlookFolders() {
    const container = document.getElementById('folder-list');
    container.innerHTML = '<p class="placeholder">Loading folders...</p>';
    
    try {
        const folders = await api('/outlook/folders');
        const selectedFolders = config.outlook_folders || ['Inbox'];
        
        if (folders.length === 0) {
            container.innerHTML = '<p class="placeholder">No folders found. Is Outlook running?</p>';
            return;
        }
        
        container.innerHTML = folders.map(folder => `
            <div class="folder-item">
                <label>
                    <input type="checkbox" name="outlook-folder" value="${escapeHtml(folder.path)}"
                        ${selectedFolders.includes(folder.path) ? 'checked' : ''}>
                    ${escapeHtml(folder.path)}
                    ${folder.unread_count ? `<small>(${folder.unread_count} unread)</small>` : ''}
                </label>
            </div>
        `).join('');
    } catch (e) {
        container.innerHTML = `<p class="placeholder">Failed to load folders: ${e.message}</p>`;
    }
}

async function saveSettings() {
    const provider = document.getElementById('llm-provider').value;
    
    const updates = {
        llm_provider: provider,
        llm_settings: {
            [provider]: {
                api_key: document.getElementById('llm-api-key').value,
                base_url: document.getElementById('llm-base-url').value,
                model: document.getElementById('llm-model').value,
            }
        },
        key_people: getTags('key-people'),
        keywords: getTags('keywords'),
        outlook_folders: getSelectedFolders(),
        polling_interval_minutes: parseInt(document.getElementById('polling-interval').value),
        max_emails_per_run: parseInt(document.getElementById('max-emails').value),
        auto_start_polling: document.getElementById('auto-start').checked,
    };
    
    try {
        await api('/config', {
            method: 'PUT',
            body: JSON.stringify(updates),
        });
        showToast('Settings saved', 'success');
        config = await api('/config');
    } catch (e) {
        showToast('Failed to save settings: ' + e.message, 'error');
    }
}

function getSelectedFolders() {
    const checkboxes = document.querySelectorAll('input[name="outlook-folder"]:checked');
    return Array.from(checkboxes).map(cb => cb.value);
}

// ===== Tag Input Helpers =====
function initTagInput(name) {
    const input = document.getElementById(`${name}-input`);
    
    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && input.value.trim()) {
            e.preventDefault();
            addTag(name, input.value.trim());
            input.value = '';
        }
    });
}

function addTag(name, value) {
    const container = document.getElementById(`${name}-tags`);
    
    // Check if already exists
    if (container.querySelector(`[data-value="${value}"]`)) return;
    
    const tag = document.createElement('span');
    tag.className = 'tag';
    tag.dataset.value = value;
    tag.innerHTML = `${escapeHtml(value)} <button type="button">&times;</button>`;
    
    tag.querySelector('button').addEventListener('click', () => tag.remove());
    
    container.appendChild(tag);
}

function setTags(name, values) {
    const container = document.getElementById(`${name}-tags`);
    container.innerHTML = '';
    values.forEach(value => addTag(name, value));
}

function getTags(name) {
    const container = document.getElementById(`${name}-tags`);
    return Array.from(container.querySelectorAll('.tag')).map(tag => tag.dataset.value);
}

// ===== Utility Functions =====
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function formatDate(dateStr) {
    if (!dateStr) return '';
    try {
        const date = new Date(dateStr);
        return date.toLocaleDateString() + ' ' + date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    } catch (e) {
        return dateStr;
    }
}

function formatStatus(status) {
    const statusMap = {
        'pending_review': '<span class="badge badge-warning">Pending</span>',
        'approved': '<span class="badge badge-success">Approved</span>',
        'completed': '<span class="badge">Completed</span>',
        'dismissed': '<span class="badge badge-danger">Dismissed</span>',
    };
    return statusMap[status] || status;
}

// Expose functions for inline event handlers
window.approveTask = approveTask;
window.dismissTask = dismissTask;
window.completeTask = completeTask;
window.editTask = editTask;
window.deleteTask = deleteTask;
