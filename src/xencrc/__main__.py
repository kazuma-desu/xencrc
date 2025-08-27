"""Main entry point for XenCRC CLI application."""

import atexit
import logging
import os
import signal
import sys
from pathlib import Path
from typing import Any
from typing import Callable
from typing import Dict
from typing import NoReturn

from .utils.exceptions import ConfigurationError
from .utils.exceptions import OperationCancelledError
from .utils.exceptions import XenCRCError

# Global state for cleanup tracking
_cleanup_handlers = []
_temp_files = set()
_interrupted = False


def register_cleanup_handler(handler):
    """Register a cleanup handler to be called on exit."""
    _cleanup_handlers.append(handler)


def register_temp_file(filepath: Path):
    """Register a temporary file for cleanup on exit."""
    _temp_files.add(filepath)


def unregister_temp_file(filepath: Path):
    """Unregister a temporary file (when operation completes successfully)."""
    _temp_files.discard(filepath)


def cleanup_temp_files():
    """Clean up any registered temporary files."""
    for temp_file in _temp_files.copy():
        try:
            if temp_file.exists():
                temp_file.unlink()
                logging.debug(f"Cleaned up temporary file: {temp_file}")
        except Exception as e:
            logging.warning(f"Failed to clean up temporary file {temp_file}: {e}")
        finally:
            _temp_files.discard(temp_file)


def cleanup_handlers():
    """Execute all registered cleanup handlers."""
    for handler in _cleanup_handlers:
        try:
            handler()
        except Exception as e:
            logging.warning(f"Cleanup handler failed: {e}")


def signal_handler(signum, frame):
    """Handle interrupt signals gracefully."""
    global _interrupted
    _interrupted = True

    signal_names = {
        signal.SIGINT: "SIGINT (Ctrl+C)",
        signal.SIGTERM: "SIGTERM",
    }
    signal_name = signal_names.get(signum, f"Signal {signum}")

    print(f"\n{signal_name} received. Cleaning up...", file=sys.stderr)

    # Perform cleanup
    cleanup_temp_files()
    cleanup_handlers()

    print("Cleanup completed. Exiting.", file=sys.stderr)
    sys.exit(130)  # Standard exit code for SIGINT


def setup_signal_handlers():
    """Set up signal handlers for graceful shutdown."""
    # Handle Ctrl+C and termination signals
    signal.signal(signal.SIGINT, signal_handler)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, signal_handler)


def setup_logging():
    """Set up logging configuration."""
    log_level = os.environ.get("XENCRC_LOG_LEVEL", "WARNING").upper()
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    # Configure logging to stderr to avoid interfering with CLI output
    logging.basicConfig(
        level=getattr(logging, log_level, logging.WARNING),
        format=log_format,
        stream=sys.stderr,
    )

    # Reduce noise from third-party libraries
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)


# --- Configuration helpers -------------------------------------------------


def _to_bool(value: str) -> bool:
    """Convert common truthy/falsey strings to boolean.

    Accepted truthy values: "true", "1", "yes" (case-insensitive).
    """
    return value.lower() in ("true", "1", "yes")


# Mappings for environment variables to configuration keys and converters
_ENV_MAPPINGS: Dict[str, tuple[str, Callable[[str], Any]]] = {
    "XENCRC_CHUNK_SIZE": ("chunk_size", int),
    "XENCRC_MAX_PARALLEL": ("max_parallel_files", int),
    "XENCRC_CRC_FORMAT": ("default_crc_format", str),
    "XENCRC_POSITION": ("default_position", str),
    "XENCRC_USE_COLORS": ("use_colors", _to_bool),
    "XENCRC_SHOW_PROGRESS": ("show_progress", _to_bool),
    "XENCRC_FOLLOW_SYMLINKS": ("follow_symlinks", _to_bool),
    "XENCRC_MAX_FILE_SIZE": ("max_file_size", lambda x: int(x) if x else None),
    "XENCRC_UNSAFE_PATTERNS": ("allow_unsafe_patterns", _to_bool),
    "XENCRC_BACKUP_ON_MODIFY": ("backup_on_modify", _to_bool),
}


