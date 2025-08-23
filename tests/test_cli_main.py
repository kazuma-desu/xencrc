"""Tests for main CLI application."""

import pytest
import click
from pathlib import Path
from click.testing import CliRunner
from unittest.mock import patch, MagicMock

from src.xencrc.cli.main import cli
from src.xencrc import __version__


class TestMainCLI:
    """Test cases for the main CLI application."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
    
    def test_cli_help(self):
        """Test main CLI help output."""
        result = self.runner.invoke(cli, ['--help'])
        
        assert result.exit_code == 0
        assert "XenCRC - Manage CRC32 checksums in filenames and SFV files" in result.output
        assert "A comprehensive command-line tool" in result.output
        assert "--recursive" in result.output
        assert "--exclude" in result.output
        assert "--version" in result.output
        assert "edit" in result.output
        assert "verify" in result.output
        assert "sfv" in result.output
    
    def test_cli_version(self):
        """Test version information display."""
        result = self.runner.invoke(cli, ['--version'])
        
        assert result.exit_code == 0
        assert __version__ in result.output
    
    def test_cli_subcommands_available(self):
        """Test that all subcommands are properly registered."""
        result = self.runner.invoke(cli, ['--help'])
        
        assert result.exit_code == 0
        assert "edit" in result.output
        assert "verify" in result.output
        assert "sfv" in result.output
    
    def test_cli_global_options_help(self):
        """Test that global options are documented in help."""
        result = self.runner.invoke(cli, ['--help'])
        
        assert result.exit_code == 0
        assert "Process directories recursively" in result.output
        assert "Exclude patterns" in result.output
        assert "Examples:" in result.output
        assert "xencrc --recursive edit add" in result.output
        assert "xencrc --exclude" in result.output


class TestGlobalOptions:
    """Test cases for global CLI options."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
    
    @patch('src.xencrc.cli.edit.expand_file_patterns')
    @patch('src.xencrc.cli.edit.FilenameManager')
    def test_recursive_option_propagation(self, mock_manager, mock_expand):
        """Test that --recursive option is passed to subcommands."""
        # Setup mocks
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
    
    @patch('src.xencrc.cli.edit.expand_file_patterns')
    @patch('src.xencrc.cli.edit.FilenameManager')
    def test_exclude_option_propagation(self, mock_manager, mock_expand):
        """Test that --exclude options are passed to subcommands."""
        # Setup mocks
        mock_expand.return_value = []
        mock_manager.return_value = MagicMock()
        
        # Run command with global exclude options
        result = self.runner.invoke(cli, [
            '--exclude', '*.tmp',
            '--exclude', '*.bak',
            'edit', 'add', 'test.txt'
        ])
        
        # Verify expand_file_patterns was called with exclude patterns
        mock_expand.assert_called_once()
        args, kwargs = mock_expand.call_args
        assert kwargs.get('exclude_patterns') == ['*.tmp', '*.bak']
    
    @patch('src.xencrc.cli.edit.expand_file_patterns')
    @patch('src.xencrc.cli.edit.FilenameManager')
    def test_combined_global_options(self, mock_manager, mock_expand):
        """Test combining multiple global options."""
        # Setup mocks
        mock_expand.return_value = []
        mock_manager.return_value = MagicMock()
        
        # Run command with both recursive and exclude options
        result = self.runner.invoke(cli, [
            '--recursive',
            '--exclude', '*.tmp',
            '--exclude', '*.log',
            'edit', 'add', 'test.txt'
        ])
        
        # Verify both options are passed correctly
        mock_expand.assert_called_once()
        args, kwargs = mock_expand.call_args
        assert kwargs.get('recursive') is True
        assert kwargs.get('exclude_patterns') == ['*.tmp', '*.log']
    
    @patch('src.xencrc.cli.verify.expand_file_patterns')
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.PatternManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_global_options_with_verify_command(self, mock_console, mock_pattern_manager,
                                              mock_sfv_manager, mock_expand):
        """Test global options work with verify commands."""
        # Setup mocks
        mock_expand.return_value = []
        mock_sfv_manager.return_value = MagicMock()
        mock_pattern_manager.return_value = MagicMock()
        mock_console.return_value = MagicMock()
        
        # Run verify command with global options
        result = self.runner.invoke(cli, [
            '--recursive',
            '--exclude', '*.tmp',
            'verify', 'filename', 'test.txt'
        ])
        
        # Verify options are propagated to verify command
        mock_expand.assert_called_once()
        args, kwargs = mock_expand.call_args
        assert kwargs.get('recursive') is True
        assert kwargs.get('exclude_patterns') == ['*.tmp']
    
    @patch('src.xencrc.cli.sfv.expand_file_patterns')
    @patch('src.xencrc.cli.sfv.SFVManager')
    @patch('src.xencrc.cli.sfv.RichConsole')
    def test_global_options_with_sfv_command(self, mock_console, mock_sfv_manager, mock_expand):
        """Test global options work with SFV commands."""
        # Setup mocks
        mock_expand.return_value = []
        mock_sfv_manager.return_value = MagicMock()
        mock_console.return_value = MagicMock()
        
        # Run SFV command with global options
        result = self.runner.invoke(cli, [
            '--recursive',
            '--exclude', '*.bak',
            'sfv', 'create', 'test.txt'
        ])
        
        # Verify options are propagated to SFV command
        mock_expand.assert_called_once()
        args, kwargs = mock_expand.call_args
        assert kwargs.get('recursive') is True
        assert kwargs.get('exclude_patterns') == ['*.bak']


