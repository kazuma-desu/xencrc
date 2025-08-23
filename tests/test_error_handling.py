"""
Comprehensive tests for error handling and recovery functionality.

This module tests all error scenarios, recovery mechanisms, and continue-on-error
functionality throughout the XenCRC application.
"""

import os
import pytest
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock, mock_open
from click.testing import CliRunner

from src.xencrc.utils.exceptions import (
    XenCRCError,
    InvalidCRC32FormatError,
    FileNotFoundError,
    FileAccessError,
    PatternNotFoundError,
    SFVParseError,
    InvalidPatternError,
    OperationCancelledError,
    ConfigurationError,
    BatchOperationError,
    RecoveryError,
    PartialOperationError,
    ErrorCollector,
    handle_file_error,
    safe_execute,
    with_error_recovery,
)
from src.xencrc.core.filename import FilenameManager
from src.xencrc.core.sfv import SFVManager
from src.xencrc.core.patterns import PatternManager
from src.xencrc.core.crc32 import CRC32Calculator
from src.xencrc.cli.main import cli


class TestErrorCollector:
    """Test the ErrorCollector utility class."""
    
    def test_error_collector_basic_functionality(self):
        """Test basic error collection functionality."""
        collector = ErrorCollector("Test operation")
        
        # Initially empty
        assert not collector.has_errors()
        assert collector.get_error_count() == 0
        assert collector.get_success_count() == 0
        assert collector.get_total_count() == 0
        
        # Add some errors and successes
        collector.add_error("file1.txt", Exception("Test error 1"))
        collector.add_success("file2.txt")
        collector.add_error("file3.txt", Exception("Test error 2"), {"context": "test"})
        
        assert collector.has_errors()
        assert collector.get_error_count() == 2
        assert collector.get_success_count() == 1
        assert collector.get_total_count() == 3
    
    def test_error_collector_raise_if_errors(self):
        """Test error raising behavior."""
        collector = ErrorCollector("Test operation")
        
        # No errors - should not raise
        collector.raise_if_errors()
        collector.raise_if_errors(continue_on_error=True)
        
        # Add errors
        collector.add_error("file1.txt", Exception("Error 1"))
        collector.add_error("file2.txt", Exception("Error 2"))
        
        # Should raise BatchOperationError when continue_on_error=False
        with pytest.raises(BatchOperationError):
            collector.raise_if_errors(continue_on_error=False)
        
        # Should raise BatchOperationError when no successes and continue_on_error=True
        with pytest.raises(BatchOperationError):
            collector.raise_if_errors(continue_on_error=True)
        
        # Add success - should raise PartialOperationError when continue_on_error=True
        collector.add_success("file3.txt")
        with pytest.raises(PartialOperationError):
            collector.raise_if_errors(continue_on_error=True)
    
    def test_error_collector_summary(self):
        """Test error summary generation."""
        collector = ErrorCollector("Test operation")
        collector.add_error("file1.txt", Exception("Error 1"))
        collector.add_success("file2.txt")
        
        summary = collector.get_summary()
        assert "Test operation Summary:" in summary
        assert "Successful: 1" in summary
        assert "Failed: 1" in summary
        assert "Total: 2" in summary
        assert "file1.txt: Error 1" in summary


class TestBatchOperationError:
    """Test BatchOperationError exception."""
    
    def test_batch_operation_error_creation(self):
        """Test BatchOperationError creation and properties."""
        errors = [
            {"filepath": "file1.txt", "error": "Error 1"},
            {"filepath": "file2.txt", "error": "Error 2"},
        ]
        
        error = BatchOperationError("Test operation", errors, 3, 5)
        
        assert error.operation == "Test operation"
        assert error.errors == errors
        assert error.successful_count == 3
        assert error.total_count == 5
        assert error.failed_count == 2
        
        assert "Test operation failed for 2 files" in str(error)
        assert "Successfully processed 3/5 files" in str(error)
    
    def test_batch_operation_error_summary(self):
        """Test error summary generation."""
        errors = [
            {"filepath": "file1.txt", "error": "Error 1"},
            {"filepath": "file2.txt", "error": "Error 2"},
        ]
        
        error = BatchOperationError("Test operation", errors, 1, 3)
        summary = error.get_error_summary()
        
        assert "Test operation Summary:" in summary
        assert "Successful: 1" in summary
        assert "Failed: 2" in summary
        assert "Total: 3" in summary
        assert "file1.txt: Error 1" in summary
        assert "file2.txt: Error 2" in summary


