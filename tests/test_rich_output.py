"""Tests for Rich console output system."""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from io import StringIO

from rich.console import Console
from rich.progress import Progress

from src.xencrc.ui.rich_output import RichConsole
from src.xencrc.core.models import (
    VerificationResult, 
    FileOperation, 
    VerificationStatus, 
    OperationType
)


class TestRichConsole:
    """Test cases for RichConsole class."""
    
    @pytest.fixture
    def console(self):
        """Create a RichConsole instance for testing."""
        return RichConsole(force_color=False, width=80)
    
    @pytest.fixture
    def sample_verification_results(self):
        """Create sample verification results for testing."""
        return [
            VerificationResult(
                filepath=Path("test1.txt"),
                expected_crc32="ABCD1234",
                actual_crc32="ABCD1234",
                status=VerificationStatus.PASS
            ),
            VerificationResult(
                filepath=Path("test2.txt"),
                expected_crc32="ABCD5678",
                actual_crc32="1234ABCD",
                status=VerificationStatus.FAIL
            ),
            VerificationResult(
                filepath=Path("test3.txt"),
                expected_crc32="12345678",
                actual_crc32=None,
                status=VerificationStatus.MISSING
            ),
            VerificationResult(
                filepath=Path("test4.txt"),
                expected_crc32=None,
                actual_crc32=None,
                status=VerificationStatus.ERROR,
                error_message="File not accessible"
            )
        ]
    
    @pytest.fixture
    def sample_file_operations(self):
        """Create sample file operations for testing."""
        return [
            FileOperation(
                original_path=Path("movie.mkv"),
                new_path=Path("movie [ABCD1234].mkv"),
                operation_type=OperationType.ADD_CRC32,
                dry_run=True
            ),
            FileOperation(
                original_path=Path("video [EFGH5678].mp4"),
                new_path=Path("video.mp4"),
                operation_type=OperationType.REMOVE_CRC32,
                dry_run=True
            ),
            FileOperation(
                original_path=Path("same.txt"),
                new_path=Path("same.txt"),
                operation_type=OperationType.ADD_CRC32,
                dry_run=True
            )
        ]
    
    def test_init_default(self):
        """Test RichConsole initialization with defaults."""
        console = RichConsole()
        assert console.console is not None
        assert isinstance(console.colors, dict)
        assert 'pass' in console.colors
        assert 'fail' in console.colors
        assert 'error' in console.colors
    
    def test_init_force_color_true(self):
        """Test RichConsole initialization with forced color."""
        console = RichConsole(force_color=True)
        assert console.console._force_terminal is True
    
    def test_init_force_color_false(self):
        """Test RichConsole initialization with disabled color."""
        console = RichConsole(force_color=False)
        assert console.console._force_terminal is False
    
    def test_init_custom_width(self):
        """Test RichConsole initialization with custom width."""
        console = RichConsole(width=120)
        assert console.console.options.max_width == 120
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_verification_results_empty(self, mock_console_class, console):
        """Test printing empty verification results."""
        mock_console = Mock()
        console.console = mock_console
        
        console.print_verification_results([])
        
        mock_console.print.assert_called_once()
        call_args = mock_console.print.call_args[0]
        assert "No files to verify" in call_args[0]
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_verification_results_normal(self, mock_console_class, console, sample_verification_results):
        """Test printing verification results in normal mode."""
        mock_console = Mock()
        console.console = mock_console
        
        console.print_verification_results(sample_verification_results)
        
        # Should print table and summary
        assert mock_console.print.call_count >= 2
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_verification_results_quiet(self, mock_console_class, console, sample_verification_results):
        """Test printing verification results in quiet mode."""
        mock_console = Mock()
        console.console = mock_console
        
        console.print_verification_results(sample_verification_results, quiet=True)
        
        # Should still print (failures and summary)
        assert mock_console.print.call_count >= 1
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_verification_results_hide_passed(self, mock_console_class, console, sample_verification_results):
        """Test printing verification results hiding passed results."""
        mock_console = Mock()
        console.console = mock_console
        
        console.print_verification_results(sample_verification_results, show_passed=False)
        
        # Should print table and summary
        assert mock_console.print.call_count >= 2
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_verification_results_verbose(self, mock_console_class, console, sample_verification_results):
        """Test printing verification results in verbose mode."""
        mock_console = Mock()
        console.console = mock_console
        
        console.print_verification_results(sample_verification_results, verbose=True)
        
        # Should print table and summary
        assert mock_console.print.call_count >= 2
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_file_operations_empty(self, mock_console_class, console):
        """Test printing empty file operations."""
        mock_console = Mock()
        console.console = mock_console
        
        console.print_file_operations([])
        
        mock_console.print.assert_called_once()
        call_args = mock_console.print.call_args[0]
        assert "No file operations" in call_args[0]
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_file_operations_normal(self, mock_console_class, console, sample_file_operations):
        """Test printing file operations in normal mode."""
        mock_console = Mock()
        console.console = mock_console
        
        console.print_file_operations(sample_file_operations)
        
        # Should print table
        mock_console.print.assert_called()
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_file_operations_dry_run(self, mock_console_class, console, sample_file_operations):
        """Test printing file operations in dry-run mode."""
        mock_console = Mock()
        console.console = mock_console
        
        console.print_file_operations(sample_file_operations, dry_run=True)
        
        # Should print table and dry-run notice
        assert mock_console.print.call_count >= 2
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_verification_summary(self, mock_console_class, console, sample_verification_results):
        """Test printing verification summary."""
        mock_console = Mock()
        console.console = mock_console
        
        console.print_verification_summary(sample_verification_results)
        
        # Should print columns and overall status
        assert mock_console.print.call_count >= 2
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_verification_summary_empty(self, mock_console_class, console):
        """Test printing empty verification summary."""
        mock_console = Mock()
        console.console = mock_console
        
        console.print_verification_summary([])
        
        # Should not print anything for empty results
        mock_console.print.assert_not_called()
    
    def test_create_progress_bar(self, console):
        """Test creating a progress bar."""
        progress = console.create_progress_bar(100, "Testing")
        
        assert isinstance(progress, Progress)
        assert progress.console == console.console
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_operation_summary_empty(self, mock_console_class, console):
        """Test printing empty operation summary."""
        mock_console = Mock()
        console.console = mock_console
        
        console.print_operation_summary([])
        
        # Should not print anything for empty operations
        mock_console.print.assert_not_called()
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_operation_summary_normal(self, mock_console_class, console, sample_file_operations):
        """Test printing operation summary."""
        mock_console = Mock()
        console.console = mock_console
        
        console.print_operation_summary(sample_file_operations)
        
        # Should print summary table
        mock_console.print.assert_called_once()
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_error(self, mock_console_class, console):
        """Test printing error messages."""
        mock_console = Mock()
        console.console = mock_console
        
        # Test without title
        console.print_error("Test error")
        mock_console.print.assert_called()
        
        # Test with title
        console.print_error("Test error", "Error Title")
        assert mock_console.print.call_count == 2
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_warning(self, mock_console_class, console):
        """Test printing warning messages."""
        mock_console = Mock()
        console.console = mock_console
        
        # Test without title
        console.print_warning("Test warning")
        mock_console.print.assert_called()
        
        # Test with title
        console.print_warning("Test warning", "Warning Title")
        assert mock_console.print.call_count == 2
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_print_info(self, mock_console_class, console):
        """Test printing info messages."""
        mock_console = Mock()
        console.console = mock_console
        
        # Test without title
        console.print_info("Test info")
        mock_console.print.assert_called()
        
        # Test with title
        console.print_info("Test info", "Info Title")
        assert mock_console.print.call_count == 2
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_confirm_operations_empty(self, mock_console_class, console):
        """Test confirming empty operations."""
        mock_console = Mock()
        console.console = mock_console
        
        result = console.confirm_operations([])
        
        assert result is True
        # Should not prompt for empty operations
        mock_console.input.assert_not_called()
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_confirm_operations_yes(self, mock_console_class, console, sample_file_operations):
        """Test confirming operations with yes response."""
        mock_console = Mock()
        mock_console.input.return_value = "y"
        console.console = mock_console
        
        result = console.confirm_operations(sample_file_operations)
        
        assert result is True
        mock_console.input.assert_called_once()
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_confirm_operations_no(self, mock_console_class, console, sample_file_operations):
        """Test confirming operations with no response."""
        mock_console = Mock()
        mock_console.input.return_value = "n"
        console.console = mock_console
        
        result = console.confirm_operations(sample_file_operations)
        
        assert result is False
        mock_console.input.assert_called_once()
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_confirm_operations_keyboard_interrupt(self, mock_console_class, console, sample_file_operations):
        """Test confirming operations with keyboard interrupt."""
        mock_console = Mock()
        mock_console.input.side_effect = KeyboardInterrupt()
        console.console = mock_console
        
        result = console.confirm_operations(sample_file_operations)
        
        assert result is False
        mock_console.input.assert_called_once()
    
    @patch('src.xencrc.ui.rich_output.Console')
    def test_confirm_operations_eof_error(self, mock_console_class, console, sample_file_operations):
        """Test confirming operations with EOF error."""
        mock_console = Mock()
        mock_console.input.side_effect = EOFError()
        console.console = mock_console
        
        result = console.confirm_operations(sample_file_operations)
        
        assert result is False
        mock_console.input.assert_called_once()


