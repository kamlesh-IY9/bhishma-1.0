#!/bin/bash

# Get the directory where the script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
cd "$SCRIPT_DIR"

# Check if python3 is available
if command -v python3 &> /dev/null; then
    PYTHON_CMD=python3
elif command -v python &> /dev/null; then
    PYTHON_CMD=python
else
    echo "Python 3 is not installed or not in PATH."
    exit 1
fi

# Check if pip is installed
if ! $PYTHON_CMD -m pip --version &> /dev/null; then
    echo "pip is not installed. Please install pip first."
    exit 1
fi

# Install requirements if not already present (optional check)
echo "Ensuring dependencies are installed..."
$PYTHON_CMD -m pip install -r requirements.txt

# Run the application
echo "Starting AI Course Generation System..."
$PYTHON_CMD -m streamlit run app.py
