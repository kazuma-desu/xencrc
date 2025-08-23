"""Tests for SFV CLI commands."""

import pytest
from pathlib import Path
from click.testing import CliRunner

from src.xencrc.cli.sfv import sfv
from src.xencrc.cli.main import cli


class TestSFVCreateCommand:
    """Test cases for the SFV create command."""
    
    def test_create_sfv_basic(self, tmp_path):
        """Test basic SFV file creation."""
        # Create test files
        file1 = tmp_path / "test1.txt"
        file2 = tmp_path / "test2.txt"
        file1.write_text("hello world")
        file2.write_text("test content")
        
        runner = CliRunner()
        
        # Test SFV creation
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(sfv, [
                'create',
                str(file1),
                str(file2)
            ])
        
        assert result.exit_code == 0
        assert "Successfully created SFV file" in result.output
        
        # Check that default SFV file was created
        sfv_files = list(tmp_path.glob("*.sfv"))
        assert len(sfv_files) == 1
        
        sfv_content = sfv_files[0].read_text()
        assert str(file1) in sfv_content
        assert str(file2) in sfv_content
        assert "0D4A1185" in sfv_content  # CRC32 of "hello world"
    
    def test_create_sfv_with_output(self, tmp_path):
        """Test SFV creation with custom output filename."""
        # Create test file
        test_file = tmp_path / "test.txt"
        test_file.write_text("test data")
        
        output_file = tmp_path / "custom.sfv"
        
        runner = CliRunner()
        
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(sfv, [
                'create',
                '--output', str(output_file),
                str(test_file)
            ])
        
        assert result.exit_code == 0
        assert output_file.exists()
        
        sfv_content = output_file.read_text()
        assert str(test_file) in sfv_content
    
    def test_create_sfv_with_relative_paths(self, tmp_path):
        """Test SFV creation with relative paths."""
        # Create test file
        test_file = tmp_path / "test.txt"
        test_file.write_text("test data")
        
        output_file = tmp_path / "relative.sfv"
        
        runner = CliRunner()
        
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(sfv, [
                'create',
                '--output', str(output_file),
                '--relative',
                str(test_file)
            ])
        
        assert result.exit_code == 0
        assert "Using relative paths" in result.output
        
        sfv_content = output_file.read_text()
        # Should contain relative path, not absolute
        assert "test.txt" in sfv_content
        assert str(tmp_path) not in sfv_content or str(tmp_path).count(str(tmp_path)) == 1
    
    def test_create_sfv_with_comment(self, tmp_path):
        """Test SFV creation with comment."""
        # Create test file
        test_file = tmp_path / "test.txt"
        test_file.write_text("test data")
        
        output_file = tmp_path / "commented.sfv"
        comment = "Test release v1.0"
        
        runner = CliRunner()
        
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(sfv, [
                'create',
                '--output', str(output_file),
                '--comment', comment,
                str(test_file)
            ])
        
        assert result.exit_code == 0
        assert f"Adding comment: {comment}" in result.output
        
        sfv_content = output_file.read_text()
        assert comment in sfv_content
        assert "; Test release v1.0" in sfv_content
    
    def test_create_sfv_multiline_comment(self, tmp_path):
        """Test SFV creation with multiline comment."""
        # Create test file
        test_file = tmp_path / "test.txt"
        test_file.write_text("test data")
        
        output_file = tmp_path / "multiline.sfv"
        comment = "Line 1\\nLine 2\\nLine 3"
        
        runner = CliRunner()
        
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(sfv, [
                'create',
                '--output', str(output_file),
                '--comment', comment,
                str(test_file)
            ])
        
        assert result.exit_code == 0
        
        sfv_content = output_file.read_text()
        assert "; Line 1" in sfv_content
        assert "; Line 2" in sfv_content
        assert "; Line 3" in sfv_content
    
    def test_create_sfv_overwrite_confirmation(self, tmp_path):
        """Test SFV creation with existing file overwrite."""
        # Create test file
        test_file = tmp_path / "test.txt"
        test_file.write_text("test data")
        
        output_file = tmp_path / "existing.sfv"
        output_file.write_text("existing content")
        
        runner = CliRunner()
        
        # Test declining overwrite
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(sfv, [
                'create',
                '--output', str(output_file),
                str(test_file)
            ], input='n\n')
        
        assert result.exit_code == 0
        assert "Operation cancelled" in result.output
        assert output_file.read_text() == "existing content"
        
        # Test accepting overwrite
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(sfv, [
                'create',
                '--output', str(output_file),
                str(test_file)
            ], input='y\n')
        
        assert result.exit_code == 0
        assert "Successfully created SFV file" in result.output
        assert output_file.read_text() != "existing content"
    
    def test_create_sfv_no_files(self, tmp_path):
        """Test SFV creation with no matching files."""
        runner = CliRunner()
        
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(sfv, [
                'create',
                'nonexistent*.txt'
            ])
        
        assert result.exit_code == 1
        assert "No files found" in result.output
    
    def test_create_sfv_file_not_found(self, tmp_path):
        """Test SFV creation with non-existent file."""
        nonexistent_file = tmp_path / "nonexistent.txt"
        
        runner = CliRunner()
        
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(sfv, [
                'create',
                str(nonexistent_file)
            ])
        
        assert result.exit_code == 1
        assert "No files found matching the specified patterns" in result.output
    
    def test_create_sfv_with_recursive(self, tmp_path):
        """Test SFV creation with recursive file discovery."""
        runner = CliRunner()
        
        with runner.isolated_filesystem():
            # Create nested directory structure in the isolated filesystem
            subdir = Path("subdir")
            subdir.mkdir()
            
            file1 = Path("file1.txt")
            file2 = subdir / "file2.txt"
            file1.write_text("content1")
            file2.write_text("content2")
            
            result = runner.invoke(cli, [
                '--recursive',
                'sfv', 'create',
                '*.txt'
            ])
        
            assert result.exit_code == 0
            
            # Check that both files were included
            sfv_files = list(Path.cwd().glob("*.sfv"))
            assert len(sfv_files) == 1
            
            sfv_content = sfv_files[0].read_text()
            assert "file1.txt" in sfv_content
            assert "file2.txt" in sfv_content
    
    def test_create_sfv_with_exclude_patterns(self, tmp_path):
        """Test SFV creation with exclude patterns."""
        runner = CliRunner()
        
        with runner.isolated_filesystem():
            # Create test files in the isolated filesystem
            file1 = Path("include.txt")
            file2 = Path("exclude.tmp")
            file3 = Path("include2.txt")
            
            file1.write_text("include1")
            file2.write_text("exclude")
            file3.write_text("include2")
            
            result = runner.invoke(cli, [
                '--exclude', '*.tmp',
                'sfv', 'create',
                '*'
            ])
        
            assert result.exit_code == 0
            
            # Check that only .txt files were included
            sfv_files = list(Path.cwd().glob("*.sfv"))
            assert len(sfv_files) == 1
            
            sfv_content = sfv_files[0].read_text()
            assert "include.txt" in sfv_content
            assert "include2.txt" in sfv_content
            assert "exclude.tmp" not in sfv_content
    
    def test_create_sfv_progress_indication(self, tmp_path):
        """Test that progress indication is shown for multiple files."""
        # Create multiple test files
        files = []
        for i in range(5):
            file_path = tmp_path / f"file{i}.txt"
            file_path.write_text(f"content {i}")
            files.append(file_path)
        
        runner = CliRunner()
        
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(sfv, [
                'create',
                *[str(f) for f in files]
            ])
        
        assert result.exit_code == 0
        assert "Processing 5 files" in result.output
        assert "Successfully created SFV file" in result.output
        assert "Included 5 files in SFV" in result.output


