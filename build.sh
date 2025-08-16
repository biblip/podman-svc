#!/bin/bash

# Name of the entry Python script
SCRIPT_NAME="podman-svc.py"

# Output directory
DIST_DIR="dist"

# Clean old build
rm -rf build/ $DIST_DIR/ __pycache__/

# Run one time only:
#pyi-makespec podman-svc.py --onefile --additional-hooks-dir=.


# Build with PyInstaller
#pyinstaller --additional-hooks-dir=. --onefile "$SCRIPT_NAME" --paths "$LIB_PATH" --distpath "$DIST_DIR"


#pyinstaller podman-svc.spec --distpath "$DIST_DIR"
#python -m nuitka --standalone podman-svc.py
#python -m nuitka --windows-uac-admin --windows-company-name="Shellaia" --windows-product-name="PodmanSvc" --standalone podman-svc.py

python -m nuitka podman-svc.py \
  --standalone \
  --windows-uac-admin \
  --windows-company-name="Shellaia" \
  --windows-product-name="PodmanSvc" \
  --windows-product-version="1.0.0" \
  --windows-file-version="1.0.0.0"