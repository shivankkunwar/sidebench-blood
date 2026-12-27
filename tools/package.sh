#!/bin/bash
# Pack a release build for this system: tools/package.sh. The files land in dist/.
#   Windows: a zip with the program (nothing to install)
#   macOS:   Sidebench.app in a .dmg, signed for this machine only (not with an Apple account)
#   Linux:   a .deb, and a .tar.gz that runs from any folder
set -euo pipefail
cd "$(dirname "$0")/.."
v=$(sed -n 's/^    version: "\(.*\)"/\1/p' app/package.blood)
rm -rf dist/work && mkdir -p dist/work
arch=$(uname -m)

case "$(uname -s)" in
MINGW*|MSYS*)
    cp build/sidebench.exe dist/work/Sidebench.exe
    cp THIRD_PARTY.md dist/work/
    (cd dist/work && powershell -NoProfile -Command "Compress-Archive -Force -Path * -DestinationPath ../Sidebench_${v}_windows_x64.zip")
    ;;
Darwin)
    app=dist/work/Sidebench.app/Contents
    mkdir -p $app/MacOS $app/Resources
    cp build/sidebench $app/MacOS/Sidebench
    cp app/native/icon.icns $app/Resources/
    cp THIRD_PARTY.md $app/Resources/
    cat > $app/Info.plist <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Sidebench</string>
<key>CFBundleIdentifier</key><string>dev.sidebench.desktop</string>
<key>CFBundleExecutable</key><string>Sidebench</string>
<key>CFBundleIconFile</key><string>icon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>$v</string>
<key>CFBundleVersion</key><string>$v</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
P
    codesign --force --sign - dist/work/Sidebench.app
    ln -s /Applications dist/work/Applications
    hdiutil create -quiet -ov -volname Sidebench -srcfolder dist/work -format UDZO "dist/Sidebench_${v}_macos_${arch}.dmg"
    ;;
Linux)
    lib=$(ldd build/sidebench | sed -n 's/.*libwgpu_native.so => \([^ ]*\).*/\1/p')
    [ -f "$lib" ] || { echo "libwgpu_native.so not found"; exit 1; }
    dir=dist/work/sidebench && mkdir -p $dir
    cp build/sidebench "$lib" app/native/icon.png THIRD_PARTY.md $dir/
    strip --strip-unneeded $dir/libwgpu_native.so
    patchelf --set-rpath '$ORIGIN' $dir/sidebench
    tar czf "dist/sidebench_${v}_linux_${arch}.tar.gz" -C dist/work sidebench

    deb=dist/work/deb
    mkdir -p $deb/DEBIAN $deb/usr/lib $deb/usr/bin $deb/usr/share/applications $deb/usr/share/icons/hicolor/512x512/apps
    cp -r $dir $deb/usr/lib/sidebench
    ln -s ../lib/sidebench/sidebench $deb/usr/bin/sidebench
    mv $deb/usr/lib/sidebench/icon.png $deb/usr/share/icons/hicolor/512x512/apps/sidebench.png
    printf '[Desktop Entry]\nType=Application\nName=Sidebench\nComment=Terminals for CLI agents and git review\nExec=sidebench %%f\nIcon=sidebench\nCategories=Development;\n' > $deb/usr/share/applications/sidebench.desktop
    cat > $deb/DEBIAN/control <<P
Package: sidebench
Version: $v
Architecture: $(dpkg --print-architecture)
Maintainer: Sidebench <noreply@github.com>
Depends: libc6, libwayland-client0, libxkbcommon0, libxcb1, libxcb-randr0, libharfbuzz0b, libfontconfig1, libfreetype6, libvulkan1, git
Section: devel
Priority: optional
Description: Terminals for CLI agents and git review in one small program
P
    dpkg-deb --root-owner-group --build $deb "dist/sidebench_${v}_$(dpkg --print-architecture).deb" >/dev/null
    ;;
esac
rm -rf dist/work
ls -l dist