class TestRichConsoleIntegration:
    """Integration tests for RichConsole with actual Rich components."""
    
    def test_color_detection_auto(self):
        """Test automatic color detection."""
        # Test with auto-detection (None)
        console = RichConsole(force_color=None)
        assert console.console is not None
    
    def test_progress_bar_creation_and_usage(self):
        """Test creating and using progress bars."""
        console = RichConsole(force_color=False)
        
        progress = console.create_progress_bar(10, "Test Progress")
        
        # Test that we can add a task
        with progress:
            task_id = progress.add_task("Test Task", total=10)
            assert isinstance(task_id, int)
            
            # Test advancing progress
            progress.advance(task_id, 1)
            progress.advance(task_id, 5)
    
    def test_verification_status_colors(self):
        """Test that verification status gets appropriate colors."""
        console = RichConsole(force_color=False)
        
        # Test that color mapping exists for all status types
        for status in VerificationStatus:
            assert status.value in console.colors or status.value == 'pass'
    
    def test_real_output_formatting(self):
        """Test actual output formatting with real Rich components."""
        # Create console that captures output
        string_io = StringIO()
        rich_console = Console(file=string_io, force_terminal=False, width=80)
        
        console = RichConsole(force_color=False)
        console.console = rich_console
        
        # Test verification results output
        results = [
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32="ABCD1234",
                actual_crc32="ABCD1234",
                status=VerificationStatus.PASS
            )
        ]
        
        console.print_verification_results(results)
        
        output = string_io.getvalue()
        assert "test.txt" in output
        assert "PASS" in output
    
    def test_graceful_degradation_no_color(self):
        """Test graceful degradation when colors are disabled."""
        console = RichConsole(force_color=False)
        
        # Should not raise any exceptions
        results = [
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32="ABCD1234",
                actual_crc32="ABCD5678",
                status=VerificationStatus.FAIL
            )
        ]
        
        # These should work without color
        console.print_verification_results(results)
        console.print_error("Test error")
        console.print_warning("Test warning")
        console.print_info("Test info")
    
    def test_table_formatting_with_long_paths(self):
        """Test table formatting with long file paths."""
        console = RichConsole(force_color=False, width=80)
        
        # Create result with very long path
        long_path = Path("very/long/path/to/some/deeply/nested/directory/structure/with/a/very/long/filename.txt")
        results = [
            VerificationResult(
                filepath=long_path,
                expected_crc32="ABCD1234",
                actual_crc32="ABCD1234",
                status=VerificationStatus.PASS
            )
        ]
        
        # Should not raise exceptions with long paths
        console.print_verification_results(results)
    
    def test_summary_statistics_accuracy(self):
        """Test that summary statistics are calculated correctly."""
        console = RichConsole(force_color=False)
        
        results = [
            VerificationResult(Path("pass1.txt"), "AAAA1111", "AAAA1111", VerificationStatus.PASS),
            VerificationResult(Path("pass2.txt"), "BBBB2222", "BBBB2222", VerificationStatus.PASS),
            VerificationResult(Path("fail1.txt"), "CCCC3333", "DDDD4444", VerificationStatus.FAIL),
            VerificationResult(Path("error1.txt"), None, None, VerificationStatus.ERROR, "File error"),
            VerificationResult(Path("missing1.txt"), "ABCD5555", None, VerificationStatus.MISSING),
        ]
        
        # Should handle mixed results correctly
        console.print_verification_summary(results)
        
        # Test with all passed
        all_passed = [
            VerificationResult(Path("pass1.txt"), "AAAA1111", "AAAA1111", VerificationStatus.PASS),
            VerificationResult(Path("pass2.txt"), "BBBB2222", "BBBB2222", VerificationStatus.PASS),
        ]
        
        console.print_verification_summary(all_passed)