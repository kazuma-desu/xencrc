"""
Integration tests for application entry point and startup.

Tests the main entry point functionality including signal handling,
configuration loading, cleanup operations, and error handling.
"""

import os
import signal
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

import pytest

from xencrc.__main__ import (
    main,
    setup_signal_handlers,
    setup_logging,
    load_configuration,
    register_cleanup_handler,
    register_temp_file,
    unregister_temp_file,
    cleanup_temp_files,
    cleanup_handlers,
    signal_handler,
)
from xencrc.utils.exceptions import ConfigurationError


class TestConfigurationLoading:
    """Test configuration loading from various sources."""
    
    def test_default_configuration(self):
        """Test that default configuration values are loaded correctly."""
        with patch.dict(os.environ, {}, clear=True):
            config = load_configuration()
            
            assert config['chunk_size'] == 65536
            assert config['max_parallel_files'] == 4
            assert config['default_crc_format'] == '[{crc}]'
            assert config['default_position'] == 'before-ext'
            assert config['use_colors'] is True
            assert config['show_progress'] is True
            assert config['follow_symlinks'] is False
            assert config['max_file_size'] is None
            assert config['allow_unsafe_patterns'] is False
            assert config['backup_on_modify'] is False
    
    def test_environment_variable_configuration(self):
        """Test configuration loading from environment variables."""
        env_vars = {
            'XENCRC_CHUNK_SIZE': '32768',
            'XENCRC_MAX_PARALLEL': '8',
            'XENCRC_CRC_FORMAT': '({crc})',
            'XENCRC_POSITION': 'end',
            'XENCRC_USE_COLORS': 'false',
            'XENCRC_SHOW_PROGRESS': 'no',
            'XENCRC_FOLLOW_SYMLINKS': 'true',
            'XENCRC_MAX_FILE_SIZE': '1048576',
            'XENCRC_UNSAFE_PATTERNS': '1',
            'XENCRC_BACKUP_ON_MODIFY': 'yes',
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = load_configuration()
            
            assert config['chunk_size'] == 32768
            assert config['max_parallel_files'] == 8
            assert config['default_crc_format'] == '({crc})'
            assert config['default_position'] == 'end'
            assert config['use_colors'] is False
            assert config['show_progress'] is False
            assert config['follow_symlinks'] is True
            assert config['max_file_size'] == 1048576
            assert config['allow_unsafe_patterns'] is True
            assert config['backup_on_modify'] is True
    
    def test_config_file_loading(self, tmp_path):
        """Test configuration loading from config file."""
        config_file = tmp_path / '.xencrc.conf'
        config_content = """
# XenCRC Configuration
chunk_size=16384
max_parallel_files=2
default_crc_format={crc}
default_position=end
use_colors=false
show_progress=true
follow_symlinks=true
max_file_size=2097152
allow_unsafe_patterns=true
backup_on_modify=false
"""
        config_file.write_text(config_content)
        
        with patch('pathlib.Path.cwd', return_value=tmp_path):
            with patch.dict(os.environ, {}, clear=True):
                config = load_configuration()
                
                assert config['chunk_size'] == 16384
                assert config['max_parallel_files'] == 2
                assert config['default_crc_format'] == '{crc}'
                assert config['default_position'] == 'end'
                assert config['use_colors'] is False
                assert config['show_progress'] is True
                assert config['follow_symlinks'] is True
                assert config['max_file_size'] == 2097152
                assert config['allow_unsafe_patterns'] is True
                assert config['backup_on_modify'] is False
    
    def test_config_file_with_comments_and_empty_lines(self, tmp_path):
        """Test config file parsing handles comments and empty lines."""
        config_file = tmp_path / '.xencrc.conf'
        config_content = """
# This is a comment
chunk_size=8192

# Another comment
use_colors=false

# Empty line above and below

max_parallel_files=1
"""
        config_file.write_text(config_content)
        
        with patch('pathlib.Path.cwd', return_value=tmp_path):
            with patch.dict(os.environ, {}, clear=True):
                config = load_configuration()
                
                assert config['chunk_size'] == 8192
                assert config['use_colors'] is False
                assert config['max_parallel_files'] == 1
    
    def test_invalid_environment_variable_values(self):
        """Test handling of invalid environment variable values."""
        with patch.dict(os.environ, {'XENCRC_CHUNK_SIZE': 'invalid'}, clear=True):
            with pytest.raises(ConfigurationError) as exc_info:
                load_configuration()
            
            assert "Invalid value for XENCRC_CHUNK_SIZE" in str(exc_info.value)
    
    def test_invalid_config_file_values(self, tmp_path):
        """Test handling of invalid config file values."""
        config_file = tmp_path / '.xencrc.conf'
        config_file.write_text("chunk_size=invalid_number")
        
        with patch('pathlib.Path.cwd', return_value=tmp_path):
            with patch.dict(os.environ, {}, clear=True):
                with pytest.raises(ConfigurationError) as exc_info:
                    load_configuration()
                
                assert "Invalid value in" in str(exc_info.value)
                assert "chunk_size" in str(exc_info.value)
    
    def test_configuration_validation(self):
        """Test configuration validation rules."""
        # Test negative chunk size
        with patch.dict(os.environ, {'XENCRC_CHUNK_SIZE': '-1'}, clear=True):
            with pytest.raises(ConfigurationError) as exc_info:
                load_configuration()
            assert "chunk_size must be positive" in str(exc_info.value)
        
        # Test invalid position
        with patch.dict(os.environ, {'XENCRC_POSITION': 'invalid'}, clear=True):
            with pytest.raises(ConfigurationError) as exc_info:
                load_configuration()
            assert "default_position must be" in str(exc_info.value)
        
        # Test negative max file size
        with patch.dict(os.environ, {'XENCRC_MAX_FILE_SIZE': '-100'}, clear=True):
            with pytest.raises(ConfigurationError) as exc_info:
                load_configuration()
            assert "max_file_size must be positive" in str(exc_info.value)


class TestCleanupOperations:
    """Test cleanup and signal handling functionality."""
    
    def test_register_and_cleanup_temp_files(self, tmp_path):
        """Test temporary file registration and cleanup."""
        temp_file1 = tmp_path / "temp1.txt"
        temp_file2 = tmp_path / "temp2.txt"
        
        # Create temporary files
        temp_file1.write_text("test content 1")
        temp_file2.write_text("test content 2")
        
        # Register them for cleanup
        register_temp_file(temp_file1)
        register_temp_file(temp_file2)
        
        # Verify files exist
        assert temp_file1.exists()
        assert temp_file2.exists()
        
        # Cleanup
        cleanup_temp_files()
        
        # Verify files are removed
        assert not temp_file1.exists()
        assert not temp_file2.exists()
    
    def test_unregister_temp_file(self, tmp_path):
        """Test unregistering temporary files."""
        temp_file = tmp_path / "temp.txt"
        temp_file.write_text("test content")
        
        register_temp_file(temp_file)
        unregister_temp_file(temp_file)
        
        # File should not be cleaned up since it was unregistered
        cleanup_temp_files()
        assert temp_file.exists()
    
    def test_cleanup_handlers(self):
        """Test cleanup handler registration and execution."""
        handler1_called = False
        handler2_called = False
        
        def handler1():
            nonlocal handler1_called
            handler1_called = True
        
        def handler2():
            nonlocal handler2_called
            handler2_called = True
        
        register_cleanup_handler(handler1)
        register_cleanup_handler(handler2)
        
        cleanup_handlers()
        
        assert handler1_called
        assert handler2_called
    
    def test_cleanup_handler_exception_handling(self):
        """Test that cleanup continues even if a handler raises an exception."""
        handler1_called = False
        handler2_called = False
        
        def handler1():
            nonlocal handler1_called
            handler1_called = True
            raise Exception("Handler 1 failed")
        
        def handler2():
            nonlocal handler2_called
            handler2_called = True
        
        register_cleanup_handler(handler1)
        register_cleanup_handler(handler2)
        
        # Should not raise exception, but both handlers should be called
        cleanup_handlers()
        
        assert handler1_called
        assert handler2_called


class TestSignalHandling:
    """Test signal handling functionality."""
    
    def test_setup_signal_handlers(self):
        """Test that signal handlers are set up correctly."""
        with patch('signal.signal') as mock_signal:
            setup_signal_handlers()
            
            # Verify SIGINT handler is set
            mock_signal.assert_any_call(signal.SIGINT, signal_handler)
            
            # Verify SIGTERM handler is set if available
            if hasattr(signal, 'SIGTERM'):
                mock_signal.assert_any_call(signal.SIGTERM, signal_handler)
    
    @patch('xencrc.__main__.cleanup_temp_files')
    @patch('xencrc.__main__.cleanup_handlers')
    def test_signal_handler_cleanup(self, mock_cleanup_handlers, mock_cleanup_temp_files):
        """Test that signal handler performs cleanup."""
        with patch('sys.exit') as mock_exit:
            signal_handler(signal.SIGINT, None)
            
            mock_cleanup_temp_files.assert_called_once()
            mock_cleanup_handlers.assert_called_once()
            mock_exit.assert_called_once_with(130)


class TestMainEntryPoint:
    """Test the main entry point function."""
    
    @patch('xencrc.__main__.setup_logging')
    @patch('xencrc.__main__.setup_signal_handlers')
    @patch('xencrc.__main__.setup_cleanup')
    @patch('xencrc.__main__.load_configuration')
    @patch('xencrc.cli.main.cli')
    def test_successful_startup(self, mock_cli, mock_load_config, mock_setup_cleanup,
                               mock_setup_signals, mock_setup_logging):
        """Test successful application startup."""
        mock_load_config.return_value = {
            'chunk_size': 65536,
            'max_parallel_files': 4,
            'default_crc_format': '[{crc}]',
            'default_position': 'before-ext',
            'use_colors': True,
            'show_progress': True,
            'follow_symlinks': False,
            'max_file_size': None,
            'allow_unsafe_patterns': False,
            'backup_on_modify': False,
        }
        
        # Mock CLI to return normally instead of calling sys.exit
        mock_cli.return_value = None
        
        # Call main - it should complete without raising
        main()
        
        mock_setup_logging.assert_called_once()
        mock_setup_signals.assert_called_once()
        mock_setup_cleanup.assert_called_once()
        mock_load_config.assert_called_once()
        mock_cli.assert_called_once()
    
    @patch('xencrc.__main__.setup_logging')
    @patch('xencrc.__main__.setup_signal_handlers')
    @patch('xencrc.__main__.setup_cleanup')
    @patch('xencrc.__main__.load_configuration')
    def test_configuration_error_handling(self, mock_load_config, mock_setup_cleanup,
                                         mock_setup_signals, mock_setup_logging):
        """Test handling of configuration errors."""
        mock_load_config.side_effect = ConfigurationError("Invalid config", "Details")
        
        with patch('sys.exit') as mock_exit:
            with patch('builtins.print') as mock_print:
                main()
                
                # Should exit with code 2 for configuration errors
                assert mock_exit.call_count >= 1
                assert mock_exit.call_args_list[0][0][0] == 2
                # The ConfigurationError __str__ method formats as "message: details"
                mock_print.assert_any_call("Configuration error: Configuration error: Invalid config: Details", file=sys.stderr)
    
    @patch('xencrc.__main__.setup_logging')
    @patch('xencrc.__main__.setup_signal_handlers')
    @patch('xencrc.__main__.setup_cleanup')
    @patch('xencrc.__main__.load_configuration')
    @patch('xencrc.__main__.cleanup_temp_files')
    @patch('xencrc.__main__.cleanup_handlers')
    def test_keyboard_interrupt_handling(self, mock_cleanup_handlers, mock_cleanup_temp_files,
                                        mock_load_config, mock_setup_cleanup,
                                        mock_setup_signals, mock_setup_logging):
        """Test handling of keyboard interrupt."""
        mock_load_config.return_value = {
            'chunk_size': 65536,
            'max_parallel_files': 4,
            'default_crc_format': '[{crc}]',
            'default_position': 'before-ext',
            'use_colors': True,
            'show_progress': True,
            'follow_symlinks': False,
            'max_file_size': None,
            'allow_unsafe_patterns': False,
            'backup_on_modify': False,
        }
        
        with patch('xencrc.cli.main.cli', side_effect=KeyboardInterrupt):
            with patch('sys.exit') as mock_exit:
                with patch('builtins.print') as mock_print:
                    main()
                    
                    mock_cleanup_temp_files.assert_called_once()
                    mock_cleanup_handlers.assert_called_once()
                    # Should exit with code 130 for keyboard interrupt
                    assert mock_exit.call_count >= 1
                    assert mock_exit.call_args_list[0][0][0] == 130
                    mock_print.assert_called_with("\nOperation cancelled by user.", file=sys.stderr)
    
    @patch('xencrc.__main__.setup_logging')
    @patch('xencrc.__main__.setup_signal_handlers')
    @patch('xencrc.__main__.setup_cleanup')
    @patch('xencrc.__main__.load_configuration')
    @patch('xencrc.__main__.cleanup_temp_files')
    @patch('xencrc.__main__.cleanup_handlers')
    def test_unexpected_error_handling(self, mock_cleanup_handlers, mock_cleanup_temp_files,
                                      mock_load_config, mock_setup_cleanup,
                                      mock_setup_signals, mock_setup_logging):
        """Test handling of unexpected errors."""
        mock_load_config.return_value = {
            'chunk_size': 65536,
            'max_parallel_files': 4,
            'default_crc_format': '[{crc}]',
            'default_position': 'before-ext',
            'use_colors': True,
            'show_progress': True,
            'follow_symlinks': False,
            'max_file_size': None,
            'allow_unsafe_patterns': False,
            'backup_on_modify': False,
        }
        
        with patch('xencrc.cli.main.cli', side_effect=RuntimeError("Unexpected error")):
            with patch('sys.exit') as mock_exit:
                with patch('builtins.print') as mock_print:
                    main()
                    
                    mock_cleanup_temp_files.assert_called_once()
                    mock_cleanup_handlers.assert_called_once()
                    # Should exit with code 1 for unexpected errors
                    assert mock_exit.call_count >= 1
                    assert mock_exit.call_args_list[0][0][0] == 1
                    mock_print.assert_any_call("Unexpected error: Unexpected error", file=sys.stderr)


class TestLoggingSetup:
    """Test logging configuration."""
    
    def test_default_logging_setup(self):
        """Test default logging configuration."""
        with patch.dict(os.environ, {}, clear=True):
            with patch('logging.basicConfig') as mock_basic_config:
                setup_logging()
                
                mock_basic_config.assert_called_once()
                args, kwargs = mock_basic_config.call_args
                assert kwargs['level'] == 30  # WARNING level
                assert kwargs['stream'] == sys.stderr
    
    def test_custom_log_level(self):
        """Test custom log level from environment."""
        with patch.dict(os.environ, {'XENCRC_LOG_LEVEL': 'DEBUG'}, clear=True):
            with patch('logging.basicConfig') as mock_basic_config:
                setup_logging()
                
                args, kwargs = mock_basic_config.call_args
                assert kwargs['level'] == 10  # DEBUG level


class TestIntegrationScenarios:
    """Integration tests for complete startup scenarios."""
    
    def test_full_startup_with_config_file(self, tmp_path):
        """Test complete startup sequence with configuration file."""
        # Create config file
        config_file = tmp_path / '.xencrc.conf'
        config_file.write_text("chunk_size=32768\nuse_colors=false")
        
        with patch('pathlib.Path.cwd', return_value=tmp_path):
            with patch.dict(os.environ, {}, clear=True):
                with patch('xencrc.cli.main.cli') as mock_cli:
                    mock_cli.return_value = None  # Mock CLI to return normally
                    main()
                    
                    # Verify configuration was loaded and stored in environment
                    assert os.environ.get('_XENCRC_CONFIG_CHUNK_SIZE') == '32768'
                    assert os.environ.get('_XENCRC_CONFIG_USE_COLORS') == 'false'
                    mock_cli.assert_called_once()
    
    def test_startup_with_environment_override(self):
        """Test startup with environment variable configuration."""
        env_vars = {
            'XENCRC_CHUNK_SIZE': '16384',
            'XENCRC_USE_COLORS': 'true',
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            with patch('xencrc.cli.main.cli') as mock_cli:
                mock_cli.return_value = None  # Mock CLI to return normally
                main()
                
                # Verify environment configuration was applied
                assert os.environ.get('_XENCRC_CONFIG_CHUNK_SIZE') == '16384'
                assert os.environ.get('_XENCRC_CONFIG_USE_COLORS') == 'true'
                mock_cli.assert_called_once()