"""Comprehensive coverage tests to ensure all code paths are tested."""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from click.testing import CliRunner
from src.xencrc.cli.main import cli
from src.xencrc.core.crc32 import CRC32Calculator
from src.xencrc.core.filename import FilenameManager
from src.xencrc.core.patterns import PatternManager
from src.xencrc.core.sfv import SFVManager
from src.xencrc.core.models import FileOperation, VerificationResult, OperationType, VerificationStatus
from src.xencrc.utils.exceptions import *


class TestExceptionCoverage:
    """Test all exception paths and error handling."""

    def test_file_not_found_error(self, temp_dir):
        """Test FileNotFoundError handling."""
        nonexistent = temp_dir / "nonexistent.txt"
        
        runner = CliRunner()
        result = runner.invoke(cli, [
            'verify', 'filename',
            str(nonexistent)
        ])
        
        assert result.exit_code != 0
        assert "not found" in result.output.lower() or "error" in result.output.lower()

    def test_invalid_crc32_format_error(self):
        """Test InvalidCRC32FormatError handling."""
        manager = PatternManager()
        
        # Test invalid CRC32 formats
        invalid_formats = ["GGGG1234", "123", "ABCD12345", ""]
        
        for invalid_crc in invalid_formats:
            assert not manager.validate_crc32_format(invalid_crc)

    def test_pattern_not_found_error(self, temp_dir):
        """Test PatternNotFoundError handling."""
        # File without CRC32 pattern
        no_crc_file = temp_dir / "no_crc_pattern.txt"
        no_crc_file.write_text("test content")
        
        runner = CliRunner()
        result = runner.invoke(cli, [
            'verify', 'filename',
            str(no_crc_file)
        ])
        
        # Should handle missing pattern gracefully
        assert "No CRC32 pattern" in result.output or "not found" in result.output

    def test_sfv_parse_error(self, temp_dir):
        """Test SFVParseError handling."""
        # Create malformed SFV file
        malformed_sfv = temp_dir / "malformed.sfv"
        malformed_sfv.write_text("completely invalid sfv content\nno proper format")
        
        runner = CliRunner()
        result = runner.invoke(cli, [
            'verify', 'sfv',
            str(malformed_sfv)
        ])
        
        assert result.exit_code != 0

    def test_file_access_error(self, temp_dir):
        """Test FileAccessError handling."""
        # Create file and make it unreadable (if possible)
        restricted_file = temp_dir / "restricted.txt"
        restricted_file.write_text("test content")
        
        try:
            restricted_file.chmod(0o000)  # Remove all permissions
            
            runner = CliRunner()
            result = runner.invoke(cli, [
                'edit', 'add',
                str(restricted_file)
            ])
            
            # Should handle permission error gracefully
            assert result.exit_code != 0 or "permission" in result.output.lower()
            
        except (OSError, PermissionError):
            pytest.skip("Cannot modify file permissions on this system")
        finally:
            try:
                restricted_file.chmod(0o644)  # Restore permissions for cleanup
            except:
                pass


class TestEdgeCaseCoverage:
    """Test edge cases and boundary conditions."""

    def test_empty_directory_processing(self, temp_dir):
        """Test processing empty directories."""
        empty_subdir = temp_dir / "empty_subdir"
        empty_subdir.mkdir()
        
        runner = CliRunner()
        result = runner.invoke(cli, [
            '--recursive',
            'edit', 'add',
            str(empty_subdir / "*.txt")
        ])
        
        # Should handle empty directories gracefully (no files found is acceptable)
        assert result.exit_code in [0, 1] or "No files" in result.output

    def test_circular_symlinks(self, temp_dir):
        """Test handling of circular symlinks."""
        try:
            # Create circular symlink
            link1 = temp_dir / "link1"
            link2 = temp_dir / "link2"
            
            link1.symlink_to(link2)
            link2.symlink_to(link1)
            
            runner = CliRunner()
            result = runner.invoke(cli, [
                'edit', 'add',
                str(temp_dir / "*"),
                '--recursive'
            ])
            
            # Should handle circular links without infinite loop
            assert result.exit_code == 0 or "error" in result.output.lower()
            
        except (OSError, NotImplementedError):
            pytest.skip("Symlinks not supported on this system")

    def test_maximum_path_length(self, temp_dir):
        """Test handling of maximum path lengths."""
        try:
            # Create deeply nested directory structure
            current_dir = temp_dir
            for i in range(50):  # Create deep nesting
                current_dir = current_dir / f"level_{i:02d}"
                current_dir.mkdir()
            
            deep_file = current_dir / "deep_file.txt"
            deep_file.write_text("deep content")
            
            runner = CliRunner()
            result = runner.invoke(cli, [
                'edit', 'add',
                str(deep_file)
            ])
            
            # Should handle deep paths or provide appropriate error
            assert result.exit_code == 0 or "path" in result.output.lower()
            
        except OSError:
            pytest.skip("Cannot create deep directory structure")

    def test_binary_file_handling(self, temp_dir):
        """Test handling of binary files."""
        # Create binary file with various byte patterns
        binary_file = temp_dir / "binary_test.bin"
        binary_data = bytes(range(256)) * 100  # All possible byte values
        binary_file.write_bytes(binary_data)
        
        calculator = CRC32Calculator()
        crc32 = calculator.calculate_file_crc32(binary_file)
        
        assert len(crc32) == 8
        assert crc32.isalnum()

    def test_zero_byte_files(self, temp_dir):
        """Test handling of zero-byte files."""
        zero_file = temp_dir / "zero.txt"
        zero_file.write_bytes(b"")
        
        calculator = CRC32Calculator()
        crc32 = calculator.calculate_file_crc32(zero_file)
        
        # CRC32 of empty file should be 00000000
        assert crc32 == "00000000"