# Mappings for config file keys to configuration keys and converters
_FILE_KEY_MAPPINGS: Dict[str, tuple[str, Callable[[str], Any]]] = {
    "chunk_size": ("chunk_size", int),
    "max_parallel_files": ("max_parallel_files", int),
    "default_crc_format": ("default_crc_format", str),
    "default_position": ("default_position", str),
    "use_colors": ("use_colors", _to_bool),
    "show_progress": ("show_progress", _to_bool),
    "follow_symlinks": ("follow_symlinks", _to_bool),
    "max_file_size": ("max_file_size", lambda x: int(x) if x else None),
    "allow_unsafe_patterns": ("allow_unsafe_patterns", _to_bool),
    "backup_on_modify": ("backup_on_modify", _to_bool),
}


def _load_from_environment(config: Dict[str, Any]) -> None:
    """Apply environment variable overrides to the config in-place."""
    for env_var, (config_key, converter) in _ENV_MAPPINGS.items():
        env_value = os.environ.get(env_var)
        if env_value is None:
            continue
        try:
            config[config_key] = converter(env_value)
        except (ValueError, TypeError) as e:
            raise ConfigurationError(
                f"Invalid value for {env_var}: {env_value}", str(e)
            ) from e


def _apply_config_file(path: Path, config: Dict[str, Any]) -> None:
    """Read a simple key=value config file and apply settings in-place.

    Lines beginning with '#' or blank lines are ignored. Quotes around values are
    stripped. Unknown keys are ignored to allow forward-compatibility.
    """
    if not path.exists():
        return
    try:
        with open(path, encoding="utf-8") as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip("\"'")
                if key not in _FILE_KEY_MAPPINGS:
                    continue
                config_key, converter = _FILE_KEY_MAPPINGS[key]
                try:
                    config[config_key] = converter(value)
                except (ValueError, TypeError) as e:
                    raise ConfigurationError(
                        f"Invalid value in {path}:{line_num} for {key}: {value}",
                        str(e),
                    ) from e
    except OSError as e:
        raise ConfigurationError(f"Cannot read config file {path}", str(e)) from e


def _validate_configuration(config: Dict[str, Any]) -> None:
    """Validate the final configuration values, raising on invalid entries."""
    if config["chunk_size"] <= 0:
        raise ConfigurationError("chunk_size must be positive")
    if config["max_parallel_files"] <= 0:
        raise ConfigurationError("max_parallel_files must be positive")
    if config["default_position"] not in ("before-ext", "end"):
        raise ConfigurationError("default_position must be 'before-ext' or 'end'")
    if config["max_file_size"] is not None and config["max_file_size"] <= 0:
        raise ConfigurationError("max_file_size must be positive or None")


def load_configuration() -> Dict[str, Any]:
    """
    Load application configuration from various sources.

    Configuration is loaded in the following order (later sources override earlier):
    1. Built-in defaults
    2. Environment variables (XENCRC_*)
    3. User config file (~/.xencrc.conf)
    4. Project config file (.xencrc.conf in current directory)

    Returns:
        Dictionary containing configuration values

    Raises:
        ConfigurationError: If configuration is invalid
    """
    config = {
        # Performance settings
        "chunk_size": 65536,
        "max_parallel_files": 4,
        # Default formatting
        "default_crc_format": "[{crc}]",
        "default_position": "before-ext",
        # UI preferences
        "use_colors": True,
        "show_progress": True,
        # File handling
        "follow_symlinks": False,
        "max_file_size": None,
        # Safety settings
        "allow_unsafe_patterns": False,
        "backup_on_modify": False,
    }

    # 1) Environment overrides
    _load_from_environment(config)

    # 2) Config files (user then project)
    _apply_config_file(Path.home() / ".xencrc.conf", config)
    _apply_config_file(Path.cwd() / ".xencrc.conf", config)

    # 3) Validation
    _validate_configuration(config)

    logging.debug(f"Loaded configuration: {config}")
    return config


