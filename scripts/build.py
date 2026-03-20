"""
Build script for creating the portable Windows distribution.
Run from the project root: python scripts/build.py
"""

import subprocess
import shutil
import sys
from pathlib import Path


def main():
    project_root = Path(__file__).parent.parent
    
    print("=" * 60)
    print("Organizer Build Script")
    print("=" * 60)
    
    # Step 1: Build the Python backend with PyInstaller
    print("\n[1/3] Building Python backend with PyInstaller...")
    backend_spec = project_root / "backend" / "build.spec"
    
    if not backend_spec.exists():
        print(f"ERROR: {backend_spec} not found!")
        sys.exit(1)
    
    result = subprocess.run(
        [sys.executable, "-m", "PyInstaller", str(backend_spec), "--noconfirm"],
        cwd=project_root,
    )
    
    if result.returncode != 0:
        print("ERROR: PyInstaller build failed!")
        sys.exit(1)
    
    print("Backend build complete.")
    
    # Step 2: Build the Electron frontend
    print("\n[2/3] Building Electron frontend...")
    frontend_dir = project_root / "frontend"
    
    result = subprocess.run(
        ["npm", "run", "build"],
        cwd=frontend_dir,
        shell=True,  # Needed on Windows for npm
    )
    
    if result.returncode != 0:
        print("ERROR: Electron build failed!")
        sys.exit(1)
    
    print("Frontend build complete.")
    
    # Step 3: Copy backend into frontend distribution
    print("\n[3/3] Bundling backend into Electron app...")
    
    backend_dist = project_root / "dist" / "backend"
    frontend_dist = project_root / "frontend" / "dist"
    
    # Find the win-unpacked folder
    win_unpacked = None
    for item in frontend_dist.iterdir():
        if "win" in item.name.lower() and item.is_dir():
            win_unpacked = item
            break
    
    if not win_unpacked:
        print("WARNING: Could not find Windows build folder in frontend/dist/")
        print("You may need to manually copy the backend folder.")
    else:
        resources_dir = win_unpacked / "resources" / "backend"
        if resources_dir.exists():
            shutil.rmtree(resources_dir)
        shutil.copytree(backend_dist, resources_dir)
        print(f"Backend copied to {resources_dir}")
    
    print("\n" + "=" * 60)
    print("Build complete!")
    print("=" * 60)
    print(f"\nBackend: {backend_dist}")
    print(f"Frontend: {frontend_dist}")
    
    if win_unpacked:
        print(f"\nPortable app: {win_unpacked}")


if __name__ == "__main__":
    main()