class TestSafeExecute:
    """Test the safe_execute utility function."""
    
    def test_safe_execute_success(self):
        """Test safe_execute with successful operation."""
        def test_func(x, y):
            return x + y
        
        success, result, error = safe_execute("test addition", test_func, 2, 3)
        
        assert success is True
        assert result == 5
        assert error is None
    
    def test_safe_execute_xencrc_error(self):
        """Test safe_execute with XenCRC error."""
        def test_func():
            raise FileNotFoundError("test.txt")
        
        success, result, error = safe_execute("test operation", test_func)
        
        assert success is False
        assert result is None
        assert isinstance(error, FileNotFoundError)
    
    def test_safe_execute_unexpected_error(self):
        """Test safe_execute with unexpected error."""
        def test_func():
            raise ValueError("Unexpected error")
        
        success, result, error = safe_execute("test operation", test_func)
        
        assert success is False
        assert result is None
        assert isinstance(error, XenCRCError)
        assert "Unexpected error in test operation" in str(error)


class TestWithErrorRecovery:
    """Test the with_error_recovery decorator."""
    
    def test_with_error_recovery_success(self):
        """Test decorator with successful operation."""
        @with_error_recovery(max_retries=2)
        def test_func():
            return "success"
        
        result = test_func()
        assert result == "success"
    
    def test_with_error_recovery_retry(self):
        """Test decorator with retry functionality."""
        call_count = 0
        
        @with_error_recovery(max_retries=2)
        def test_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception("Temporary error")
            return "success"
        
        result = test_func()
        assert result == "success"
        assert call_count == 3
    
    def test_with_error_recovery_failure(self):
        """Test decorator when all retries fail."""
        @with_error_recovery(max_retries=1)
        def test_func():
            raise Exception("Persistent error")
        
        with pytest.raises(Exception, match="Persistent error"):
            test_func()


class TestFilenameManagerErrorHandling:
    """Test error handling in FilenameManager."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.manager = FilenameManager()
    
    def teardown_method(self):
        """Clean up test fixtures."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_add_crc32_file_not_found(self):
        """Test add_crc32_to_filename with non-existent file."""
        nonexistent_file = self.temp_dir / "nonexistent.txt"
        
        with pytest.raises(FileNotFoundError):
            self.manager.add_crc32_to_filename(nonexistent_file)
    
    def test_add_crc32_directory_error(self):
        """Test add_crc32_to_filename with directory instead of file."""
        test_dir = self.temp_dir / "test_dir"
        test_dir.mkdir()
        
        with pytest.raises(FileAccessError, match="Path is not a file"):
            self.manager.add_crc32_to_filename(test_dir)
    
    @patch('builtins.open', side_effect=PermissionError("Access denied"))
    def test_add_crc32_permission_error(self, mock_open):
        """Test add_crc32_to_filename with permission error."""
        test_file = self.temp_dir / "test.txt"
        test_file.write_text("test content")
        
        with pytest.raises(FileAccessError):
            self.manager.add_crc32_to_filename(test_file)
    
    def test_backup_and_restore(self):
        """Test backup and restore functionality."""
        test_file = self.temp_dir / "test.txt"
        test_content = "test content"
        test_file.write_text(test_content)
        
        # Create backup
        backup_path = self.manager.create_backup(test_file)
        assert backup_path is not None
        assert backup_path.exists()
        assert backup_path.read_text() == test_content
        
        # Modify original file
        test_file.write_text("modified content")
        
        # Restore from backup
        success = self.manager.restore_backup(test_file, backup_path)
        assert success
        assert test_file.read_text() == test_content
        assert not backup_path.exists()  # Should be moved, not copied
    
    def test_backup_cleanup(self):
        """Test backup cleanup functionality."""
        test_file = self.temp_dir / "test.txt"
        test_file.write_text("test content")
        
        backup_path = self.manager.create_backup(test_file)
        assert backup_path.exists()
        
        self.manager.cleanup_backup(backup_path)
        assert not backup_path.exists()
    
    @patch('shutil.copy2', side_effect=OSError("Disk full"))
    def test_backup_failure(self, mock_copy):
        """Test backup failure handling."""
        test_file = self.temp_dir / "test.txt"
        test_file.write_text("test content")
        
        backup_path = self.manager.create_backup(test_file)
        assert backup_path is None  # Should return None on failure