def setup_cleanup():
    """Set up cleanup handlers for normal and abnormal exit."""
    # Register cleanup function to run on normal exit
    atexit.register(cleanup_temp_files)
    atexit.register(cleanup_handlers)


def main() -> NoReturn:
    """
    Main entry point for the XenCRC CLI application.

    This function sets up the application environment, loads configuration,
    handles signals for graceful shutdown, and manages cleanup operations
    to ensure no partial or corrupted files are left behind.
    """
    try:
        # Set up logging first
        setup_logging()
        logger = logging.getLogger(__name__)
        logger.debug("Starting XenCRC application")

        # Set up signal handlers for graceful shutdown
        setup_signal_handlers()

        # Set up cleanup handlers
        setup_cleanup()

        # Load configuration
        try:
            config = load_configuration()
            logger.debug("Configuration loaded successfully")
        except ConfigurationError as e:
            print(f"Configuration error: {e}", file=sys.stderr)
            if e.details:
                print(f"Details: {e.details}", file=sys.stderr)
            sys.exit(2)

        # Store configuration in environment for CLI commands to access
        # This is a simple way to pass config without major refactoring
        os.environ["_XENCRC_CONFIG_CHUNK_SIZE"] = str(config["chunk_size"])
        os.environ["_XENCRC_CONFIG_MAX_PARALLEL"] = str(config["max_parallel_files"])
        os.environ["_XENCRC_CONFIG_CRC_FORMAT"] = config["default_crc_format"]
        os.environ["_XENCRC_CONFIG_POSITION"] = config["default_position"]
        os.environ["_XENCRC_CONFIG_USE_COLORS"] = str(config["use_colors"]).lower()
        os.environ["_XENCRC_CONFIG_SHOW_PROGRESS"] = str(
            config["show_progress"]
        ).lower()
        os.environ["_XENCRC_CONFIG_FOLLOW_SYMLINKS"] = str(
            config["follow_symlinks"]
        ).lower()
        if config["max_file_size"] is not None:
            os.environ["_XENCRC_CONFIG_MAX_FILE_SIZE"] = str(config["max_file_size"])
        else:
            # Remove the key if it exists to handle None values
            os.environ.pop("_XENCRC_CONFIG_MAX_FILE_SIZE", None)
        os.environ["_XENCRC_CONFIG_UNSAFE_PATTERNS"] = str(
            config["allow_unsafe_patterns"]
        ).lower()
        os.environ["_XENCRC_CONFIG_BACKUP_ON_MODIFY"] = str(
            config["backup_on_modify"]
        ).lower()

        # Import CLI here to avoid circular imports and ensure proper initialization
        from xencrc.cli.main import cli

        logger.debug("Starting CLI")
        cli()

    except KeyboardInterrupt:
        # This should be handled by signal handler, but just in case
        print("\nOperation cancelled by user.", file=sys.stderr)
        cleanup_temp_files()
        cleanup_handlers()
        sys.exit(130)  # Standard exit code for SIGINT

    except OperationCancelledError as e:
        print(f"\n{e}", file=sys.stderr)
        cleanup_temp_files()
        cleanup_handlers()
        sys.exit(130)

    except XenCRCError as e:
        print(f"Error: {e}", file=sys.stderr)
        if hasattr(e, "details") and e.details:
            print(f"Details: {e.details}", file=sys.stderr)
        cleanup_temp_files()
        cleanup_handlers()
        sys.exit(1)

    except Exception as e:
        logger.exception("Unexpected error occurred")
        print(f"Unexpected error: {e}", file=sys.stderr)
        print("Please report this issue with the full error details.", file=sys.stderr)
        cleanup_temp_files()
        cleanup_handlers()
        sys.exit(1)


if __name__ == "__main__":
    main()
