"""
Unit tests for the XenCRC exception handling system.

Tests all custom exceptions and their behavior, including proper inheritance,
error message formatting, and exception attributes.
"""

import pytest
from src.xencrc.utils.exceptions import ConfigurationError
from src.xencrc.utils.exceptions import FileAccessError
from src.xencrc.utils.exceptions import FileNotFoundError
from src.xencrc.utils.exceptions import InvalidCRC32FormatError
from src.xencrc.utils.exceptions import InvalidPatternError
from src.xencrc.utils.exceptions import OperationCancelledError
from src.xencrc.utils.exceptions import PatternNotFoundError
from src.xencrc.utils.exceptions import SFVParseError
from src.xencrc.utils.exceptions import XenCRCError
from src.xencrc.utils.exceptions import handle_file_error


class TestXenCRCError:
    """Test the base XenCRCError exception class."""

    def test_basic_initialization(self):
        """Test basic exception initialization with message only."""
        error = XenCRCError("Test error message")
        assert str(error) == "Test error message"
        assert error.message == "Test error message"
        assert error.details is None

    def test_initialization_with_details(self):
        """Test exception initialization with message and details."""
        error = XenCRCError("Test error", "Additional details")
        assert str(error) == "Test error: Additional details"
        assert error.message == "Test error"
        assert error.details == "Additional details"

    def test_inheritance(self):
        """Test that XenCRCError inherits from Exception."""
        error = XenCRCError("Test")
        assert isinstance(error, Exception)
        assert isinstance(error, XenCRCError)


class TestInvalidCRC32FormatError:
    """Test the InvalidCRC32FormatError exception."""

    def test_basic_initialization(self):
        """Test initialization with CRC32 value."""
        error = InvalidCRC32FormatError("INVALID")
        assert "Invalid CRC32 format: 'INVALID'" in str(error)
        assert "8-character hexadecimal" in str(error)
        assert error.crc32_value == "INVALID"
        assert error.expected_format == "8-character hexadecimal"

    def test_custom_expected_format(self):
        """Test initialization with custom expected format."""
        error = InvalidCRC32FormatError("123", "custom format")
        assert "Invalid CRC32 format: '123'" in str(error)
        assert "custom format" in str(error)
        assert error.expected_format == "custom format"

    def test_inheritance(self):
        """Test proper inheritance from XenCRCError."""
        error = InvalidCRC32FormatError("TEST")
        assert isinstance(error, XenCRCError)
        assert isinstance(error, InvalidCRC32FormatError)


class TestFileNotFoundError:
    """Test the FileNotFoundError exception."""

    def test_initialization(self):
        """Test initialization with filepath."""
        error = FileNotFoundError("/path/to/file.txt")
        assert str(error) == "File not found: '/path/to/file.txt'"
        assert error.filepath == "/path/to/file.txt"

    def test_inheritance(self):
        """Test proper inheritance from XenCRCError."""
        error = FileNotFoundError("test.txt")
        assert isinstance(error, XenCRCError)
        assert isinstance(error, FileNotFoundError)


class TestFileAccessError:
    """Test the FileAccessError exception."""

    def test_initialization_without_reason(self):
        """Test initialization with filepath only."""
        error = FileAccessError("/path/to/file.txt")
        assert str(error) == "Cannot access file: '/path/to/file.txt'"
        assert error.filepath == "/path/to/file.txt"
        assert error.reason is None

    def test_initialization_with_reason(self):
        """Test initialization with filepath and reason."""
        error = FileAccessError("/path/to/file.txt", "Permission denied")
        assert "Cannot access file: '/path/to/file.txt'" in str(error)
        assert "Permission denied" in str(error)
        assert error.reason == "Permission denied"

    def test_inheritance(self):
        """Test proper inheritance from XenCRCError."""
        error = FileAccessError("test.txt")
        assert isinstance(error, XenCRCError)
        assert isinstance(error, FileAccessError)


class TestPatternNotFoundError:
    """Test the PatternNotFoundError exception."""

    def test_initialization_without_patterns(self):
        """Test initialization with filename only."""
        error = PatternNotFoundError("file.txt")
        assert "No CRC32 pattern found in filename: 'file.txt'" in str(error)
        assert error.filename == "file.txt"
        assert error.patterns_tried == []

    def test_initialization_with_patterns(self):
        """Test initialization with filename and patterns tried."""
        patterns = [r"\[([A-Fa-f0-9]{8})\]", r"\(([A-Fa-f0-9]{8})\)"]
        error = PatternNotFoundError("file.txt", patterns)
        assert "No CRC32 pattern found in filename: 'file.txt'" in str(error)
        assert "Patterns tried:" in str(error)
        assert error.patterns_tried == patterns

    def test_inheritance(self):
        """Test proper inheritance from XenCRCError."""
        error = PatternNotFoundError("test.txt")
        assert isinstance(error, XenCRCError)
        assert isinstance(error, PatternNotFoundError)


class TestSFVParseError:
    """Test the SFVParseError exception."""

    def test_initialization_basic(self):
        """Test initialization with SFV path only."""
        error = SFVParseError("test.sfv")
        assert str(error) == "SFV parse error in 'test.sfv'"
        assert error.sfv_path == "test.sfv"
        assert error.line_number is None
        assert error.reason is None

    def test_initialization_with_line_number(self):
        """Test initialization with SFV path and line number."""
        error = SFVParseError("test.sfv", 5)
        assert str(error) == "SFV parse error in 'test.sfv' at line 5"
        assert error.line_number == 5

    def test_initialization_with_reason(self):
        """Test initialization with SFV path, line number, and reason."""
        error = SFVParseError("test.sfv", 3, "Invalid format")
        assert "SFV parse error in 'test.sfv' at line 3" in str(error)
        assert "Invalid format" in str(error)
        assert error.reason == "Invalid format"

    def test_inheritance(self):
        """Test proper inheritance from XenCRCError."""
        error = SFVParseError("test.sfv")
        assert isinstance(error, XenCRCError)
        assert isinstance(error, SFVParseError)


