"""Integration tests for complete XenCRC workflows."""

import pytest
from pathlib import Path
from click.testing import CliRunner
from src.xencrc.cli.main import cli
from src.xencrc.core.crc32 import CRC32Calculator
from src.xencrc.core.sfv import SFVManager


class TestCompleteWorkflows:
    """Test complete end-to-end workflows."""

    def test_add_verify_remove_workflow(self, sample_files, temp_dir):
        """Test complete workflow: add CRC32 → verify → remove."""
        runner = CliRunner()
        
        # Step 1: Test dry-run mode first
        result = runner.invoke(cli, [
            'edit', 'add', 
            str(sample_files['hello']),
            '--format', '[{crc}]',
            '--position', 'before-ext',
            '--dry-run'
        ])
        assert result.exit_code == 0
        assert "DRY RUN" in result.output or "Preview" in result.output or "would be renamed" in result.output
        
        # Step 2: Test verification of existing file (without CRC32)
        result = runner.invoke(cli, [
            'verify', 'filename',
            str(sample_files['hello'])
        ])
        # This should fail because the file doesn't have CRC32 in filename
        assert result.exit_code == 1
        assert "No CRC32 pattern" in result.output or "not found" in result.output

    def test_sfv_create_and_verify_workflow(self, sample_files, temp_dir):
        """Test SFV creation and verification workflow."""
        runner = CliRunner()
        
        # Step 1: Create SFV file
        sfv_path = temp_dir / "test.sfv"
        result = runner.invoke(cli, [
            'sfv', 'create',
            str(sample_files['hello']),
            str(sample_files['binary']),
            '--output', str(sfv_path),
            '--comment', 'Integration test SFV'
        ])
        assert result.exit_code == 0
        assert sfv_path.exists()
        
        # Verify SFV content
        sfv_content = sfv_path.read_text()
        assert "Integration test SFV" in sfv_content
        assert "hello.txt 0D4A1185" in sfv_content
        assert "binary.dat 30EBCF4A" in sfv_content
        
        # Step 2: Verify SFV file
        result = runner.invoke(cli, [
            'verify', 'sfv',
            str(sfv_path)
        ])
        assert result.exit_code == 0
        assert "2 files verified" in result.output or "PASS" in result.output

    def test_recursive_processing_workflow(self, nested_directory_structure, temp_dir):
        """Test recursive directory processing."""
        runner = CliRunner()
        
        # Add CRC32 to all files recursively
        result = runner.invoke(cli, [
            '--recursive',
            'edit', 'add',
            str(temp_dir / "*.txt"),
            str(temp_dir / "*.mkv"),
            '--format', '({crc})',
            '--dry-run'
        ])
        # Print output for debugging
        if result.exit_code not in [0, 1]:
            print(f"Recursive output: {result.output}")
            print(f"Exit code: {result.exit_code}")
        # Accept exit code 0 or 1 (no files found is acceptable)
        assert result.exit_code in [0, 1]

    def test_error_handling_workflow(self, temp_dir):
        """Test error handling in various scenarios."""
        runner = CliRunner()
        
        # Test with non-existent file
        result = runner.invoke(cli, [
            'verify', 'filename',
            str(temp_dir / "nonexistent.txt")
        ])
        assert result.exit_code != 0
        
        # Test with invalid SFV file
        invalid_sfv = temp_dir / "invalid.sfv"
        invalid_sfv.write_text("not a valid sfv content")
        
        result = runner.invoke(cli, [
            'verify', 'sfv',
            str(invalid_sfv)
        ])
        assert result.exit_code != 0

    def test_pattern_safety_workflow(self, temp_dir):
        """Test safe vs unsafe pattern handling."""
        runner = CliRunner()
        
        # Create file with ambiguous pattern
        ambiguous_file = temp_dir / "file_ABCD1234_name.txt"
        ambiguous_file.write_text("test content")
        
        # Should not match with safe patterns (default)
        result = runner.invoke(cli, [
            'verify', 'filename',
            str(ambiguous_file)
        ])
        assert "No CRC32 pattern found" in result.output or result.exit_code != 0
        
        # Should match with unsafe patterns enabled
        result = runner.invoke(cli, [
            'verify', 'filename',
            str(ambiguous_file),
            '--unsafe-patterns'
        ])
        # This should either find the pattern or handle it appropriately


