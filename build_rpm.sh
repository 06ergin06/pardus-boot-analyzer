#!/bin/bash
# RPM Packaging Script for BootFN
set -euo pipefail

case "$0" in
    */*) cd "${0%/*}" ;;
esac

PKG_NAME="bootfn-gui"
SPEC="packaging/rpm/${PKG_NAME}.spec"

if ! command -v rpmbuild >/dev/null 2>&1; then
    echo "rpmbuild is required (e.g. 'dnf install rpm-build' or 'apt install rpm')." >&2
    exit 1
fi
for tool in desktop-file-validate appstreamcli; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "$tool is required for the RPM %check step (desktop-file-utils / appstream)." >&2
        exit 1
    fi
done

PKG_VERSION="$(tr -d '[:space:]' < VERSION)"
SPEC_VERSION="$(awk '/^Version:/ {print $2; exit}' "$SPEC" | tr -d '[:space:]')"
if [ "$SPEC_VERSION" != "$PKG_VERSION" ]; then
    echo "Version mismatch: VERSION=$PKG_VERSION spec=$SPEC_VERSION" >&2
    exit 1
fi

TOP_DIR="$(mktemp -d)"
trap 'rm -rf "$TOP_DIR"' EXIT
mkdir -p "$TOP_DIR/BUILD" "$TOP_DIR/BUILDROOT" "$TOP_DIR/RPMS" "$TOP_DIR/SOURCES" "$TOP_DIR/SPECS" "$TOP_DIR/SRPMS"

TARBALL="$TOP_DIR/SOURCES/${PKG_NAME}-${PKG_VERSION}.tar.gz"
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git ls-files -co --exclude-standard -z | \
        tar --null -T - --transform="s,^,${PKG_NAME}-${PKG_VERSION}/," -czf "$TARBALL"
else
    tar --exclude=.git --exclude='*.deb' --exclude='*.rpm' --exclude='*.AppImage' \
        --exclude='__pycache__' --exclude='*.pyc' --exclude='REBRAND_PLAN.md' \
        --exclude='PROJECT_PLAN.md' --exclude='project_notes.md' --exclude='scratch' \
        --exclude='boot*.txt' --exclude='gemini-svg.svg' \
        --exclude='AppDir' --exclude='build_pkg' \
        --transform="s,^,${PKG_NAME}-${PKG_VERSION}/," -czf "$TARBALL" .
fi

# BuildRequires are kept in the spec for Fedora/COPR/openSUSE builds.  Use
# --nodeps so the script also works on systems where rpmbuild's own database
# does not know packages installed by the distribution package manager
# (e.g. Debian/Ubuntu's rpm package).
if ! rpmbuild --nodeps --define "_topdir $TOP_DIR" -bb "$SPEC" > "$TOP_DIR/rpmbuild.log" 2>&1; then
    tail -80 "$TOP_DIR/rpmbuild.log" >&2
    exit 1
fi
tail -10 "$TOP_DIR/rpmbuild.log"

mapfile -t RPM_FILES < <(find "$TOP_DIR/RPMS" -name '*.rpm' -print)
if [ "${#RPM_FILES[@]}" -eq 0 ]; then
    echo "rpmbuild did not produce any RPM package." >&2
    exit 1
fi
for rpm_file in "${RPM_FILES[@]}"; do
    cp -v "$rpm_file" .
done

echo "===================================================="
echo "RPM package successfully built:"
ls -1 "${PKG_NAME}-${PKG_VERSION}"*.rpm
echo ""
echo "You can install it with:"
echo "   sudo dnf install ./${PKG_NAME}-${PKG_VERSION}*.rpm"
echo "   sudo rpm -Uvh ./${PKG_NAME}-${PKG_VERSION}*.rpm"
echo "===================================================="
