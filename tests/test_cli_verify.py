"""Tests for verify CLI commands."""

import pytest
from pathlib import Path
from click.testing import CliRunner
from unittest.mock import Mock, patch, MagicMock

from src.xencrc.cli.verify import verify, filename, sfv
from src.xencrc.core.models import VerificationResult, VerificationStatus
from src.xencrc.utils.exceptions import (
    XenCRCError, FileNotFoundError, FileAccessError, SFVParseError
)


class TestVerifyGroup:
    """Test the verify command group."""
    
    def test_verify_group_help(self):
        """Test verify group shows help."""
        runner = CliRunner()
        result = runner.invoke(verify, ['--help'])
        
        assert result.exit_code == 0
        assert 'Verify checksums in filenames and SFV files' in result.output
        assert 'filename' in result.output
        assert 'sfv' in result.output


class TestFilenameVerifyCommand:
    """Test the filename verification command."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
        self.temp_dir = None
    
    def create_temp_files(self, runner_context):
        """Create temporary test files."""
        self.temp_dir = runner_context.make_temporary_directory()
        
        # Create test files with CRC32 in filenames
        test_files = {
            'video[ABCD1234].mkv': b'test content 1',
            'movie(EF567890).mp4': b'test content 2', 
            'file{12345678}.txt': b'test content 3',
            'no_crc.avi': b'test content 4'
        }
        
        file_paths = []
        for filename, content in test_files.items():
            file_path = Path(self.temp_dir) / filename
            file_path.write_bytes(content)
            file_paths.append(file_path)
        
        return file_paths
    
    @patch('src.xencrc.cli.verify.expand_file_patterns')
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.PatternManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_filename_verify_success(self, mock_console, mock_pattern_manager, 
                                   mock_sfv_manager, mock_expand):
        """Test successful filename verification."""
        # Setup mocks
        test_file = Path('video[ABCD1234].mkv')
        mock_expand.return_value = [test_file]
        
        mock_result = VerificationResult(
            filepath=test_file,
            expected_crc32='ABCD1234',
            actual_crc32='ABCD1234',
            status=VerificationStatus.PASS
        )
        
        mock_sfv_instance = Mock()
        mock_sfv_instance.verify_filename_crc32.return_value = [mock_result]
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_console_instance = Mock()
        mock_console.return_value = mock_console_instance
        
        # Run command
        result = self.runner.invoke(filename, ['*.mkv'])
        
        # Verify
        assert result.exit_code == 0
        mock_expand.assert_called_once()
        mock_sfv_instance.verify_filename_crc32.assert_called_once()
        mock_console_instance.print_verification_results.assert_called_once()
    
    @patch('src.xencrc.cli.verify.expand_file_patterns')
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.PatternManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_filename_verify_failure(self, mock_console, mock_pattern_manager,
                                   mock_sfv_manager, mock_expand):
        """Test filename verification with CRC32 mismatch."""
        # Setup mocks
        test_file = Path('video[ABCD1234].mkv')
        mock_expand.return_value = [test_file]
        
        mock_result = VerificationResult(
            filepath=test_file,
            expected_crc32='ABCD1234',
            actual_crc32='EF125678',
            status=VerificationStatus.FAIL
        )
        
        mock_sfv_instance = Mock()
        mock_sfv_instance.verify_filename_crc32.return_value = [mock_result]
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_console_instance = Mock()
        mock_console.return_value = mock_console_instance
        
        # Run command
        result = self.runner.invoke(filename, ['*.mkv'])
        
        # Verify - should exit with error code due to failed verification
        assert result.exit_code == 1
        mock_console_instance.print_verification_results.assert_called_once()
    
    @patch('src.xencrc.cli.verify.expand_file_patterns')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_filename_verify_no_files_found(self, mock_console, mock_expand):
        """Test filename verification when no files match pattern."""
        # Setup mocks
        mock_expand.return_value = []
        mock_console_instance = Mock()
        mock_console.return_value = mock_console_instance
        
        # Run command
        result = self.runner.invoke(filename, ['*.nonexistent'])
        
        # Verify
        assert result.exit_code == 1
        mock_console_instance.print_error.assert_called_with(
            "No files found matching the specified patterns."
        )
    
    @patch('src.xencrc.cli.verify.expand_file_patterns')
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.PatternManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_filename_verify_with_options(self, mock_console, mock_pattern_manager,
                                        mock_sfv_manager, mock_expand):
        """Test filename verification with various options."""
        # Setup mocks
        test_file = Path('video[ABCD1234].mkv')
        mock_expand.return_value = [test_file]
        
        mock_result = VerificationResult(
            filepath=test_file,
            expected_crc32='ABCD1234',
            actual_crc32='ABCD1234',
            status=VerificationStatus.PASS
        )
        
        mock_sfv_instance = Mock()
        mock_sfv_instance.verify_filename_crc32.return_value = [mock_result]
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_pattern_instance = Mock()
        mock_pattern_manager.return_value = mock_pattern_instance
        
        mock_console_instance = Mock()
        mock_console.return_value = mock_console_instance
        
        # Test with quiet option
        result = self.runner.invoke(filename, ['--quiet', '*.mkv'])
        assert result.exit_code == 0
        
        # Verify pattern manager was initialized with unsafe patterns disabled
        mock_pattern_manager.assert_called_with(allow_unsafe_patterns=False)
        
        # Test with unsafe patterns option
        result = self.runner.invoke(filename, ['--unsafe-patterns', '*.mkv'])
        assert result.exit_code == 0
        
        # Verify pattern manager was initialized with unsafe patterns enabled
        mock_pattern_manager.assert_called_with(allow_unsafe_patterns=True)
    
    @patch('src.xencrc.cli.verify.expand_file_patterns')
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.PatternManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_filename_verify_continue_on_error(self, mock_console, mock_pattern_manager,
                                             mock_sfv_manager, mock_expand):
        """Test filename verification with continue on error option."""
        # Setup mocks
        test_file = Path('video[ABCD1234].mkv')
        mock_expand.return_value = [test_file]
        
        # Create result with pass status (simplified test)
        pass_result = VerificationResult(
            filepath=test_file,
            expected_crc32='ABCD1234',
            actual_crc32='ABCD1234',
            status=VerificationStatus.PASS
        )
        
        mock_sfv_instance = Mock()
        mock_sfv_instance.verify_filename_crc32.return_value = [pass_result]
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_console_instance = Mock()
        mock_console.return_value = mock_console_instance
        
        # Test basic functionality
        result = self.runner.invoke(filename, ['*.mkv'])
        assert result.exit_code == 0
        
        # Verify verification was called
        mock_sfv_instance.verify_filename_crc32.assert_called_once()
        
        # Test with continue option (should work the same for passing files)
        mock_sfv_instance.reset_mock()
        result = self.runner.invoke(filename, ['--continue', '*.mkv'])
        assert result.exit_code == 0
    
    @patch('src.xencrc.cli.verify.expand_file_patterns')
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.PatternManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_filename_verify_multiple_files_with_progress(self, mock_console, mock_pattern_manager,
                                                        mock_sfv_manager, mock_expand):
        """Test filename verification with multiple files shows progress."""
        # Setup mocks
        test_files = [Path(f'video{i}[ABCD123{i}].mkv') for i in range(5)]
        mock_expand.return_value = test_files
        
        mock_results = [
            VerificationResult(
                filepath=f,
                expected_crc32=f'ABCD123{i}',
                actual_crc32=f'ABCD123{i}',
                status=VerificationStatus.PASS
            ) for i, f in enumerate(test_files)
        ]
        
        mock_sfv_instance = Mock()
        mock_sfv_instance.verify_filename_crc32.side_effect = [[r] for r in mock_results]
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_progress = Mock()
        mock_task = Mock()
        mock_progress.add_task.return_value = mock_task
        mock_progress.__enter__ = Mock(return_value=mock_progress)
        mock_progress.__exit__ = Mock(return_value=None)
        
        mock_console_instance = Mock()
        mock_console_instance.create_progress_bar.return_value = mock_progress
        mock_console.return_value = mock_console_instance
        
        # Run command
        result = self.runner.invoke(filename, ['*.mkv'])
        
        # Verify
        assert result.exit_code == 0
        mock_console_instance.create_progress_bar.assert_called_once_with(
            len(test_files), "Verifying files"
        )
        mock_progress.add_task.assert_called_once()
        assert mock_progress.update.call_count == len(test_files)
    
    @patch('src.xencrc.cli.verify.expand_file_patterns')
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_filename_verify_exception_handling(self, mock_console, mock_sfv_manager, mock_expand):
        """Test filename verification exception handling."""
        # Setup mocks
        test_file = Path('video[ABCD1234].mkv')
        mock_expand.return_value = [test_file]
        
        mock_sfv_instance = Mock()
        mock_sfv_instance.verify_filename_crc32.side_effect = XenCRCError("Test error")
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_console_instance = Mock()
        mock_console.return_value = mock_console_instance
        
        # Run command
        result = self.runner.invoke(filename, ['*.mkv'])
        
        # Verify
        assert result.exit_code == 1
        mock_console_instance.print_error.assert_called()


class TestSFVVerifyCommand:
    """Test the SFV verification command."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
    
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_sfv_verify_success(self, mock_console, mock_sfv_manager):
        """Test successful SFV verification."""
        # Setup mocks
        sfv_file = Path('test.sfv')
        
        mock_result = VerificationResult(
            filepath=Path('video.mkv'),
            expected_crc32='ABCD1234',
            actual_crc32='ABCD1234',
            status=VerificationStatus.PASS
        )
        
        mock_sfv_instance = Mock()
        mock_sfv_instance.verify_sfv_file.return_value = [mock_result]
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_console_instance = Mock()
        mock_console.return_value = mock_console_instance
        
        # Run command
        with self.runner.isolated_filesystem():
            # Create dummy SFV file
            Path('test.sfv').write_text('video.mkv ABCD1234\n')
            
            result = self.runner.invoke(sfv, ['test.sfv'])
        
        # Verify
        assert result.exit_code == 0
        mock_sfv_instance.verify_sfv_file.assert_called_once()
        mock_console_instance.print_verification_results.assert_called_once()
    
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_sfv_verify_failure(self, mock_console, mock_sfv_manager):
        """Test SFV verification with CRC32 mismatch."""
        # Setup mocks
        mock_result = VerificationResult(
            filepath=Path('video.mkv'),
            expected_crc32='ABCD1234',
            actual_crc32='EF125678',
            status=VerificationStatus.FAIL
        )
        
        mock_sfv_instance = Mock()
        mock_sfv_instance.verify_sfv_file.return_value = [mock_result]
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_console_instance = Mock()
        mock_console.return_value = mock_console_instance
        
        # Run command
        with self.runner.isolated_filesystem():
            Path('test.sfv').write_text('video.mkv ABCD1234\n')
            
            result = self.runner.invoke(sfv, ['test.sfv'])
        
        # Verify - should exit with error code due to failed verification
        assert result.exit_code == 1
        mock_console_instance.print_verification_results.assert_called_once()
    
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_sfv_verify_parse_error(self, mock_console, mock_sfv_manager):
        """Test SFV verification with parse error."""
        # Setup mocks
        mock_sfv_instance = Mock()
        mock_sfv_instance.verify_sfv_file.side_effect = SFVParseError("test.sfv", reason="Invalid SFV format")
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_console_instance = Mock()
        mock_console.return_value = mock_console_instance
        
        # Run command
        with self.runner.isolated_filesystem():
            Path('test.sfv').write_text('invalid sfv content\n')
            
            result = self.runner.invoke(sfv, ['test.sfv'])
        
        # Verify
        assert result.exit_code == 1
        # The SFVParseError will format the message as "SFV parse error in 'test.sfv': Invalid SFV format"
        mock_console_instance.print_error.assert_called_with(
            "SFV parsing error: SFV parse error in 'test.sfv': Invalid SFV format"
        )
    
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_sfv_verify_file_not_found(self, mock_console, mock_sfv_manager):
        """Test SFV verification with file not found error."""
        # Setup mocks
        mock_sfv_instance = Mock()
        mock_sfv_instance.verify_sfv_file.side_effect = FileNotFoundError("test.sfv")
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_console_instance = Mock()
        mock_console.return_value = mock_console_instance
        
        # Run command
        with self.runner.isolated_filesystem():
            Path('test.sfv').write_text('video.mkv ABCD1234\n')
            
            result = self.runner.invoke(sfv, ['test.sfv'])
        
        # Verify
        assert result.exit_code == 1
        mock_console_instance.print_error.assert_called_with("File not found: 'test.sfv'")
    
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_sfv_verify_with_options(self, mock_console, mock_sfv_manager):
        """Test SFV verification with various options."""
        # Setup mocks
        mock_result = VerificationResult(
            filepath=Path('video.mkv'),
            expected_crc32='ABCD1234',
            actual_crc32='ABCD1234',
            status=VerificationStatus.PASS
        )
        
        mock_sfv_instance = Mock()
        mock_sfv_instance.verify_sfv_file.return_value = [mock_result]
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_console_instance = Mock()
        mock_console.return_value = mock_console_instance
        
        # Test with quiet option
        with self.runner.isolated_filesystem():
            Path('test.sfv').write_text('video.mkv ABCD1234\n')
            
            result = self.runner.invoke(sfv, ['--quiet', 'test.sfv'])
            assert result.exit_code == 0
            
            # Verify console was called with quiet=True
            args, kwargs = mock_console_instance.print_verification_results.call_args
            assert kwargs['quiet'] is True
        
        # Test with verbose option
        with self.runner.isolated_filesystem():
            Path('test.sfv').write_text('video.mkv ABCD1234\n')
            
            result = self.runner.invoke(sfv, ['--verbose', 'test.sfv'])
            assert result.exit_code == 0
            
            # Verify console was called with verbose=True
            args, kwargs = mock_console_instance.print_verification_results.call_args
            assert kwargs['verbose'] is True
    
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_sfv_verify_continue_on_error(self, mock_console, mock_sfv_manager):
        """Test SFV verification with continue on error option."""
        # Setup mocks - mix of error and success results
        mock_results = [
            VerificationResult(
                filepath=Path('video1.mkv'),
                expected_crc32='ABCD1234',
                actual_crc32=None,
                status=VerificationStatus.ERROR,
                error_message="File not found"
            ),
            VerificationResult(
                filepath=Path('video2.mkv'),
                expected_crc32='EF125678',
                actual_crc32='EF125678',
                status=VerificationStatus.PASS
            )
        ]
        
        mock_sfv_instance = Mock()
        mock_sfv_instance.verify_sfv_file.return_value = mock_results
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_console_instance = Mock()
        mock_console.return_value = mock_console_instance
        
        # Test without continue - should stop on error
        with self.runner.isolated_filesystem():
            Path('test.sfv').write_text('video1.mkv ABCD1234\nvideo2.mkv EF125678\n')
            
            result = self.runner.invoke(sfv, ['test.sfv'])
            assert result.exit_code == 1
            
            # Should show error message about using --continue
            mock_console_instance.print_error.assert_called()
        
        # Test with continue - should process all files
        with self.runner.isolated_filesystem():
            Path('test.sfv').write_text('video1.mkv ABCD1234\nvideo2.mkv EF125678\n')
            
            result = self.runner.invoke(sfv, ['--continue', 'test.sfv'])
            assert result.exit_code == 1  # Still exit with error due to failed verification
            
            # Should show verification results
            mock_console_instance.print_verification_results.assert_called()
    
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_sfv_verify_no_results(self, mock_console, mock_sfv_manager):
        """Test SFV verification when no files found in SFV."""
        # Setup mocks
        mock_sfv_instance = Mock()
        mock_sfv_instance.verify_sfv_file.return_value = []
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_console_instance = Mock()
        mock_console.return_value = mock_console_instance
        
        # Run command
        with self.runner.isolated_filesystem():
            Path('test.sfv').write_text('; Empty SFV file\n')
            
            result = self.runner.invoke(sfv, ['test.sfv'])
        
        # Verify
        assert result.exit_code == 1
        mock_console_instance.print_error.assert_called_with("No files found in SFV file.")
    
    def test_sfv_verify_nonexistent_file(self):
        """Test SFV verification with nonexistent SFV file."""
        # Run command with nonexistent file
        result = self.runner.invoke(sfv, ['nonexistent.sfv'])
        
        # Verify - Click should handle this with path validation
        assert result.exit_code != 0
        assert 'does not exist' in result.output or 'No such file' in result.output
    



class TestVerifyCommandIntegration:
    """Integration tests for verify commands."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
    
    def test_verify_commands_available(self):
        """Test that verify commands are properly registered."""
        result = self.runner.invoke(verify, ['--help'])
        
        assert result.exit_code == 0
        assert 'filename' in result.output
        assert 'sfv' in result.output
    
    def test_filename_command_help(self):
        """Test filename command help."""
        result = self.runner.invoke(filename, ['--help'])
        
        assert result.exit_code == 0
        assert 'Verify CRC32 checksums embedded in filenames' in result.output
        assert '--quiet' in result.output
        assert '--verbose' in result.output
        assert '--continue' in result.output
        assert '--unsafe-patterns' in result.output
    
    def test_sfv_command_help(self):
        """Test SFV command help."""
        result = self.runner.invoke(sfv, ['--help'])
        
        assert result.exit_code == 0
        assert 'Verify all files listed in an SFV file' in result.output
        assert '--quiet' in result.output
        assert '--verbose' in result.output
        assert '--continue' in result.output