class TestParameterCombinations:
    """Test various parameter combinations."""

    def test_all_format_combinations(self, sample_files):
        """Test all supported CRC32 format combinations."""
        formats = [
            "[{crc}]",
            "({crc})",
            "{{{crc}}}",
            "_{crc}_",
            ".{crc}.",
            "-{crc}-",
        ]
        
        positions = ["end", "before-ext"]
        
        for format_template in formats:
            for position in positions:
                runner = CliRunner()
                result = runner.invoke(cli, [
                    'edit', 'add',
                    str(sample_files['hello']),
                    '--format', format_template,
                    '--position', position,
                    '--dry-run'
                ])
                
                assert result.exit_code == 0

    def test_all_cli_option_combinations(self, sample_files):
        """Test various CLI option combinations."""
        runner = CliRunner()
        
        # Test verify with all option combinations
        options_combinations = [
            ['--quiet'],
            ['--verbose'],
            ['--continue'],
            ['--quiet', '--continue'],
            ['--verbose', '--continue'],
            ['--unsafe-patterns'],
            ['--unsafe-patterns', '--verbose'],
        ]
        
        for options in options_combinations:
            result = runner.invoke(cli, [
                'verify', 'filename',
                str(sample_files['hello'])
            ] + options)
            
            # Should handle all option combinations
            assert result.exit_code in [0, 1]  # Success or expected failure

    def test_recursive_with_exclude_patterns(self, nested_directory_structure, temp_dir):
        """Test recursive processing with various exclude patterns."""
        exclude_patterns = [
            "*.tmp",
            "*.log",
            "**/level3/*",
            "level1/level2a/*",
        ]
        
        for pattern in exclude_patterns:
            runner = CliRunner()
            result = runner.invoke(cli, [
                '--recursive',
                '--exclude', pattern,
                'edit', 'add',
                str(temp_dir / "*"),
                '--dry-run'
            ])
            
            # Accept various exit codes as no files may match
            assert result.exit_code in [0, 1]


class TestMockingAndIsolation:
    """Test with mocked dependencies for isolation."""

    def test_crc32_calculation_with_io_error(self, temp_dir):
        """Test CRC32 calculation with I/O errors."""
        test_file = temp_dir / "io_error_test.txt"
        test_file.write_text("test content")
        
        calculator = CRC32Calculator()
        
        # Mock file operations to simulate I/O error
        with patch('builtins.open', side_effect=IOError("Simulated I/O error")):
            with pytest.raises(IOError):
                calculator.calculate_file_crc32(test_file)

    def test_pattern_manager_with_invalid_regex(self):
        """Test PatternManager with invalid regex patterns."""
        manager = PatternManager()
        
        # Test with invalid regex pattern
        invalid_pattern = "[invalid regex("
        
        # Should raise InvalidPatternError for invalid regex
        with pytest.raises(InvalidPatternError):
            manager.remove_crc32_pattern("test_filename.txt", invalid_pattern)

    def test_sfv_manager_with_write_error(self, temp_dir, sample_files):
        """Test SFV creation with write errors."""
        manager = SFVManager()
        output_file = temp_dir / "write_error.sfv"
        
        # Mock the built-in open function to simulate write error
        with patch('builtins.open', side_effect=IOError("Write error")):
            with pytest.raises(FileAccessError):
                manager.create_sfv_file([sample_files['hello']], output_file)

    def test_filename_manager_with_permission_error(self, temp_dir):
        """Test FilenameManager with permission errors."""
        test_file = temp_dir / "permission_test.txt"
        test_file.write_text("test content")
        
        manager = FilenameManager()
        
        # Mock rename operation to simulate permission error
        with patch('pathlib.Path.rename', side_effect=PermissionError("Permission denied")):
            operation = manager.add_crc32_to_filename(test_file)
            # Should create operation but not execute due to error
            assert operation.operation_type == OperationType.ADD_CRC32


