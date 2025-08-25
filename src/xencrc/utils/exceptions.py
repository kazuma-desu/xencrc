"""
Custom exception hierarchy for XenCRC application.

This module defines all custom exceptions used throughout the XenCRC application,
providing a clear hierarchy for error handling and specific error types for
different failure scenarios. It also includes utilities for error recovery
and comprehensive error reporting.
"""

import logging
from typing import Any
from typing import Dict
from typing import List
from typing import Optional


class XenCRCError(Exception):
    """
    Base exception class for all XenCRC-related errors.

    This serves as the root of the exception hierarchy, allowing callers
    to catch all XenCRC-specific exceptions with a single except clause.
    """

    def __init__(self, message: str, details: Optional[str] = None):
        """
        Initialize the base exception.

        Args:
            message: The main error message
            details: Optional additional details about the error
        """
        super().__init__(message)
        self.message = message
        self.details = details

    def __str__(self) -> str:
        """Return a formatted error message."""
        if self.details:
            return f"{self.message}: {self.details}"
        return self.message


class InvalidCRC32FormatError(XenCRCError):
    """
    Raised when a CRC32 value has an invalid format.

    This exception is raised when:
    - CRC32 is not 8 characters long
    - CRC32 contains non-hexadecimal characters
    - CRC32 format doesn't match expected patterns
    """

    def __init__(
        self, crc32_value: str, expected_format: str = "8-character hexadecimal"
    ):
        message = f"Invalid CRC32 format: '{crc32_value}'"
        details = f"Expected {expected_format}"
        super().__init__(message, details)
        self.crc32_value = crc32_value
        self.expected_format = expected_format


class FileNotFoundError(XenCRCError):
    """
    Raised when a specified file cannot be found.

    This exception is raised when attempting to process a file that
    doesn't exist at the specified path.
    """

    def __init__(self, filepath: str):
        message = f"File not found: '{filepath}'"
        super().__init__(message)
        self.filepath = filepath


class FileAccessError(XenCRCError):
    """
    Raised when a file cannot be accessed due to permission or lock issues.

    This exception is raised when:
    - File exists but cannot be read due to permissions
    - File is locked by another process
    - File system errors prevent access
    """

    def __init__(self, filepath: str, reason: Optional[str] = None):
        message = f"Cannot access file: '{filepath}'"
        super().__init__(message, reason)
        self.filepath = filepath
        self.reason = reason


class PatternNotFoundError(XenCRCError):
    """
    Raised when no CRC32 pattern is found in a filename.

    This exception is raised when attempting to extract or remove
    a CRC32 from a filename that doesn't contain any recognizable
    CRC32 patterns.
    """

    def __init__(self, filename: str, patterns_tried: Optional[list[str]] = None):
        message = f"No CRC32 pattern found in filename: '{filename}'"
        details = None
        if patterns_tried:
            details = f"Patterns tried: {', '.join(patterns_tried)}"
        super().__init__(message, details)
        self.filename = filename
        self.patterns_tried = patterns_tried or []


class SFVParseError(XenCRCError):
    """
    Raised when an SFV file cannot be parsed correctly.

    This exception is raised when:
    - SFV file has invalid format
    - SFV file contains malformed entries
    - SFV file cannot be read or decoded
    """

    def __init__(
        self,
        sfv_path: str,
        line_number: Optional[int] = None,
        reason: Optional[str] = None,
    ):
        if line_number:
            message = f"SFV parse error in '{sfv_path}' at line {line_number}"
        else:
            message = f"SFV parse error in '{sfv_path}'"
        super().__init__(message, reason)
        self.sfv_path = sfv_path
        self.line_number = line_number
        self.reason = reason


class InvalidPatternError(XenCRCError):
    """
    Raised when a custom regex pattern is invalid.

    This exception is raised when a user-provided regex pattern
    for CRC32 matching is malformed or cannot be compiled.
    """

    def __init__(self, pattern: str, regex_error: Optional[str] = None):
        message = f"Invalid regex pattern: '{pattern}'"
        super().__init__(message, regex_error)
        self.pattern = pattern
        self.regex_error = regex_error


class OperationCancelledError(XenCRCError):
    """
    Raised when an operation is cancelled by the user.

    This exception is raised when:
    - User interrupts operation with Ctrl+C
    - Operation is cancelled through other means
    - Graceful shutdown is requested
    """

    def __init__(self, operation: str = "Operation"):
        message = f"{operation} was cancelled"
        super().__init__(message)
        self.operation = operation


