#!/bin/bash

# Build script to create ScreenCal DMG with embedded API keys
# Usage: ./build_dmg.sh ScreenCal_1
# Requires: HF_API_TOKEN and optionally apiKey environment variables to be set

set -e  # Exit on error

# Check for DMG name argument
if [ -z "$1" ]; then
    echo "Error: DMG name required"
    echo "Usage: ./build_dmg.sh ScreenCal_1"
    exit 1
fi

DMG_NAME="$1"
APP_NAME="ScreenCal"
BUILD_DIR="build"
DIST_DIR="dist"
TEMP_DMG_DIR="dmg_temp"

# Check for Hugging Face token (required for Qwen, which is the default)
if [ -z "$HF_API_TOKEN" ] && [ -z "$HUGGINGFACE_API_TOKEN" ]; then
    echo "Error: HF_API_TOKEN or HUGGINGFACE_API_TOKEN environment variable not set"
    echo "Please set it with: export HF_API_TOKEN=your_hf_token_here"
    exit 1
fi

# Use HF_API_TOKEN if available, otherwise HUGGINGFACE_API_TOKEN
HF_TOKEN="${HF_API_TOKEN:-$HUGGINGFACE_API_TOKEN}"

echo "Building $APP_NAME.app with embedded tokens..."
echo "DMG will be named: ${DMG_NAME}.dmg"
echo "Using Hugging Face token: ${HF_TOKEN:0:10}..." # Show first 10 chars for verification

# Clean previous builds
echo "Cleaning previous builds..."

# Remove build directory (critical - must be clean)
if [ -d "$BUILD_DIR" ]; then
    rm -rf "$BUILD_DIR" || {
        echo "Error: Could not remove $BUILD_DIR"
        echo "The directory may be in use. Please close any processes and try again."
        exit 1
    }
fi

# Remove dist directory (critical - must be clean for new build)
if [ -d "$DIST_DIR" ]; then
    # Remove .app bundles first with xattr clearing (macOS extended attributes)
    find "$DIST_DIR" -name "*.app" -type d -print0 | while IFS= read -r -d '' app; do
        # Clear extended attributes first (ignore errors if xattr not available)
        xattr -cr "$app" 2>/dev/null || true
        # Remove the app bundle (fail if this doesn't work)
        rm -rf "$app" || {
            echo "Error: Could not remove $app"
            echo "The app may be in use. Please close it and try again."
            exit 1
        }
    done
    # Then remove the rest of the directory
    rm -rf "$DIST_DIR" || {
        echo "Error: Could not remove $DIST_DIR"
        echo "Some files may be locked. Please check and try again."
        exit 1
    }
fi

# Remove temp DMG directory (non-critical - okay if it fails)
[ -d "$TEMP_DMG_DIR" ] && rm -rf "$TEMP_DMG_DIR" 2>/dev/null || true

# Remove old DMG file (non-critical - okay if it fails)
[ -f "${DMG_NAME}.dmg" ] && rm -f "${DMG_NAME}.dmg" 2>/dev/null || true

# Build the app bundle
echo "Building app bundle with py2app..."
python3 setup.py py2app

# Check if app was created
APP_BUNDLE="$DIST_DIR/app.app"
if [ ! -d "$APP_BUNDLE" ]; then
    echo "Error: App bundle not found at $APP_BUNDLE"
    exit 1
fi

# Copy tokens into app bundle Resources
RESOURCES_DIR="$APP_BUNDLE/Contents/Resources"
echo "Embedding tokens into app bundle..."

# Embed Hugging Face token (required for Qwen, the default)
echo "$HF_TOKEN" > "$RESOURCES_DIR/HF_TOKEN"
chmod 600 "$RESOURCES_DIR/HF_TOKEN"
echo "Hugging Face token embedded successfully"

# Embed OpenAI API key if provided (optional fallback)
if [ -n "$apiKey" ]; then
    echo "$apiKey" > "$RESOURCES_DIR/apiKey"
    chmod 600 "$RESOURCES_DIR/apiKey"
    echo "OpenAI API key embedded successfully (fallback)"
else
    echo "No OpenAI API key provided (will use Qwen only)"
fi

# Create DMG
echo "Creating user-friendly DMG..."

# Create temporary directory for DMG contents
mkdir -p "$TEMP_DMG_DIR"

# Copy app and rename it properly
cp -R "$APP_BUNDLE" "$TEMP_DMG_DIR/${APP_NAME}.app"

# Create Applications folder alias
ln -s /Applications "$TEMP_DMG_DIR/Applications"

# Create a simple README with installation instructions
cat > "$TEMP_DMG_DIR/README.txt" << 'EOF'
Welcome to ScreenCal!

INSTALLATION:
1. Drag "ScreenCal.app" to the "Applications" folder
2. Open Applications and launch ScreenCal
3. The app will appear in your menu bar (top right)

FIRST TIME SETUP:
- You may be asked for screen recording permission
- Click "Open System Settings" and enable Screen Recording
- Return to ScreenCal and it will work!

USAGE:
- Click the ScreenCal icon in your menu bar
- Select "Capture" to extract calendar events from screenshots
- Events will be added to your calendar automatically

Enjoy!
EOF

# Create DMG with better settings
DMG_FILE="${DMG_NAME}.dmg"
hdiutil create -volname "$APP_NAME" -srcfolder "$TEMP_DMG_DIR" -ov -format UDZO "$DMG_FILE"

# Clean up temporary directory
rm -rf "$TEMP_DMG_DIR"

echo ""
echo "✓ Build complete!"
echo "  DMG file: $DMG_FILE"
echo ""
echo "Your friends can now:"
echo "  1. Double-click $DMG_FILE to open it"
echo "  2. Drag ScreenCal.app to Applications folder"
echo "  3. Launch ScreenCal from Applications"
echo ""
echo "Ready to distribute!"

