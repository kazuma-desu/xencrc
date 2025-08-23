"""Tests for edit CLI commands."""

import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest
from click.testing import CliRunner

from src.xencrc.cli.edit import edit
from src.xencrc.cli.main import cli
from src.xencrc.core.models import FileOperation, OperationType
from src.xencrc.utils.exceptions import FileNotFoundError, FileAccessError


class TestEditAddCommand:
    """Test cases for the 'edit add' command."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
        self.temp_dir = None
    
    def teardown_method(self):
        """Clean up test fixtures."""
        if self.temp_dir:
            self.temp_dir.cleanup()
    
    def create_temp_files(self, filenames):
        """Create temporary files for testing."""
        self.temp_dir = tempfile.TemporaryDirectory()
        temp_path = Path(self.temp_dir.name)
        
        files = []
        for filename in filenames:
            file_path = temp_path / filename
            file_path.write_text("test content")
            files.append(file_path)
        
        return files, temp_path
    
    def test_add_basic_functionality(self):
        """Test basic add functionality with default options."""
        files, temp_path = self.create_temp_files(['test.txt'])
        
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                # Setup mocks
                mock_expand.return_value = files
                mock_instance = MagicMock()
                mock_manager.return_value = mock_instance
                
                operation = FileOperation(
                    original_path=files[0],
                    new_path=files[0].parent / 'test[ABCD1234].txt',
                    operation_type=OperationType.ADD_CRC32,
                    dry_run=True
                )
                mock_instance.add_crc32_to_filename.return_value = operation
                mock_instance.execute_operation.return_value = True
                
                # Run command
                result = self.runner.invoke(edit, ['add', '--dry-run', str(files[0])])
                
                # Assertions
                assert result.exit_code == 0
                mock_expand.assert_called_once()
                mock_instance.add_crc32_to_filename.assert_called_once_with(
                    files[0],
                    position='before-ext',
                    format_template='[{crc}]',
                    force=False
                )
    
    def test_add_with_custom_format(self):
        """Test add command with custom format template."""
        files, temp_path = self.create_temp_files(['video.mkv'])
        
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = files
                mock_instance = MagicMock()
                mock_manager.return_value = mock_instance
                
                operation = FileOperation(
                    original_path=files[0],
                    new_path=files[0].parent / 'video(ABCD1234).mkv',
                    operation_type=OperationType.ADD_CRC32,
                    dry_run=True
                )
                mock_instance.add_crc32_to_filename.return_value = operation
                
                # Run command with custom format
                result = self.runner.invoke(edit, [
                    'add', '--format', '({crc})', '--dry-run', str(files[0])
                ])
                
                assert result.exit_code == 0
                mock_instance.add_crc32_to_filename.assert_called_once_with(
                    files[0],
                    position='before-ext',
                    format_template='({crc})',
                    force=False
                )
    
    def test_add_with_position_end(self):
        """Test add command with position at end."""
        files, temp_path = self.create_temp_files(['document.pdf'])
        
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = files
                mock_instance = MagicMock()
                mock_manager.return_value = mock_instance
                
                operation = FileOperation(
                    original_path=files[0],
                    new_path=files[0].parent / 'document.pdf[ABCD1234]',
                    operation_type=OperationType.ADD_CRC32,
                    dry_run=True
                )
                mock_instance.add_crc32_to_filename.return_value = operation
                
                # Run command with position end
                result = self.runner.invoke(edit, [
                    'add', '--position', 'end', '--dry-run', str(files[0])
                ])
                
                assert result.exit_code == 0
                mock_instance.add_crc32_to_filename.assert_called_once_with(
                    files[0],
                    position='end',
                    format_template='[{crc}]',
                    force=False
                )
    
    def test_add_with_force_flag(self):
        """Test add command with force flag."""
        files, temp_path = self.create_temp_files(['existing[12345678].txt'])
        
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = files
                mock_instance = MagicMock()
                mock_manager.return_value = mock_instance
                
                operation = FileOperation(
                    original_path=files[0],
                    new_path=files[0].parent / 'existing[ABCD1234].txt',
                    operation_type=OperationType.ADD_CRC32,
                    dry_run=True
                )
                mock_instance.add_crc32_to_filename.return_value = operation
                
                # Run command with force
                result = self.runner.invoke(edit, [
                    'add', '--force', '--dry-run', str(files[0])
                ])
                
                assert result.exit_code == 0
                mock_instance.add_crc32_to_filename.assert_called_once_with(
                    files[0],
                    position='before-ext',
                    format_template='[{crc}]',
                    force=True
                )
    
    def test_add_with_unsafe_patterns(self):
        """Test add command with unsafe patterns enabled."""
        files, temp_path = self.create_temp_files(['test.txt'])
        
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = files
                mock_manager_class = mock_manager
                mock_instance = MagicMock()
                mock_manager_class.return_value = mock_instance
                
                operation = FileOperation(
                    original_path=files[0],
                    new_path=files[0].parent / 'test[ABCD1234].txt',
                    operation_type=OperationType.ADD_CRC32,
                    dry_run=True
                )
                mock_instance.add_crc32_to_filename.return_value = operation
                
                # Run command with unsafe patterns
                result = self.runner.invoke(edit, [
                    'add', '--unsafe-patterns', '--dry-run', str(files[0])
                ])
                
                assert result.exit_code == 0
                # Verify FilenameManager was initialized with unsafe patterns
                mock_manager_class.assert_called_once_with(allow_unsafe_patterns=True)
    
    def test_add_no_files_found(self):
        """Test add command when no files match patterns."""
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            mock_expand.return_value = []
            
            result = self.runner.invoke(edit, ['add', 'nonexistent*.txt'])
            
            assert result.exit_code == 1
            assert "No files found" in result.output
    
    def test_add_file_access_error(self):
        """Test add command with file access errors."""
        files, temp_path = self.create_temp_files(['test.txt'])
        
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = files
                mock_instance = MagicMock()
                mock_manager.return_value = mock_instance
                
                # Simulate file access error
                mock_instance.add_crc32_to_filename.side_effect = FileAccessError("Permission denied")
                
                result = self.runner.invoke(edit, ['add', '--dry-run', str(files[0])])
                
                assert result.exit_code == 1
                assert "Permission denied" in result.output
    
    def test_add_execution_without_dry_run(self):
        """Test add command execution without dry-run flag."""
        files, temp_path = self.create_temp_files(['test.txt'])
        
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = files
                mock_instance = MagicMock()
                mock_manager.return_value = mock_instance
                
                operation = FileOperation(
                    original_path=files[0],
                    new_path=files[0].parent / 'test[ABCD1234].txt',
                    operation_type=OperationType.ADD_CRC32,
                    dry_run=False
                )
                mock_instance.add_crc32_to_filename.return_value = operation
                mock_instance.execute_operation.return_value = True
                
                # Run command without dry-run
                result = self.runner.invoke(edit, ['add', str(files[0])])
                
                assert result.exit_code == 0
                mock_instance.execute_operation.assert_called_once_with(operation)
                assert "Successfully processed 1 of 1 files" in result.output


class TestEditRemoveCommand:
    """Test cases for the 'edit remove' command."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
        self.temp_dir = None
    
    def teardown_method(self):
        """Clean up test fixtures."""
        if self.temp_dir:
            self.temp_dir.cleanup()
    
    def create_temp_files(self, filenames):
        """Create temporary files for testing."""
        self.temp_dir = tempfile.TemporaryDirectory()
        temp_path = Path(self.temp_dir.name)
        
        files = []
        for filename in filenames:
            file_path = temp_path / filename
            file_path.write_text("test content")
            files.append(file_path)
        
        return files, temp_path
    
    def test_remove_basic_functionality(self):
        """Test basic remove functionality."""
        files, temp_path = self.create_temp_files(['test[ABCD1234].txt'])
        
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = files
                mock_instance = MagicMock()
                mock_manager.return_value = mock_instance
                
                operation = FileOperation(
                    original_path=files[0],
                    new_path=files[0].parent / 'test.txt',
                    operation_type=OperationType.REMOVE_CRC32,
                    dry_run=True
                )
                mock_instance.remove_crc32_from_filename.return_value = operation
                
                # Run command
                result = self.runner.invoke(edit, ['remove', '--dry-run', str(files[0])])
                
                assert result.exit_code == 0
                mock_instance.remove_crc32_from_filename.assert_called_once_with(
                    files[0],
                    custom_pattern=None,
                    remove_all=False
                )
    
    def test_remove_with_custom_pattern(self):
        """Test remove command with custom pattern."""
        files, temp_path = self.create_temp_files(['video(ABCD1234).mkv'])
        
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = files
                mock_instance = MagicMock()
                mock_manager.return_value = mock_instance
                
                operation = FileOperation(
                    original_path=files[0],
                    new_path=files[0].parent / 'video.mkv',
                    operation_type=OperationType.REMOVE_CRC32,
                    dry_run=True
                )
                mock_instance.remove_crc32_from_filename.return_value = operation
                
                # Run command with custom pattern
                custom_pattern = r'\(([A-F0-9]{8})\)'
                result = self.runner.invoke(edit, [
                    'remove', '--pattern', custom_pattern, '--dry-run', str(files[0])
                ])
                
                assert result.exit_code == 0
                mock_instance.remove_crc32_from_filename.assert_called_once_with(
                    files[0],
                    custom_pattern=custom_pattern,
                    remove_all=False
                )
    
    def test_remove_with_all_flag(self):
        """Test remove command with --all flag."""
        files, temp_path = self.create_temp_files(['test[ABCD1234](EFGH5678).txt'])
        
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = files
                mock_instance = MagicMock()
                mock_manager.return_value = mock_instance
                
                operation = FileOperation(
                    original_path=files[0],
                    new_path=files[0].parent / 'test.txt',
                    operation_type=OperationType.REMOVE_CRC32,
                    dry_run=True
                )
                mock_instance.remove_crc32_from_filename.return_value = operation
                
                # Run command with --all flag
                result = self.runner.invoke(edit, [
                    'remove', '--all', '--dry-run', str(files[0])
                ])
                
                assert result.exit_code == 0
                mock_instance.remove_crc32_from_filename.assert_called_once_with(
                    files[0],
                    custom_pattern=None,
                    remove_all=True
                )
    
    def test_remove_with_unsafe_patterns(self):
        """Test remove command with unsafe patterns enabled."""
        files, temp_path = self.create_temp_files(['test_ABCD1234_.txt'])
        
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = files
                mock_manager_class = mock_manager
                mock_instance = MagicMock()
                mock_manager_class.return_value = mock_instance
                
                operation = FileOperation(
                    original_path=files[0],
                    new_path=files[0].parent / 'test.txt',
                    operation_type=OperationType.REMOVE_CRC32,
                    dry_run=True
                )
                mock_instance.remove_crc32_from_filename.return_value = operation
                
                # Run command with unsafe patterns
                result = self.runner.invoke(edit, [
                    'remove', '--unsafe-patterns', '--dry-run', str(files[0])
                ])
                
                assert result.exit_code == 0
                # Verify FilenameManager was initialized with unsafe patterns
                mock_manager_class.assert_called_once_with(allow_unsafe_patterns=True)
    
    def test_remove_no_crc32_found(self):
        """Test remove command when no CRC32 patterns are found."""
        files, temp_path = self.create_temp_files(['plain_file.txt'])
        
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = files
                mock_instance = MagicMock()
                mock_manager.return_value = mock_instance
                
                # Return no-op operation (same path)
                operation = FileOperation(
                    original_path=files[0],
                    new_path=files[0],  # Same path = no-op
                    operation_type=OperationType.REMOVE_CRC32,
                    dry_run=True
                )
                mock_instance.remove_crc32_from_filename.return_value = operation
                
                result = self.runner.invoke(edit, ['remove', '--dry-run', str(files[0])])
                
                assert result.exit_code == 0
                assert "Skipped 1 files with no CRC32 patterns found" in result.output
    
    def test_remove_execution_without_dry_run(self):
        """Test remove command execution without dry-run flag."""
        files, temp_path = self.create_temp_files(['test[ABCD1234].txt'])
        
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = files
                mock_instance = MagicMock()
                mock_manager.return_value = mock_instance
                
                operation = FileOperation(
                    original_path=files[0],
                    new_path=files[0].parent / 'test.txt',
                    operation_type=OperationType.REMOVE_CRC32,
                    dry_run=False
                )
                mock_instance.remove_crc32_from_filename.return_value = operation
                mock_instance.execute_operation.return_value = True
                
                # Run command without dry-run
                result = self.runner.invoke(edit, ['remove', str(files[0])])
                
                assert result.exit_code == 0
                mock_instance.execute_operation.assert_called_once_with(operation)
                assert "Successfully processed 1 of 1 files" in result.output