class TestCLIErrorHandling:
    """Test error handling in CLI commands."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
        self.temp_dir = Path(tempfile.mkdtemp())
    
    def teardown_method(self):
        """Clean up test fixtures."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_edit_add_with_errors(self):
        """Test edit add command with various errors."""
        # Create some test files
        valid_file = self.temp_dir / "valid.txt"
        valid_file.write_text("test content")
        
        # Test with mix of valid and invalid files
        with self.runner.isolated_filesystem():
            os.chdir(self.temp_dir)
            result = self.runner.invoke(cli, [
                'edit', 'add', 
                str(valid_file), 
                'nonexistent.txt',
                '--dry-run'
            ])
            
            # Should process valid files and show preview
            assert "preview" in result.output.lower() or "dry run" in result.output.lower()
            # Should show the valid file operation
            assert "valid.txt" in result.output
            # Exit code should be 0 for dry run with valid files processed
            assert result.exit_code == 0
    
    def test_verify_filename_continue_on_error(self):
        """Test verify filename command with continue-on-error."""
        # Create test files
        valid_file = self.temp_dir / "valid[ABCD1234].txt"
        valid_file.write_text("test")
        
        invalid_file = self.temp_dir / "invalid[BADCRC32].txt"
        invalid_file.write_text("different content")
        
        with self.runner.isolated_filesystem():
            os.chdir(self.temp_dir)
            
            # Without continue - should stop on first error
            result = self.runner.invoke(cli, [
                'verify', 'filename',
                str(valid_file),
                str(invalid_file)
            ])
            
            # With continue - should process all files
            result_continue = self.runner.invoke(cli, [
                'verify', 'filename',
                '--continue',
                str(valid_file),
                str(invalid_file)
            ])
            
            # Both should show errors, but continue version should process more
            assert result.exit_code != 0
            assert result_continue.exit_code != 0
    
    def test_sfv_create_with_invalid_files(self):
        """Test SFV create command with invalid files."""
        # Create mix of valid and invalid files
        valid_file = self.temp_dir / "valid.txt"
        valid_file.write_text("test content")
        
        with self.runner.isolated_filesystem():
            os.chdir(self.temp_dir)
            result = self.runner.invoke(cli, [
                'sfv', 'create',
                str(valid_file),
                'nonexistent.txt',
                '--output', 'test.sfv'
            ])
            
            # Should create SFV with valid files successfully
            assert "successfully created sfv file" in result.output.lower()
            assert "included 1 files" in result.output.lower()
            assert result.exit_code == 0


