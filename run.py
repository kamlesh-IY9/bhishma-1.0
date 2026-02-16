#!/usr/bin/env python3
"""
Main entry point for the Course Generation System
Run with: streamlit run app.py
Or use: python run.py
"""
import subprocess
import sys

if __name__ == "__main__":
    # Run streamlit app
    subprocess.run([sys.executable, "-m", "streamlit", "run", "app.py"])

