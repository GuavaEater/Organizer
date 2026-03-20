/**
 * Electron main process for Organizer.
 * Spawns the Python backend and creates the browser window.
 */

const { app, BrowserWindow, shell, dialog } = require('electron');
const path = require('path');
const fs = require('fs');
const { spawn } = require('child_process');
const os = require('os');

// Keep reference to prevent garbage collection
let mainWindow = null;
let backendProcess = null;
let backendPort = null;

// Determine if we're in development or production
const isDev = !app.isPackaged;

/**
 * Get the path to the backend executable or Python script.
 */
function getBackendPath() {
    if (isDev) {
        // Development: run Python directly
        return null; // Will use python command
    } else {
        // Production: use bundled backend.exe
        const resourcePath = process.resourcesPath;
        const backendExe = path.join(resourcePath, 'backend', 'backend.exe');
        if (fs.existsSync(backendExe)) {
            return backendExe;
        }
        // Fallback to Python if exe not found
        return null;
    }
}

/**
 * Get the port file path where backend writes its port.
 */
function getPortFilePath() {
    return path.join(os.tmpdir(), 'organizer_port.txt');
}

/**
 * Read the port from the port file with retries.
 */
async function readPortFile(maxRetries = 30, delayMs = 500) {
    const portFile = getPortFilePath();
    
    for (let i = 0; i < maxRetries; i++) {
        if (fs.existsSync(portFile)) {
            try {
                const content = fs.readFileSync(portFile, 'utf8').trim();
                const port = parseInt(content, 10);
                if (!isNaN(port) && port > 0) {
                    return port;
                }
            } catch (e) {
                // Ignore read errors, retry
            }
        }
        await new Promise(resolve => setTimeout(resolve, delayMs));
    }
    
    throw new Error('Could not read backend port after ' + maxRetries + ' attempts');
}

/**
 * Start the Python backend server.
 */
async function startBackend() {
    // Clean up old port file
    const portFile = getPortFilePath();
    if (fs.existsSync(portFile)) {
        fs.unlinkSync(portFile);
    }
    
    const backendPath = getBackendPath();
    
    if (backendPath) {
        // Production: run the bundled executable
        console.log('Starting backend from:', backendPath);
        backendProcess = spawn(backendPath, [], {
            cwd: path.dirname(backendPath),
            stdio: ['ignore', 'pipe', 'pipe'],
        });
    } else {
        // Development: run Python module
        const cwd = isDev ? path.join(__dirname, '..') : process.resourcesPath;
        console.log('Starting backend with Python from:', cwd);
        
        // Try python3 first, then python
        const pythonCmd = process.platform === 'win32' ? 'python' : 'python3';
        
        backendProcess = spawn(pythonCmd, ['-m', 'backend.src.main'], {
            cwd: cwd,
            stdio: ['ignore', 'pipe', 'pipe'],
            env: { ...process.env, PYTHONUNBUFFERED: '1' },
        });
    }
    
    // Log backend output
    backendProcess.stdout.on('data', (data) => {
        console.log('[Backend]', data.toString().trim());
    });
    
    backendProcess.stderr.on('data', (data) => {
        console.error('[Backend Error]', data.toString().trim());
    });
    
    backendProcess.on('error', (err) => {
        console.error('Failed to start backend:', err);
        dialog.showErrorBox('Backend Error', 
            'Could not start the backend server.\n\n' + err.message);
    });
    
    backendProcess.on('exit', (code, signal) => {
        console.log('Backend exited with code:', code, 'signal:', signal);
        backendProcess = null;
        
        // If the window is still open and backend crashed, show error
        if (mainWindow && code !== 0 && code !== null) {
            dialog.showErrorBox('Backend Crashed', 
                'The backend server has stopped unexpectedly.');
        }
    });
    
    // Wait for the backend to write its port
    backendPort = await readPortFile();
    console.log('Backend started on port:', backendPort);
    
    return backendPort;
}

/**
 * Stop the backend server.
 */
function stopBackend() {
    if (backendProcess) {
        console.log('Stopping backend...');
        
        if (process.platform === 'win32') {
            // Windows: use taskkill to ensure child processes are killed
            spawn('taskkill', ['/pid', backendProcess.pid.toString(), '/f', '/t']);
        } else {
            backendProcess.kill('SIGTERM');
        }
        
        backendProcess = null;
    }
    
    // Clean up port file
    const portFile = getPortFilePath();
    if (fs.existsSync(portFile)) {
        try {
            fs.unlinkSync(portFile);
        } catch (e) {
            // Ignore
        }
    }
}

/**
 * Create the main browser window.
 */
function createWindow() {
    mainWindow = new BrowserWindow({
        width: 1280,
        height: 800,
        minWidth: 800,
        minHeight: 600,
        webPreferences: {
            nodeIntegration: false,
            contextIsolation: true,
            preload: path.join(__dirname, 'preload.js'),
        },
        show: false, // Don't show until ready
        title: 'Organizer',
        icon: path.join(__dirname, 'assets', 'icon.png'),
    });
    
    // Show when ready
    mainWindow.once('ready-to-show', () => {
        mainWindow.show();
    });
    
    // Load the app
    const url = `http://127.0.0.1:${backendPort}`;
    
    // Load the frontend HTML directly (served statically or as file)
    mainWindow.loadFile(path.join(__dirname, 'renderer', 'index.html'));
    
    // Open external links in browser
    mainWindow.webContents.setWindowOpenHandler(({ url }) => {
        shell.openExternal(url);
        return { action: 'deny' };
    });
    
    // Open DevTools in development
    if (isDev) {
        mainWindow.webContents.openDevTools();
    }
    
    mainWindow.on('closed', () => {
        mainWindow = null;
    });
}

// App lifecycle
app.whenReady().then(async () => {
    try {
        await startBackend();
        createWindow();
    } catch (err) {
        console.error('Startup error:', err);
        dialog.showErrorBox('Startup Error', 
            'Failed to start Organizer.\n\n' + err.message);
        app.quit();
    }
});

app.on('window-all-closed', () => {
    stopBackend();
    app.quit();
});

app.on('before-quit', () => {
    stopBackend();
});

app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
        createWindow();
    }
});

// Export port for preload script
module.exports = { getBackendPort: () => backendPort };
