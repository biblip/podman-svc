#!/usr/bin/env bash
set -e  # exit on error

# 1. Remove old venv if it exists
if [ -d ".venv" ]; then
  echo "Removing old .venv directory..."
  rm -rf .venv
fi

# 2. Create a new venv
echo "Creating new virtual environment in .venv..."
python3 -m venv .venv

# 3. Activate it
echo "Activating virtual environment..."
source .venv/bin/activate

# 4. Upgrade pip (good practice)
pip install --upgrade pip

# 5. Install requirements if the file exists
if [ -f "requirements.txt" ]; then
  echo "Installing dependencies from requirements.txt..."
  pip install -r requirements.txt
else
  echo "No requirements.txt found, skipping dependency install."
fi

echo "✅ .venv recreated successfully!"