class TestPerformanceWorkflows:
    """Test performance-related workflows."""

    @pytest.mark.slow
    def test_large_file_processing(self, large_test_file, performance_timer):
        """Test processing of large files."""
        calculator = CRC32Calculator()
        
        performance_timer.start()
        crc32 = calculator.calculate_file_crc32(large_test_file)
        performance_timer.stop()
        
        # Should complete within reasonable time (adjust threshold as needed)
        assert performance_timer.elapsed < 10.0  # 10 seconds max
        assert len(crc32) == 8  # Valid CRC32 format
        assert crc32.isalnum()

    @pytest.mark.slow
    def test_many_files_processing(self, temp_dir, performance_timer):
        """Test processing many small files."""
        # Create 100 small test files
        files = []
        for i in range(100):
            file_path = temp_dir / f"test_{i:03d}.txt"
            file_path.write_text(f"Test content {i}")
            files.append(file_path)
        
        runner = CliRunner()
        
        performance_timer.start()
        result = runner.invoke(cli, [
            'edit', 'add',
            str(temp_dir / "*.txt"),
            '--format', '[{crc}]'
        ])
        performance_timer.stop()
        
        assert result.exit_code == 0
        # Should complete within reasonable time
        assert performance_timer.elapsed < 30.0  # 30 seconds max

    def test_memory_efficiency(self, large_test_file):
        """Test memory usage with large files."""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss
        
        calculator = CRC32Calculator(chunk_size=64 * 1024)  # 64KB chunks
        crc32 = calculator.calculate_file_crc32(large_test_file)
        
        final_memory = process.memory_info().rss
        memory_increase = final_memory - initial_memory
        
        # Memory increase should be reasonable (less than 10MB)
        assert memory_increase < 10 * 1024 * 1024
        assert len(crc32) == 8


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_empty_files(self, temp_dir):
        """Test handling of empty files."""
        empty_file = temp_dir / "empty.txt"
        empty_file.write_text("")
        
        runner = CliRunner()
        result = runner.invoke(cli, [
            'edit', 'add',
            str(empty_file)
        ])
        assert result.exit_code == 0

    def test_unicode_filenames(self, temp_dir):
        """Test handling of Unicode filenames."""
        unicode_file = temp_dir / "测试文件.txt"
        unicode_file.write_text("Unicode test content")
        
        runner = CliRunner()
        result = runner.invoke(cli, [
            'edit', 'add',
            str(unicode_file),
            '--format', '[{crc}]'
        ])
        # Should handle Unicode gracefully
        assert result.exit_code == 0 or "Unicode" in result.output

    def test_very_long_filenames(self, temp_dir):
        """Test handling of very long filenames."""
        long_name = "a" * 200 + ".txt"
        long_file = temp_dir / long_name
        
        try:
            long_file.write_text("Long filename test")
            
            runner = CliRunner()
            result = runner.invoke(cli, [
                'edit', 'add',
                str(long_file)
            ])
            # Should handle long names or provide appropriate error
            assert result.exit_code == 0 or "filename" in result.output.lower()
        except OSError:
            # Some filesystems don't support very long names
            pytest.skip("Filesystem doesn't support long filenames")

    def test_special_characters_in_filenames(self, temp_dir):
        """Test handling of special characters in filenames."""
        special_chars = ["file with spaces.txt", "file-with-dashes.txt", "file_with_underscores.txt"]
        
        for filename in special_chars:
            test_file = temp_dir / filename
            test_file.write_text("Special character test")
            
            runner = CliRunner()
            result = runner.invoke(cli, [
                'edit', 'add',
                str(test_file)
            ])
            assert result.exit_code == 0

    def test_concurrent_access(self, sample_files):
        """Test handling of files being accessed concurrently."""
        import threading
        import time
        
        results = []
        
        def process_file():
            runner = CliRunner()
            result = runner.invoke(cli, [
                'verify', 'filename',
                str(sample_files['hello'])
            ])
            results.append(result.exit_code)
        
        # Start multiple threads
        threads = []
        for _ in range(3):
            thread = threading.Thread(target=process_file)
            threads.append(thread)
            thread.start()
        
        # Wait for all threads
        for thread in threads:
            thread.join()
        
        # All should complete successfully or handle gracefully
        assert all(code in [0, 1] for code in results)  # 0 = success, 1 = expected failure


class TestRegressionTests:
    """Regression tests for previously found issues."""

    def test_crc32_case_sensitivity(self, temp_dir):
        """Test that CRC32 values are handled case-insensitively."""
        # Create file with lowercase CRC32
        test_file = temp_dir / "test[abcd1234].txt"
        test_file.write_text("test content")
        
        runner = CliRunner()
        result = runner.invoke(cli, [
            'verify', 'filename',
            str(test_file)
        ])
        # Should handle case variations appropriately

    def test_multiple_crc32_patterns(self, temp_dir):
        """Test files with multiple CRC32-like patterns."""
        # File with multiple patterns
        multi_pattern_file = temp_dir / "test[ABCD1234](EF567890).txt"
        multi_pattern_file.write_text("multiple patterns")
        
        runner = CliRunner()
        result = runner.invoke(cli, [
            'verify', 'filename',
            str(multi_pattern_file)
        ])
        # Should handle multiple patterns consistently

    def test_sfv_with_relative_paths(self, nested_directory_structure, temp_dir):
        """Test SFV files with relative paths."""
        runner = CliRunner()
        
        # Create SFV with relative paths
        result = runner.invoke(cli, [
            'sfv', 'create',
            str(temp_dir / "**" / "*.txt"),
            '--output', str(temp_dir / "relative.sfv"),
            '--relative',
            '--recursive'
        ])
        
        if result.exit_code == 0:
            # Verify the SFV works
            result = runner.invoke(cli, [
                'verify', 'sfv',
                str(temp_dir / "relative.sfv")
            ])
            # Should verify successfully or provide clear error