class TestInvalidPatternError:
    """Test the InvalidPatternError exception."""

    def test_initialization_without_regex_error(self):
        """Test initialization with pattern only."""
        error = InvalidPatternError("[invalid")
        assert str(error) == "Invalid regex pattern: '[invalid'"
        assert error.pattern == "[invalid"
        assert error.regex_error is None

    def test_initialization_with_regex_error(self):
        """Test initialization with pattern and regex error."""
        error = InvalidPatternError("[invalid", "unterminated character set")
        assert "Invalid regex pattern: '[invalid'" in str(error)
        assert "unterminated character set" in str(error)
        assert error.regex_error == "unterminated character set"

    def test_inheritance(self):
        """Test proper inheritance from XenCRCError."""
        error = InvalidPatternError("test")
        assert isinstance(error, XenCRCError)
        assert isinstance(error, InvalidPatternError)


class TestOperationCancelledError:
    """Test the OperationCancelledError exception."""

    def test_initialization_default(self):
        """Test initialization with default operation name."""
        error = OperationCancelledError()
        assert str(error) == "Operation was cancelled"
        assert error.operation == "Operation"

    def test_initialization_custom_operation(self):
        """Test initialization with custom operation name."""
        error = OperationCancelledError("File processing")
        assert str(error) == "File processing was cancelled"
        assert error.operation == "File processing"

    def test_inheritance(self):
        """Test proper inheritance from XenCRCError."""
        error = OperationCancelledError()
        assert isinstance(error, XenCRCError)
        assert isinstance(error, OperationCancelledError)


class TestConfigurationError:
    """Test the ConfigurationError exception."""

    def test_initialization_without_reason(self):
        """Test initialization with config item only."""
        error = ConfigurationError("chunk_size")
        assert str(error) == "Configuration error: chunk_size"
        assert error.config_item == "chunk_size"
        assert error.reason is None

    def test_initialization_with_reason(self):
        """Test initialization with config item and reason."""
        error = ConfigurationError("chunk_size", "must be positive integer")
        assert "Configuration error: chunk_size" in str(error)
        assert "must be positive integer" in str(error)
        assert error.reason == "must be positive integer"

    def test_inheritance(self):
        """Test proper inheritance from XenCRCError."""
        error = ConfigurationError("test")
        assert isinstance(error, XenCRCError)
        assert isinstance(error, ConfigurationError)


class TestHandleFileError:
    """Test the handle_file_error utility function."""

    def test_file_not_found_error(self):
        """Test conversion of FileNotFoundError."""
        original = FileNotFoundError("No such file")
        result = handle_file_error("/test/file.txt", original)
        assert isinstance(result, FileNotFoundError)
        assert result.filepath == "/test/file.txt"

    def test_permission_error(self):
        """Test conversion of PermissionError."""
        original = PermissionError("Access denied")
        result = handle_file_error("/test/file.txt", original)
        assert isinstance(result, FileAccessError)
        assert result.filepath == "/test/file.txt"
        assert "Permission denied" in str(result)

    def test_is_directory_error(self):
        """Test conversion of IsADirectoryError."""
        original = IsADirectoryError("Is a directory")
        result = handle_file_error("/test/dir", original)
        assert isinstance(result, FileAccessError)
        assert result.filepath == "/test/dir"
        assert "directory, not a file" in str(result)

    def test_os_error(self):
        """Test conversion of OSError."""
        original = OSError("Device not ready")
        result = handle_file_error("/test/file.txt", original)
        assert isinstance(result, FileAccessError)
        assert result.filepath == "/test/file.txt"
        assert "Device not ready" in str(result)

    def test_unknown_error(self):
        """Test conversion of unknown exception types."""
        original = ValueError("Some other error")
        result = handle_file_error("/test/file.txt", original)
        assert isinstance(result, XenCRCError)
        assert "/test/file.txt" in str(result)
        assert "Some other error" in str(result)


class TestExceptionHierarchy:
    """Test the overall exception hierarchy and relationships."""

    def test_all_exceptions_inherit_from_xencrc_error(self):
        """Test that all custom exceptions inherit from XenCRCError."""
        exceptions = [
            InvalidCRC32FormatError("test"),
            FileNotFoundError("test"),
            FileAccessError("test"),
            PatternNotFoundError("test"),
            SFVParseError("test"),
            InvalidPatternError("test"),
            OperationCancelledError(),
            ConfigurationError("test"),
        ]

        for exc in exceptions:
            assert isinstance(exc, XenCRCError)
            assert isinstance(exc, Exception)

    def test_exception_catching(self):
        """Test that XenCRCError can catch all custom exceptions."""
        exceptions = [
            InvalidCRC32FormatError("test"),
            FileNotFoundError("test"),
            FileAccessError("test"),
            PatternNotFoundError("test"),
            SFVParseError("test"),
            InvalidPatternError("test"),
            OperationCancelledError(),
            ConfigurationError("test"),
        ]

        for exc in exceptions:
            try:
                raise exc
            except XenCRCError as caught:
                assert caught is exc
            except Exception:
                pytest.fail(f"Exception {type(exc)} was not caught by XenCRCError")
