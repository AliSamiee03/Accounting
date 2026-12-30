#!/usr/bin/env bash
# Build a self-contained Debian package for Linux Mint / Ubuntu.
#
# The PySide6 runtime, Qt libraries, and Python interpreter are bundled by
# PyInstaller, so the resulting .deb does not need the project's virtualenv.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-$ROOT/.venv/bin/python}"
PYINSTALLER="${PYINSTALLER:-$ROOT/.venv/bin/pyinstaller}"
VERSION="$(tr -d '[:space:]' < "$ROOT/VERSION")"
ARCH="$(dpkg --print-architecture)"
PACKAGE_NAME="personal-finance"
DIST_DIR="$ROOT/dist"
BUILD_DIR="$ROOT/build"
STAGE_DIR="$BUILD_DIR/deb/${PACKAGE_NAME}_${VERSION}_${ARCH}"
DEB_PATH="$DIST_DIR/${PACKAGE_NAME}_${VERSION}_${ARCH}.deb"

if [[ ! -x "$PYINSTALLER" ]]; then
    echo "PyInstaller is missing. Install it as a build tool with:" >&2
    echo "  $PYTHON -m pip install pyinstaller" >&2
    exit 1
fi

echo "==> Building the standalone application with PyInstaller"
rm -rf "$DIST_DIR/personal-finance"
mkdir -p "$BUILD_DIR/pyinstaller"
"$PYINSTALLER" \
    --noconfirm \
    --clean \
    --windowed \
    --name personal-finance \
    --paths "$ROOT" \
    --add-data "$ROOT/app-icon.png:." \
    --add-data "$ROOT/VERSION:." \
    --distpath "$DIST_DIR" \
    --workpath "$BUILD_DIR/pyinstaller" \
    --specpath "$BUILD_DIR/pyinstaller" \
    "$ROOT/main.py"

echo "==> Assembling the Debian package"
rm -rf "$STAGE_DIR"
mkdir -p \
    "$STAGE_DIR/DEBIAN" \
    "$STAGE_DIR/opt/personal-finance" \
    "$STAGE_DIR/usr/bin" \
    "$STAGE_DIR/usr/share/applications" \
    "$STAGE_DIR/usr/share/doc/$PACKAGE_NAME"
cp -a "$DIST_DIR/personal-finance/." "$STAGE_DIR/opt/personal-finance/"
chmod 755 "$STAGE_DIR/opt/personal-finance/personal-finance"
ln -s "/opt/personal-finance/personal-finance" \
    "$STAGE_DIR/usr/bin/personal-finance"
install -m 644 packaging/personal-finance.desktop \
    "$STAGE_DIR/usr/share/applications/personal-finance.desktop"
for size in 64 128 256 512; do
    install -Dm644 "packaging/icons/personal-finance-${size}.png" \
        "$STAGE_DIR/usr/share/icons/hicolor/${size}x${size}/apps/personal-finance.png"
done
install -m 644 README.md "$STAGE_DIR/usr/share/doc/$PACKAGE_NAME/README.md"

INSTALLED_SIZE="$(du -sk "$STAGE_DIR" | cut -f1)"
cat > "$STAGE_DIR/DEBIAN/control" <<EOF
Package: $PACKAGE_NAME
Version: $VERSION
Section: office
Priority: optional
Architecture: $ARCH
Installed-Size: $INSTALLED_SIZE
Maintainer: Personal Finance Tracker <local@localhost>
Depends: libc6 (>= 2.38), libstdc++6 (>= 14), libgl1, libegl1, libglx0, libglib2.0-0t64 | libglib2.0-0, libfontconfig1, libfreetype6, libx11-6, libx11-xcb1, libxcb1, libxcb-cursor0, libxcb-glx0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-randr0, libxcb-render0, libxcb-render-util0, libxcb-shape0, libxcb-shm0, libxcb-sync1, libxcb-xfixes0, libxcb-xinerama0, libxkbcommon0, libxkbcommon-x11-0, libdbus-1-3, fonts-noto-core
Description: Offline Persian personal finance tracker
 A simple, completely offline desktop application for recording income and
 expenses in Toman. It provides a Persian right-to-left interface with Jalali
 dates, monthly budgets, and light and dark themes. Data is stored locally in
 a SQLite database under the user's home directory.
EOF

cat > "$STAGE_DIR/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t /usr/share/icons/hicolor || true
fi
exit 0
EOF

cat > "$STAGE_DIR/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t /usr/share/icons/hicolor || true
fi
exit 0
EOF

chmod 755 "$STAGE_DIR/DEBIAN/postinst" "$STAGE_DIR/DEBIAN/postrm"

mkdir -p "$DIST_DIR"
rm -f "$DEB_PATH"
dpkg-deb --build --root-owner-group "$STAGE_DIR" "$DEB_PATH"
rm -rf "$DIST_DIR/personal-finance"

echo
echo "Package built successfully:"
echo "  $DEB_PATH"
echo
echo "Install it with:"
echo "  sudo apt install \"$DEB_PATH\""
