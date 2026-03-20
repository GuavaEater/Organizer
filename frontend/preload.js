/**
 * Preload script for Electron.
 * Exposes a secure API to the renderer process.
 */

const { contextBridge, ipcRenderer } = require('electron');
const fs = require('fs');
const path = require('path');
const os = require('os');

/**
 * Read the backend port from the port file.
 */
function getBackendPort() {
    const portFile = path.join(os.tmpdir(), 'organizer_port.txt');
    try {
        if (fs.existsSync(portFile)) {
            return parseInt(fs.readFileSync(portFile, 'utf8').trim(), 10);
        }
    } catch (e) {
        console.error('Could not read port file:', e);
    }
    return null;
}

// Expose APIs to renderer
contextBridge.exposeInMainWorld('electronAPI', {
    getBackendPort: () => getBackendPort(),
    
    // Platform info
    platform: process.platform,
    
    // Version info
    versions: {
        node: process.versions.node,
        electron: process.versions.electron,
        chrome: process.versions.chrome,
    },
});
