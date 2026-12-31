"""BootFN brand constants and config path helpers.

The application used to be called Pardus Boot Analyzer and always stored its
data under ``~/.config/pardus-boot-analyzer`` (and, even earlier, custom
profiles under ``~/.config/boot-manager-profiles``).  These helpers keep the
new BootFN paths centralized and provide a non-destructive migration from the
legacy locations.
"""
import json
import logging
import os
import shutil
import tempfile

logger = logging.getLogger(__name__)

APP_NAME = "BootFN"
APP_ID = "bootfn-gui"
TAGLINE = "Boot Faster Now"
WEBSITE = "https://bootfn.ihakkiergin.com"
REPO_URL = "https://github.com/06ergin06/bootfn-gui"

CONFIG_DIR_NAME = "bootfn-gui"
LEGACY_CONFIG_DIR_NAME = "pardus-boot-analyzer"
LEGACY_PROFILE_DIR_NAME = "boot-manager-profiles"


def _xdg_config_home():
    value = os.environ.get("XDG_CONFIG_HOME")
    if value and os.path.isabs(value):
        return value
    return None


def _config_base():
    return _xdg_config_home() or os.path.expanduser("~/.config")


def config_dir():
    return os.path.join(_config_base(), CONFIG_DIR_NAME)


def config_path(*parts):
    return os.path.join(config_dir(), *parts)


def config_file():
    return config_path("config.json")


def load_config():
    path = config_file()
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def update_config(**values):
    """Merge values into config.json atomically, preserving other keys."""
    data = load_config()
    data.update(values)
    directory = config_dir()
    os.makedirs(directory, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, config_file())
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise
    return data


def should_show_tutorial():
    """Show the tutorial until the user explicitly disables it."""
    return load_config().get("show_tutorial", True) is not False


def _legacy_bases():
    """Bases where old versions could have stored data.

    Old versions ignored XDG_CONFIG_HOME and always used ~/.config, so that
    location must always be checked first.  If the user has an absolute
    XDG_CONFIG_HOME elsewhere, its legacy directory is checked as a fallback.
    """
    bases = [os.path.expanduser("~/.config")]
    xdg = _xdg_config_home()
    if xdg and os.path.normpath(xdg) != os.path.normpath(bases[0]):
        bases.append(xdg)
    return bases


def legacy_config_dirs():
    return [os.path.join(base, LEGACY_CONFIG_DIR_NAME) for base in _legacy_bases()]


def legacy_profile_dirs():
    return [os.path.join(base, LEGACY_PROFILE_DIR_NAME) for base in _legacy_bases()]


def _copy_file_missing(src, dst):
    """Atomically copy src to dst only when dst does not exist.

    Returns the destination path when a copy was made, otherwise None.
    Partial data never becomes visible under the final name.
    """
    if os.path.lexists(dst):
        return None
    directory = os.path.dirname(dst)
    os.makedirs(directory, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_migrate_", dir=directory)
    os.close(fd)
    try:
        shutil.copy2(src, tmp_path)
        try:
            os.link(tmp_path, dst)
        except FileExistsError:
            return None
        except OSError:
            # Filesystem without hardlink support: atomically reserve the
            # destination with O_EXCL, then replace our own placeholder.
            try:
                fd_dst = os.open(dst, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                return None
            os.close(fd_dst)
            os.replace(tmp_path, dst)
            return dst
        return dst
    finally:
        try:
            if os.path.lexists(tmp_path):
                os.unlink(tmp_path)
        except OSError:
            pass


def _copy_tree_missing(src_dir, dst_dir):
    copied = []

    def _on_walk_error(error):
        logger.warning("Could not read legacy directory %s: %s", src_dir, error)

    for root, _dirs, files in os.walk(src_dir, onerror=_on_walk_error):
        rel = os.path.relpath(root, src_dir)
        target_root = dst_dir if rel == "." else os.path.join(dst_dir, rel)
        for name in files:
            src = os.path.join(root, name)
            dst = os.path.join(target_root, name)
            try:
                result = _copy_file_missing(src, dst)
            except OSError as error:
                logger.warning("Could not migrate %s: %s", src, error)
                continue
            if result:
                copied.append(result)
    return copied


def migrate_legacy_config():
    """Copy legacy Pardus config into the BootFN config dir.

    Nothing is ever overwritten or deleted: existing files in the new
    location always win and the old files stay in place.  Errors on one file
    do not stop the rest of the migration.  The operation is idempotent.
    Returns the list of newly copied destination paths.
    """
    copied = []
    new_dir = config_dir()

    for old_dir in legacy_config_dirs():
        if not os.path.isdir(old_dir):
            continue
        try:
            entries = sorted(os.listdir(old_dir))
        except OSError as error:
            logger.warning("Could not list legacy directory %s: %s", old_dir, error)
            continue
        for entry in entries:
            src = os.path.join(old_dir, entry)
            dst = os.path.join(new_dir, entry)
            try:
                if os.path.isdir(src):
                    copied.extend(_copy_tree_missing(src, dst))
                elif os.path.isfile(src):
                    result = _copy_file_missing(src, dst)
                    if result:
                        copied.append(result)
            except OSError as error:
                logger.warning("Could not migrate %s: %s", src, error)
                continue

    target_profiles = os.path.join(new_dir, "profiles")
    for old_profiles in legacy_profile_dirs():
        if not os.path.isdir(old_profiles):
            continue
        try:
            names = sorted(os.listdir(old_profiles))
        except OSError as error:
            logger.warning("Could not list legacy profiles %s: %s", old_profiles, error)
            continue
        for name in names:
            src = os.path.join(old_profiles, name)
            if not os.path.isfile(src):
                continue
            try:
                result = _copy_file_missing(src, os.path.join(target_profiles, name))
            except OSError as error:
                logger.warning("Could not migrate %s: %s", src, error)
                continue
            if result:
                copied.append(result)
    return copied