class ConfigurationError(XenCRCError):
    """
    Raised when there's an error in application configuration.

    This exception is raised when:
    - Configuration file is malformed
    - Invalid configuration values are provided
    - Required configuration is missing
    """

    def __init__(self, config_item: str, reason: Optional[str] = None):
        message = f"Configuration error: {config_item}"
        super().__init__(message, reason)
        self.config_item = config_item
        self.reason = reason


class BatchOperationError(XenCRCError):
    """
    Raised when batch operations encounter multiple errors.

    This exception aggregates multiple errors that occurred during
    batch processing operations, allowing for comprehensive error
    reporting while continuing operation where possible.
    """

    def __init__(
        self,
        operation: str,
        errors: List[Dict[str, Any]],
        successful_count: int = 0,
        total_count: int = 0,
    ):
        self.operation = operation
        self.errors = errors
        self.successful_count = successful_count
        self.total_count = total_count
        self.failed_count = len(errors)

        if self.failed_count == 1:
            message = f"{operation} failed for 1 file"
        else:
            message = f"{operation} failed for {self.failed_count} files"

        if total_count > 0:
            details = f"Successfully processed {successful_count}/{total_count} files"
        else:
            details = f"Failed to process {self.failed_count} files"

        super().__init__(message, details)

    def get_error_summary(self) -> str:
        """Get a formatted summary of all errors."""
        lines = [f"{self.operation} Summary:"]
        lines.append(f"  Successful: {self.successful_count}")
        lines.append(f"  Failed: {self.failed_count}")
        lines.append(f"  Total: {self.total_count}")
        lines.append("")
        lines.append("Errors:")

        for error in self.errors:
            filepath = error.get("filepath", "Unknown file")
            error_msg = error.get("error", "Unknown error")
            lines.append(f"  {filepath}: {error_msg}")

        return "\n".join(lines)


class RecoveryError(XenCRCError):
    """
    Raised when error recovery operations fail.

    This exception is raised when the application attempts to recover
    from an error condition but the recovery itself fails.
    """

    def __init__(self, recovery_action: str, original_error: str, recovery_error: str):
        message = f"Recovery failed during {recovery_action}"
        details = f"Original error: {original_error}; Recovery error: {recovery_error}"
        super().__init__(message, details)
        self.recovery_action = recovery_action
        self.original_error = original_error
        self.recovery_error = recovery_error


class PartialOperationError(XenCRCError):
    """
    Raised when an operation completes partially but with some failures.

    This exception indicates that an operation was partially successful
    but encountered errors that prevented complete success.
    """

    def __init__(
        self,
        operation: str,
        completed_items: List[str],
        failed_items: List[Dict[str, Any]],
    ):
        self.operation = operation
        self.completed_items = completed_items
        self.failed_items = failed_items

        completed_count = len(completed_items)
        failed_count = len(failed_items)
        total_count = completed_count + failed_count

        message = f"{operation} completed partially"
        details = (
            f"Completed {completed_count}/{total_count} items, {failed_count} failed"
        )
        super().__init__(message, details)