class TestCLIContextHandling:
    """Test cases for CLI context management."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
    
    def test_context_object_creation(self):
        """Test that context object is properly created by checking subcommand behavior."""
        # Test that global options are properly passed to subcommands
        # We'll use mocking to verify the context is set up correctly
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = []
                mock_manager.return_value = MagicMock()
                
                # Run command with no global options
                result = self.runner.invoke(cli, ['edit', 'add', 'test.txt'])
                
                # Verify expand_file_patterns was called with default values
                mock_expand.assert_called_once()
                args, kwargs = mock_expand.call_args
                assert kwargs.get('recursive') is False
                assert kwargs.get('exclude_patterns') == []
    
    def test_context_with_options(self):
        """Test context with global options set."""
        # Test that global options are properly passed to subcommands
        with patch('src.xencrc.cli.edit.expand_file_patterns') as mock_expand:
            with patch('src.xencrc.cli.edit.FilenameManager') as mock_manager:
                mock_expand.return_value = []
                mock_manager.return_value = MagicMock()
                
                # Run command with global options
                result = self.runner.invoke(cli, [
                    '--recursive',
                    '--exclude', 'pattern1',
                    '--exclude', 'pattern2',
                    'edit', 'add', 'test.txt'
                ])
                
                # Verify expand_file_patterns was called with correct values
                mock_expand.assert_called_once()
                args, kwargs = mock_expand.call_args
                assert kwargs.get('recursive') is True
                assert kwargs.get('exclude_patterns') == ['pattern1', 'pattern2']


class TestCLIIntegration:
    """Integration tests for the complete CLI application."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
    
    @patch('src.xencrc.cli.edit.expand_file_patterns')
    @patch('src.xencrc.cli.edit.FilenameManager')
    def test_edit_add_integration(self, mock_manager, mock_expand):
        """Test complete edit add workflow through main CLI."""
        # Setup mocks
        test_file = Path("test.txt")
        mock_expand.return_value = [test_file]
        
        from src.xencrc.core.models import FileOperation, OperationType
        operation = FileOperation(
            original_path=test_file,
            new_path=test_file.parent / 'test[ABCD1234].txt',
            operation_type=OperationType.ADD_CRC32,
            dry_run=True
        )
        
        mock_instance = MagicMock()
        mock_instance.add_crc32_to_filename.return_value = operation
        mock_manager.return_value = mock_instance
        
        # Run edit add command through main CLI
        result = self.runner.invoke(cli, [
            'edit', 'add', '--dry-run', str(test_file)
        ])
        
        assert result.exit_code == 0
        assert "test.txt" in result.output
    
    @patch('src.xencrc.cli.verify.expand_file_patterns')
    @patch('src.xencrc.cli.verify.SFVManager')
    @patch('src.xencrc.cli.verify.PatternManager')
    @patch('src.xencrc.cli.verify.RichConsole')
    def test_verify_filename_integration(self, mock_console, mock_pattern_manager,
                                       mock_sfv_manager, mock_expand):
        """Test complete verify filename workflow through main CLI."""
        # Setup mocks
        test_file = Path("test[3610A686].txt")
        mock_expand.return_value = [test_file]
        
        from src.xencrc.core.models import VerificationResult, VerificationStatus
        mock_result = VerificationResult(
            filepath=test_file,
            expected_crc32='3610A686',
            actual_crc32='3610A686',
            status=VerificationStatus.PASS
        )
        
        mock_sfv_instance = MagicMock()
        mock_sfv_instance.verify_filename_crc32.return_value = [mock_result]
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_console_instance = MagicMock()
        mock_console.return_value = mock_console_instance
        
        # Run verify filename command through main CLI
        result = self.runner.invoke(cli, [
            'verify', 'filename', str(test_file)
        ])
        
        assert result.exit_code == 0
        mock_sfv_instance.verify_filename_crc32.assert_called_once()
    
    @patch('src.xencrc.cli.sfv.expand_file_patterns')
    @patch('src.xencrc.cli.sfv.SFVManager')
    @patch('src.xencrc.cli.sfv.RichConsole')
    def test_sfv_create_integration(self, mock_console, mock_sfv_manager, mock_expand):
        """Test SFV create command integration through main CLI."""
        # Setup mocks
        file1 = Path("file1.txt")
        file2 = Path("file2.txt")
        mock_expand.return_value = [file1, file2]
        
        mock_sfv_instance = MagicMock()
        mock_sfv_instance.generate_default_sfv_name.return_value = Path("files.sfv")
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_console_instance = MagicMock()
        mock_console.return_value = mock_console_instance
        
        # Run SFV create command through main CLI
        result = self.runner.invoke(cli, [
            'sfv', 'create', str(file1), str(file2)
        ])
        
        # The command should be invoked and reach the SFV manager
        mock_expand.assert_called_once()
        mock_sfv_manager.assert_called_once()
    
    @patch('src.xencrc.cli.sfv.expand_file_patterns')
    @patch('src.xencrc.cli.sfv.SFVManager')
    @patch('src.xencrc.cli.sfv.RichConsole')
    def test_recursive_workflow_integration(self, mock_console, mock_sfv_manager, mock_expand):
        """Test recursive processing workflow through main CLI."""
        # Setup mocks
        file1 = Path("file1.txt")
        file2 = Path("subdir/file2.txt")
        mock_expand.return_value = [file1, file2]
        
        mock_sfv_instance = MagicMock()
        mock_sfv_instance.generate_default_sfv_name.return_value = Path("files.sfv")
        mock_sfv_manager.return_value = mock_sfv_instance
        
        mock_console_instance = MagicMock()
        mock_console.return_value = mock_console_instance
        
        # Run recursive SFV create
        result = self.runner.invoke(cli, [
            '--recursive',
            'sfv', 'create', '*.txt'
        ])
        
        # Verify expand_file_patterns was called with recursive=True
        mock_expand.assert_called_once()
        args, kwargs = mock_expand.call_args
        assert kwargs.get('recursive') is True
    
    def test_exclude_patterns_integration(self):
        """Test exclude patterns workflow through main CLI."""
        with self.runner.isolated_filesystem():
            # Create test files
            Path('include.txt').write_text('test content for include')
            Path('exclude.tmp').write_text('test content for exclude')
            Path('exclude.bak').write_text('test content for backup')
            
            # Run SFV create with exclude patterns
            result = self.runner.invoke(cli, [
                '--exclude', '*.tmp',
                '--exclude', '*.bak',
                'sfv', 'create', '*'
            ])
            
            assert result.exit_code == 0
            
            # Verify SFV file was created and only includes the .txt file
            sfv_files = list(Path('.').glob('*.sfv'))
            assert len(sfv_files) == 1
            
            sfv_content = sfv_files[0].read_text()
            assert 'include.txt' in sfv_content
            assert 'exclude.tmp' not in sfv_content
            assert 'exclude.bak' not in sfv_content