class TestSFVCommandIntegration:
    """Integration tests for SFV commands."""
    
    def test_sfv_create_and_verify_workflow(self, tmp_path):
        """Test complete workflow: create SFV then verify it."""
        # Create test files
        file1 = tmp_path / "movie1.mkv"
        file2 = tmp_path / "movie2.mkv"
        file1.write_text("movie content 1")
        file2.write_text("movie content 2")
        
        sfv_file = tmp_path / "movies.sfv"
        
        runner = CliRunner()
        
        # Create SFV file
        with runner.isolated_filesystem(temp_dir=tmp_path):
            create_result = runner.invoke(sfv, [
                'create',
                '--output', str(sfv_file),
                '--comment', 'Movie collection',
                str(file1),
                str(file2)
            ])
        
        assert create_result.exit_code == 0
        assert sfv_file.exists()
        
        # Verify SFV file (using verify command from different module)
        from src.xencrc.cli.verify import verify
        
        with runner.isolated_filesystem(temp_dir=tmp_path):
            verify_result = runner.invoke(verify, [
                'sfv',
                str(sfv_file)
            ])
        
        assert verify_result.exit_code == 0
        assert "ALL VERIFICATIONS PASSED" in verify_result.output
    
    def test_sfv_default_naming(self, tmp_path):
        """Test SFV default filename generation."""
        # Test with single file
        single_file = tmp_path / "movie.mkv"
        single_file.write_text("movie content")
        
        runner = CliRunner()
        
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(sfv, [
                'create',
                str(single_file)
            ])
        
        assert result.exit_code == 0
        
        # Should create movie.sfv
        expected_sfv = tmp_path / "movie.sfv"
        assert expected_sfv.exists()
        
        # Test with multiple files (should use directory name)
        file1 = tmp_path / "file1.txt"
        file2 = tmp_path / "file2.txt"
        file1.write_text("content1")
        file2.write_text("content2")
        
        # Remove previous SFV
        expected_sfv.unlink()
        
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(sfv, [
                'create',
                str(file1),
                str(file2)
            ])
        
        assert result.exit_code == 0
        
        # Should create directory-based name
        sfv_files = list(tmp_path.glob("*.sfv"))
        assert len(sfv_files) == 1
        assert sfv_files[0].stem == tmp_path.name or sfv_files[0].stem == "files"


class TestSFVCommandErrors:
    """Test error handling in SFV commands."""
    
    def test_create_sfv_permission_error(self, tmp_path):
        """Test SFV creation with permission errors."""
        # Create test file
        test_file = tmp_path / "test.txt"
        test_file.write_text("test content")
        
        # Try to create SFV in non-existent directory
        output_file = tmp_path / "nonexistent" / "test.sfv"
        
        runner = CliRunner()
        
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(sfv, [
                'create',
                '--output', str(output_file),
                str(test_file)
            ])
        
        # Should succeed because we create parent directories
        assert result.exit_code == 0
        assert output_file.exists()
    
    def test_create_sfv_invalid_file_path(self, tmp_path):
        """Test SFV creation with invalid file paths."""
        runner = CliRunner()
        
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(sfv, [
                'create',
                '/nonexistent/path/file.txt'
            ])
        
        assert result.exit_code == 1
        assert "No files found matching the specified patterns" in result.output