# Error handling utilities
class ErrorCollector:
    """
    Utility class for collecting and managing errors during batch operations.

    This class helps implement continue-on-error functionality by collecting
    errors as they occur and providing methods to report them comprehensively.
    """

    def __init__(self, operation_name: str):
        self.operation_name = operation_name
        self.errors: List[Dict[str, Any]] = []
        self.successful_items: List[str] = []
        self.logger = logging.getLogger(__name__)

    def add_error(
        self, filepath: str, error: Exception, context: Optional[Dict[str, Any]] = None
    ):
        """Add an error to the collection."""
        error_info = {
            "filepath": str(filepath),
            "error": str(error),
            "error_type": type(error).__name__,
            "context": context or {},
        }
        self.errors.append(error_info)

        # Log the error for debugging
        self.logger.error(f"Error in {self.operation_name} for {filepath}: {error}")
        if context:
            self.logger.debug(f"Error context: {context}")

    def add_success(self, filepath: str):
        """Add a successful item to the collection."""
        self.successful_items.append(str(filepath))
        self.logger.debug(f"Successfully processed {filepath}")

    def has_errors(self) -> bool:
        """Check if any errors were collected."""
        return len(self.errors) > 0

    def get_error_count(self) -> int:
        """Get the number of errors collected."""
        return len(self.errors)

    def get_success_count(self) -> int:
        """Get the number of successful operations."""
        return len(self.successful_items)

    def get_total_count(self) -> int:
        """Get the total number of operations attempted."""
        return len(self.errors) + len(self.successful_items)

    def raise_if_errors(self, continue_on_error: bool = False):
        """
        Raise appropriate exception if errors were collected.

        Args:
            continue_on_error: If True, only raise if all operations failed
        """
        if not self.has_errors():
            return

        if continue_on_error:
            # Only raise if no operations succeeded
            if self.get_success_count() == 0:
                raise BatchOperationError(
                    self.operation_name,
                    self.errors,
                    self.get_success_count(),
                    self.get_total_count(),
                )
            elif self.get_success_count() > 0:
                # Some succeeded, some failed - raise partial error
                raise PartialOperationError(
                    self.operation_name, self.successful_items, self.errors
                )
        else:
            # Raise on any errors
            raise BatchOperationError(
                self.operation_name,
                self.errors,
                self.get_success_count(),
                self.get_total_count(),
            )

    def get_summary(self) -> str:
        """Get a formatted summary of the operation results."""
        lines = [f"{self.operation_name} Summary:"]
        lines.append(f"  Successful: {self.get_success_count()}")
        lines.append(f"  Failed: {self.get_error_count()}")
        lines.append(f"  Total: {self.get_total_count()}")

        if self.has_errors():
            lines.append("")
            lines.append("Errors:")
            for error in self.errors:
                lines.append(f"  {error['filepath']}: {error['error']}")

        return "\n".join(lines)


def handle_file_error(filepath: str, original_exception: Exception) -> XenCRCError:
    """
    Convert common file-related exceptions to XenCRC exceptions.

    Args:
        filepath: The file path that caused the error
        original_exception: The original exception that was raised

    Returns:
        An appropriate XenCRCError subclass
    """
    if isinstance(original_exception, FileNotFoundError):
        return FileNotFoundError(filepath)
    elif isinstance(original_exception, PermissionError):
        return FileAccessError(filepath, "Permission denied")
    elif isinstance(original_exception, IsADirectoryError):
        return FileAccessError(filepath, "Path is a directory, not a file")
    elif isinstance(original_exception, OSError):
        return FileAccessError(filepath, str(original_exception))
    else:
        return XenCRCError(
            f"Unexpected error with file '{filepath}'", str(original_exception)
        )


def safe_execute(operation_name: str, func, *args, **kwargs):
    """
    Safely execute a function with comprehensive error handling.

    Args:
        operation_name: Name of the operation for error reporting
        func: Function to execute
        *args: Arguments to pass to the function
        **kwargs: Keyword arguments to pass to the function

    Returns:
        Tuple of (success: bool, result: Any, error: Optional[Exception])
    """
    logger = logging.getLogger(__name__)

    try:
        logger.debug(f"Executing {operation_name}")
        result = func(*args, **kwargs)
        logger.debug(f"Successfully completed {operation_name}")
        return True, result, None
    except XenCRCError as e:
        logger.error(f"XenCRC error in {operation_name}: {e}")
        return False, None, e
    except Exception as e:
        logger.exception(f"Unexpected error in {operation_name}")
        wrapped_error = XenCRCError(f"Unexpected error in {operation_name}", str(e))
        return False, None, wrapped_error


def with_error_recovery(recovery_func=None, max_retries: int = 0):
    """
    Decorator for adding error recovery to functions.

    Args:
        recovery_func: Optional function to call for recovery
        max_retries: Maximum number of retry attempts
    """

    def decorator(func):
        def wrapper(*args, **kwargs):
            logger = logging.getLogger(__name__)
            last_error = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    logger.warning(
                        f"Attempt {attempt + 1} failed for {func.__name__}: {e}"
                    )

                    if attempt < max_retries:
                        if recovery_func:
                            try:
                                recovery_func(e, attempt)
                            except Exception as recovery_error:
                                logger.error(f"Recovery failed: {recovery_error}")
                        logger.info(f"Retrying {func.__name__} (attempt {attempt + 2})")
                    else:
                        logger.error(
                            f"All {max_retries + 1} attempts failed for {func.__name__}"
                        )

            # All attempts failed
            raise last_error

        return wrapper

    return decorator
