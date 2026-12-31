"""BootFN brand constants and config path helpers.

The application used to be called Pardus Boot Analyzer and stored its data
under ``~/.config/pardus-boot-analyzer`` (and, even earlier, custom profiles
under ``~/.config/boot-manager-profiles``).  These helpers keep the new
BootFN paths centralized and provide a non-destructive migration from the
legacy locations.
"""
import os
import shutil

APP_NAME = "BootFN"
APP_ID = "bootfn-gui"
TAGLINE = "Boot Faster Now"
WEBSITE = "https://bootfn.ihakkiergin.com"
REPO_URL = "https://github.com/06ergin06/bootfn-gui"

CONFIG_DIR_NAME = "bootfn-gui"
LEGACY_CONFIG_DIR_NAMES = ("pardus-boot-analyzer",)
LEGACY_PROFILE_DIR_NAMES = ("boot-manager-profiles",)


def _config_base():
    return os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")


def config_dir():
    return os.path.join(_config_base(), CONFIG_DIR_NAME)


def config_path(*parts):
    return os.path.join(config_dir(), *parts)


def legacy_config_dirs():
    base = _config_base()
    return [os.path.join(base, name) for name in LEGACY_CONFIG_DIR_NAMES]


def legacy_profile_dirs():
    base = _config_base()
    return [os.path.join(base, name) for name in LEGACY_PROFILE_DIR_NAMES]


def _copy_file_missing(src, dst):
    if os.path.exists(dst):
        return None
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    return dst


def _copy_tree_missing(src_dir, dst_dir):
    copied = []
    for root, _dirs, files in os.walk(src_dir):
        rel = os.path.relpath(root, src_dir)
        target_root = dst_dir if rel == "." else os.path.join(dst_dir, rel)
        for name in files:
            src = os.path.join(root, name)
            dst = os.path.join(target_root, name)
            result = _copy_file_missing(src, dst)
            if result:
                copied.append(result)
    return copied


def migrate_legacy_config():
    """Copy legacy Pardus config into the BootFN config dir.

    Nothing is ever overwritten or deleted: existing files in the new
    location always win and the old files stay in place.  The operation is
    idempotent.  Returns the list of newly copied destination paths.
    """
    copied = []
    try:
        new_dir = config_dir()
        for old_dir in legacy_config_dirs():
            if not os.path.isdir(old_dir):
                continue
            for entry in os.listdir(old_dir):
                src = os.path.join(old_dir, entry)
                dst = os.path.join(new_dir, entry)
                if os.path.isdir(src):
                    copied.extend(_copy_tree_missing(src, dst))
                elif os.path.isfile(src):
                    result = _copy_file_missing(src, dst)
                    if result:
                        copied.append(result)
        target_profiles = os.path.join(new_dir, "profiles")
        for old_profiles in legacy_profile_dirs():
            if not os.path.isdir(old_profiles):
                continue
            for name in os.listdir(old_profiles):
                src = os.path.join(old_profiles, name)
                if not os.path.isfile(src):
                    continue
                result = _copy_file_missing(src, os.path.join(target_profiles, name))
                if result:
                    copied.append(result)
    except Exception:
        pass
    return copied