class TestCLIErrorHandling:
    """Test error handling in the main CLI application."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
    
    def test_invalid_subcommand(self):
        """Test handling of invalid subcommands."""
        result = self.runner.invoke(cli, ['invalid-command'])
        
        assert result.exit_code != 0
        assert "No such command" in result.output or "Usage:" in result.output
    
    def test_missing_required_arguments(self):
        """Test handling of missing required arguments."""
        result = self.runner.invoke(cli, ['edit', 'add'])
        
        assert result.exit_code != 0
        assert "Missing argument" in result.output or "Usage:" in result.output
    
    def test_invalid_option_values(self):
        """Test handling of invalid option values."""
        result = self.runner.invoke(cli, [
            'edit', 'add', '--position', 'invalid-position', 'test.txt'
        ])
        
        assert result.exit_code != 0
        assert "Invalid value" in result.output or "Usage:" in result.output
    
    def test_help_for_subcommands(self):
        """Test that help is available for all subcommands."""
        # Test edit help
        result = self.runner.invoke(cli, ['edit', '--help'])
        assert result.exit_code == 0
        assert "Modify CRC32 checksums" in result.output
        
        # Test verify help
        result = self.runner.invoke(cli, ['verify', '--help'])
        assert result.exit_code == 0
        assert "Verify checksums" in result.output
        
        # Test sfv help
        result = self.runner.invoke(cli, ['sfv', '--help'])
        assert result.exit_code == 0
        assert "SFV file operations" in result.output


class TestCLIExamples:
    """Test the examples shown in CLI help."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
    
    def test_help_examples_syntax(self):
        """Test that help examples use correct syntax."""
        result = self.runner.invoke(cli, ['--help'])
        
        assert result.exit_code == 0
        
        # Check that examples are present and use correct command structure
        help_text = result.output
        assert "xencrc --recursive edit add" in help_text
        assert "xencrc --exclude" in help_text
        assert "sfv create" in help_text or "create *" in help_text
        
        # Verify examples don't contain syntax errors
        lines = help_text.split('\n')
        example_lines = [line.strip() for line in lines if line.strip().startswith('xencrc')]
        
        for example in example_lines:
            # Basic syntax check - should start with xencrc and have valid structure
            assert example.startswith('xencrc')
            # Should not have obvious syntax errors
            assert not example.endswith('--')
            assert '--' not in example or example.count('--') >= 1


