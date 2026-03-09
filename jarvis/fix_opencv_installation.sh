#!/bin/bash
echo "========================================"
echo "Fixing OpenCV Installation for Face Recognition"
echo "========================================"
echo ""
echo "This script will:"
echo "1. Uninstall conflicting opencv packages"
echo "2. Install opencv-contrib-python (includes face recognition)"
echo ""
read -p "Press Enter to continue..."

echo ""
echo "Step 1: Uninstalling conflicting packages..."
pip uninstall opencv-python opencv-contrib-python -y

echo ""
echo "Step 2: Installing opencv-contrib-python..."
pip install opencv-contrib-python==4.6.0.66

echo ""
echo "========================================"
echo "Installation complete!"
echo "========================================"
echo ""
echo "Please restart Jarvis to test face authentication."