class TestInterruptionHandling:
    """Test handling of interrupted operations."""
    
    def test_signal_handler_registration(self):
        """Test that signal handlers are properly registered."""
        from src.xencrc.__main__ import setup_signal_handlers
        
        # Should not raise any exceptions
        setup_signal_handlers()
    
    def test_cleanup_temp_files(self):
        """Test temporary file cleanup."""
        from src.xencrc.__main__ import register_temp_file, cleanup_temp_files
        
        # Create a temporary file
        temp_file = Path(tempfile.mktemp())
        temp_file.write_text("test")
        
        # Register and cleanup
        register_temp_file(temp_file)
        cleanup_temp_files()
        
        # File should be removed
        assert not temp_file.exists()
    
    def test_cleanup_handlers(self):
        """Test cleanup handler execution."""
        from src.xencrc.__main__ import register_cleanup_handler, cleanup_handlers
        
        handler_called = False
        
        def test_handler():
            nonlocal handler_called
            handler_called = True
        
        register_cleanup_handler(test_handler)
        cleanup_handlers()
        
        assert handler_called


class TestRecoveryMechanisms:
    """Test error recovery mechanisms."""
    
    def test_handle_file_error_conversion(self):
        """Test conversion of standard exceptions to XenCRC exceptions."""
        # Test FileNotFoundError conversion
        result = handle_file_error("test.txt", FileNotFoundError("No such file"))
        assert isinstance(result, FileNotFoundError)
        assert "test.txt" in str(result)
        
        # Test PermissionError conversion
        result = handle_file_error("test.txt", PermissionError("Access denied"))
        assert isinstance(result, FileAccessError)
        assert "Permission denied" in str(result)
        
        # Test OSError conversion
        result = handle_file_error("test.txt", OSError("Device not ready"))
        assert isinstance(result, FileAccessError)
        assert "Device not ready" in str(result)
        
        # Test unknown error conversion
        result = handle_file_error("test.txt", ValueError("Unknown error"))
        assert isinstance(result, XenCRCError)
        assert "Unexpected error" in str(result)


class TestPartialOperationHandling:
    """Test handling of partial operation failures."""
    
    def test_partial_operation_error(self):
        """Test PartialOperationError creation and properties."""
        completed = ["file1.txt", "file2.txt"]
        failed = [
            {"filepath": "file3.txt", "error": "Error 1"},
            {"filepath": "file4.txt", "error": "Error 2"},
        ]
        
        error = PartialOperationError("Test operation", completed, failed)
        
        assert error.operation == "Test operation"
        assert error.completed_items == completed
        assert error.failed_items == failed
        assert "completed partially" in str(error)
        assert "Completed 2/4 items" in str(error)


class TestConfigurationErrorHandling:
    """Test configuration error handling."""
    
    def test_configuration_error_creation(self):
        """Test ConfigurationError creation."""
        error = ConfigurationError("chunk_size", "must be positive")
        
        assert error.config_item == "chunk_size"
        assert error.reason == "must be positive"
        assert "Configuration error: chunk_size" in str(error)
        assert "must be positive" in str(error)
    
    @patch.dict(os.environ, {'XENCRC_CHUNK_SIZE': 'invalid'})
    def test_invalid_environment_variable(self):
        """Test handling of invalid environment variables."""
        from src.xencrc.__main__ import load_configuration
        
        with pytest.raises(ConfigurationError):
            load_configuration()


class TestConcurrentOperationErrors:
    """Test error handling in concurrent operations."""
    
    def test_concurrent_file_access_errors(self):
        """Test handling of concurrent file access errors."""
        # This would test scenarios where multiple processes try to access
        # the same files simultaneously, but for now we'll just test the
        # error handling structure
        
        collector = ErrorCollector("Concurrent operation")
        
        # Simulate concurrent access errors
        for i in range(5):
            if i % 2 == 0:
                collector.add_success(f"file{i}.txt")
            else:
                collector.add_error(f"file{i}.txt", FileAccessError(f"file{i}.txt", "File locked"))
        
        assert collector.get_success_count() == 3
        assert collector.get_error_count() == 2
        
        # Should raise PartialOperationError when continue_on_error=True
        with pytest.raises(PartialOperationError):
            collector.raise_if_errors(continue_on_error=True)


if __name__ == "__main__":
    pytest.main([__file__])