class TestCLIDocumentation:
    """Test CLI documentation and help text."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()
    
    def test_main_help_completeness(self):
        """Test that main help contains all necessary information."""
        result = self.runner.invoke(cli, ['--help'])
        
        assert result.exit_code == 0
        help_text = result.output
        
        # Check for essential sections
        assert "Usage:" in help_text
        assert "Options:" in help_text
        assert "Commands:" in help_text
        
        # Check for global options documentation
        assert "--recursive" in help_text
        assert "--exclude" in help_text
        assert "--version" in help_text
        assert "--help" in help_text
        
        # Check for command descriptions
        assert "edit" in help_text
        assert "verify" in help_text
        assert "sfv" in help_text
    
    def test_subcommand_help_consistency(self):
        """Test that subcommand help is consistent and complete."""
        subcommands = ['edit', 'verify', 'sfv']
        
        for subcommand in subcommands:
            result = self.runner.invoke(cli, [subcommand, '--help'])
            assert result.exit_code == 0
            
            help_text = result.output
            assert "Usage:" in help_text
            assert "Options:" in help_text
            
            # Each subcommand should have its own subcommands or clear description
            if subcommand in ['edit', 'verify', 'sfv']:
                assert "Commands:" in help_text or len(help_text.split('\n')) > 10
    
    def test_version_information(self):
        """Test version information is properly displayed."""
        result = self.runner.invoke(cli, ['--version'])
        
        assert result.exit_code == 0
        assert __version__ in result.output
        
        # Version should be in semantic versioning format
        version_parts = __version__.split('.')
        assert len(version_parts) >= 2  # At least major.minor
        assert all(part.isdigit() for part in version_parts[:2])  # Major and minor should be numeric