class TestEditCommandIntegration:
    """Integration tests for edit commands with global options."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
    
    def test_edit_with_global_recursive_option(self):
        """Test edit commands with global --recursive option."""
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = []
                mock_manager.return_value = MagicMock()
                
                # Run command with global recursive option
                result = self.runner.invoke(cli, [
                    '--recursive', 'edit', 'add', 'test.txt'
                ])
                
                # Verify expand_file_patterns was called with recursive=True
                mock_expand.assert_called_once()
                args, kwargs = mock_expand.call_args
                assert kwargs.get('recursive') is True
    
    def test_edit_with_global_exclude_option(self):
        """Test edit commands with global --exclude option."""
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = []
                mock_manager.return_value = MagicMock()
                
                # Run command with global exclude options
                result = self.runner.invoke(cli, [
                    '--exclude', '*.tmp', '--exclude', '*.bak',
                    'edit', 'add', 'test.txt'
                ])
                
                # Verify expand_file_patterns was called with exclude patterns
                mock_expand.assert_called_once()
                args, kwargs = mock_expand.call_args
                assert kwargs.get('exclude_patterns') == ['*.tmp', '*.bak']
    
    def test_edit_command_help(self):
        """Test help output for edit commands."""
        # Test main edit help
        result = self.runner.invoke(edit, ['--help'])
        assert result.exit_code == 0
        assert "Modify CRC32 checksums in filenames" in result.output
        
        # Test add subcommand help
        result = self.runner.invoke(edit, ['add', '--help'])
        assert result.exit_code == 0
        assert "Add CRC32 checksums to filenames" in result.output
        
        # Test remove subcommand help
        result = self.runner.invoke(edit, ['remove', '--help'])
        assert result.exit_code == 0
        assert "Remove CRC32 checksums from filenames" in result.output