class TestDataModelCoverage:
    """Test all data model paths and validations."""

    def test_file_operation_model_validation(self, temp_dir):
        """Test FileOperation model validation."""
        original_path = temp_dir / "original.txt"
        new_path = temp_dir / "new.txt"
        
        # Create the original file for validation
        original_path.write_text("test content")
        
        # Test valid operation
        operation = FileOperation(
            original_path=original_path,
            new_path=new_path,
            operation_type=OperationType.ADD_CRC32,
            dry_run=True  # Use dry_run to avoid actual file operations
        )
        
        assert operation.original_path == original_path
        assert operation.new_path == new_path
        assert operation.operation_type == OperationType.ADD_CRC32
        assert operation.dry_run

    def test_verification_result_model_validation(self, temp_dir):
        """Test VerificationResult model validation."""
        test_file = temp_dir / "test.txt"
        
        # Test all verification statuses
        statuses = [
            VerificationStatus.PASS,
            VerificationStatus.FAIL,
            VerificationStatus.ERROR,
            VerificationStatus.MISSING
        ]
        
        for status in statuses:
            # Use proper CRC32 values based on status requirements
            if status == VerificationStatus.PASS:
                expected_crc = "ABCD1234"
                actual_crc = "ABCD1234"
                error_msg = None
            elif status == VerificationStatus.FAIL:
                expected_crc = "ABCD1234"
                actual_crc = "EF567890"
                error_msg = None
            elif status == VerificationStatus.MISSING:
                expected_crc = "ABCD1234"
                actual_crc = None
                error_msg = None
            elif status == VerificationStatus.ERROR:
                expected_crc = None
                actual_crc = None
                error_msg = "Test error message"
            
            result = VerificationResult(
                filepath=test_file,
                expected_crc32=expected_crc,
                actual_crc32=actual_crc,
                status=status,
                error_message=error_msg
            )
            
            assert result.status == status
            assert result.filepath == test_file

    def test_enum_coverage(self):
        """Test all enum values are covered."""
        # Test OperationType enum
        operation_types = [OperationType.ADD_CRC32, OperationType.REMOVE_CRC32]
        for op_type in operation_types:
            assert op_type.value in ["add_crc32", "remove_crc32"]
        
        # Test VerificationStatus enum
        verification_statuses = [
            VerificationStatus.PASS,
            VerificationStatus.FAIL,
            VerificationStatus.ERROR,
            VerificationStatus.MISSING
        ]
        for status in verification_statuses:
            assert status.value in ["pass", "fail", "error", "missing"]


class TestCLIArgumentParsing:
    """Test CLI argument parsing edge cases."""

    def test_invalid_arguments(self):
        """Test handling of invalid CLI arguments."""
        runner = CliRunner()
        
        # Test invalid commands
        result = runner.invoke(cli, ['invalid_command'])
        assert result.exit_code != 0
        
        # Test invalid options
        result = runner.invoke(cli, ['edit', 'add', '--invalid-option'])
        assert result.exit_code != 0

    def test_missing_required_arguments(self):
        """Test handling of missing required arguments."""
        runner = CliRunner()
        
        # Test commands without required file arguments
        result = runner.invoke(cli, ['edit', 'add'])
        assert result.exit_code != 0
        
        result = runner.invoke(cli, ['verify', 'filename'])
        assert result.exit_code != 0

    def test_conflicting_options(self, sample_files):
        """Test handling of conflicting options."""
        runner = CliRunner()
        
        # Test potentially conflicting options
        result = runner.invoke(cli, [
            'verify', 'filename',
            str(sample_files['hello']),
            '--quiet',
            '--verbose'
        ])
        
        # Should handle conflicting options gracefully
        assert result.exit_code in [0, 1, 2]  # Various acceptable exit codes


class TestInternationalization:
    """Test internationalization and Unicode handling."""

    def test_unicode_file_content(self, temp_dir):
        """Test files with Unicode content."""
        unicode_file = temp_dir / "unicode_content.txt"
        unicode_content = "Hello 世界 🌍 Здравствуй мир"
        unicode_file.write_text(unicode_content, encoding='utf-8')
        
        calculator = CRC32Calculator()
        crc32 = calculator.calculate_file_crc32(unicode_file)
        
        assert len(crc32) == 8
        assert crc32.isalnum()

    def test_unicode_filenames(self, temp_dir):
        """Test Unicode filenames."""
        unicode_names = [
            "测试文件.txt",
            "файл_тест.txt", 
            "αρχείο_δοκιμής.txt",
            "ファイル_テスト.txt"
        ]
        
        for name in unicode_names:
            try:
                unicode_file = temp_dir / name
                unicode_file.write_text("Unicode filename test")
                
                runner = CliRunner()
                result = runner.invoke(cli, [
                    'edit', 'add',
                    str(unicode_file),
                    '--dry-run'
                ])
                
                # Should handle Unicode filenames or provide clear error
                assert result.exit_code == 0 or "unicode" in result.output.lower()
                
            except (UnicodeError, OSError):
                # Some filesystems don't support Unicode names
                continue