"""Tests for file operation utilities."""

import os
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from src.xencrc.utils.exceptions import FileAccessError, FileNotFoundError
from src.xencrc.utils.file_ops import (
    FileOperations,
    expand_file_patterns,
    validate_file_list,
)


class TestFileOperations:
    """Test cases for FileOperations class."""

    def test_init_default(self):
        """Test FileOperations initialization with defaults."""
        file_ops = FileOperations()
        assert file_ops.follow_symlinks is False

    def test_init_with_symlinks(self):
        """Test FileOperations initialization with symlink following."""
        file_ops = FileOperations(follow_symlinks=True)
        assert file_ops.follow_symlinks is True

    def test_validate_file_access_success(self, tmp_path):
        """Test successful file access validation."""
        test_file = tmp_path / "test.txt"
        test_file.write_text("test content")
        
        file_ops = FileOperations()
        # Should not raise any exception
        file_ops.validate_file_access(test_file)

    def test_validate_file_access_not_found(self, tmp_path):
        """Test file access validation with non-existent file."""
        test_file = tmp_path / "nonexistent.txt"
        
        file_ops = FileOperations()
        with pytest.raises(FileNotFoundError, match="File not found"):
            file_ops.validate_file_access(test_file)

    def test_validate_file_access_directory(self, tmp_path):
        """Test file access validation with directory instead of file."""
        test_dir = tmp_path / "testdir"
        test_dir.mkdir()
        
        file_ops = FileOperations()
        with pytest.raises(FileAccessError, match="Path is not a file"):
            file_ops.validate_file_access(test_dir)

    def test_validate_file_access_permission_error(self, tmp_path):
        """Test file access validation with permission error."""
        test_file = tmp_path / "test.txt"
        test_file.write_text("test content")
        
        # Make file unreadable
        test_file.chmod(0o000)
        
        file_ops = FileOperations()
        try:
            with pytest.raises(FileAccessError, match="Cannot read file"):
                file_ops.validate_file_access(test_file)
        finally:
            # Restore permissions for cleanup
            test_file.chmod(0o644)

    def test_validate_files_access_mixed(self, tmp_path, capsys):
        """Test validation of multiple files with mixed accessibility."""
        # Create accessible file
        good_file = tmp_path / "good.txt"
        good_file.write_text("content")
        
        # Non-existent file
        bad_file = tmp_path / "nonexistent.txt"
        
        # Directory (not a file)
        bad_dir = tmp_path / "directory"
        bad_dir.mkdir()
        
        file_ops = FileOperations()
        result = file_ops.validate_files_access([good_file, bad_file, bad_dir])
        
        # Should return only the accessible file
        assert result == [good_file]
        
        # Should have printed warnings
        captured = capsys.readouterr()
        assert "Warning:" in captured.out
        assert "File not found" in captured.out
        assert "Path is not a file" in captured.out

    def test_get_relative_path_success(self, tmp_path):
        """Test getting relative path successfully."""
        base_dir = tmp_path
        sub_file = tmp_path / "subdir" / "file.txt"
        sub_file.parent.mkdir()
        sub_file.write_text("content")
        
        file_ops = FileOperations()
        result = file_ops.get_relative_path(sub_file, base_dir)
        
        assert result == Path("subdir") / "file.txt"

    def test_get_relative_path_outside_base(self, tmp_path):
        """Test getting relative path for file outside base directory."""
        base_dir = tmp_path / "base"
        base_dir.mkdir()
        
        outside_file = tmp_path / "outside.txt"
        outside_file.write_text("content")
        
        file_ops = FileOperations()
        result = file_ops.get_relative_path(outside_file, base_dir)
        
        # Should return absolute path when file is outside base
        assert result == outside_file.resolve()

    def test_ensure_directory_exists_new(self, tmp_path):
        """Test creating new directory."""
        new_dir = tmp_path / "new" / "nested" / "dir"
        
        file_ops = FileOperations()
        file_ops.ensure_directory_exists(new_dir)
        
        assert new_dir.exists()
        assert new_dir.is_dir()

    def test_ensure_directory_exists_existing(self, tmp_path):
        """Test ensuring existing directory exists."""
        existing_dir = tmp_path / "existing"
        existing_dir.mkdir()
        
        file_ops = FileOperations()
        # Should not raise exception
        file_ops.ensure_directory_exists(existing_dir)
        
        assert existing_dir.exists()

    @patch("pathlib.Path.mkdir")
    def test_ensure_directory_exists_permission_error(self, mock_mkdir, tmp_path):
        """Test directory creation with permission error."""
        mock_mkdir.side_effect = PermissionError("Access denied")
        
        new_dir = tmp_path / "forbidden"
        
        file_ops = FileOperations()
        with pytest.raises(FileAccessError, match="Cannot create directory"):
            file_ops.ensure_directory_exists(new_dir)

    def test_is_writable_directory_success(self, tmp_path):
        """Test checking writable directory."""
        file_ops = FileOperations()
        result = file_ops.is_writable_directory(tmp_path)
        assert result is True

    def test_is_writable_directory_nonexistent(self, tmp_path):
        """Test checking non-existent directory."""
        nonexistent = tmp_path / "nonexistent"
        
        file_ops = FileOperations()
        result = file_ops.is_writable_directory(nonexistent)
        assert result is False

    def test_is_writable_directory_file(self, tmp_path):
        """Test checking file instead of directory."""
        test_file = tmp_path / "file.txt"
        test_file.write_text("content")
        
        file_ops = FileOperations()
        result = file_ops.is_writable_directory(test_file)
        assert result is False

    def test_is_excluded_no_patterns(self, tmp_path):
        """Test exclusion check with no patterns."""
        test_file = tmp_path / "test.txt"
        
        file_ops = FileOperations()
        result = file_ops._is_excluded(test_file, [], tmp_path)
        assert result is False

    def test_is_excluded_filename_match(self, tmp_path):
        """Test exclusion by filename pattern."""
        test_file = tmp_path / "test.tmp"
        
        file_ops = FileOperations()
        result = file_ops._is_excluded(test_file, ["*.tmp"], tmp_path)
        assert result is True

    def test_is_excluded_path_match(self, tmp_path):
        """Test exclusion by full path pattern."""
        sub_dir = tmp_path / "cache"
        sub_dir.mkdir()
        test_file = sub_dir / "file.txt"
        
        file_ops = FileOperations()
        result = file_ops._is_excluded(test_file, ["cache/*"], tmp_path)
        assert result is True

    def test_is_excluded_no_match(self, tmp_path):
        """Test no exclusion when patterns don't match."""
        test_file = tmp_path / "test.txt"
        
        file_ops = FileOperations()
        result = file_ops._is_excluded(test_file, ["*.tmp", "*.log"], tmp_path)
        assert result is False

    def test_expand_glob_patterns_simple_files(self, tmp_path):
        """Test expanding simple file patterns."""
        # Create test files
        file1 = tmp_path / "test1.txt"
        file2 = tmp_path / "test2.txt"
        file3 = tmp_path / "other.log"
        
        file1.write_text("content1")
        file2.write_text("content2")
        file3.write_text("content3")
        
        file_ops = FileOperations()
        result = file_ops.expand_glob_patterns(
            ["*.txt"], base_dir=tmp_path
        )
        
        assert len(result) == 2
        assert file1.resolve() in result
        assert file2.resolve() in result
        assert file3.resolve() not in result

    def test_expand_glob_patterns_with_exclusions(self, tmp_path):
        """Test expanding patterns with exclusions."""
        # Create test files
        file1 = tmp_path / "test1.txt"
        file2 = tmp_path / "test2.txt"
        file3 = tmp_path / "backup.txt"
        
        file1.write_text("content1")
        file2.write_text("content2")
        file3.write_text("content3")
        
        file_ops = FileOperations()
        result = file_ops.expand_glob_patterns(
            ["*.txt"], exclude_patterns=["backup*"], base_dir=tmp_path
        )
        
        assert len(result) == 2
        assert file1.resolve() in result
        assert file2.resolve() in result
        assert file3.resolve() not in result

    def test_expand_glob_patterns_recursive(self, tmp_path):
        """Test recursive pattern expansion."""
        # Create nested structure
        sub_dir = tmp_path / "subdir"
        sub_dir.mkdir()
        
        file1 = tmp_path / "root.txt"
        file2 = sub_dir / "nested.txt"
        
        file1.write_text("content1")
        file2.write_text("content2")
        
        file_ops = FileOperations()
        result = file_ops.expand_glob_patterns(
            ["*.txt"], recursive=True, base_dir=tmp_path
        )
        
        assert len(result) == 2
        assert file1.resolve() in result
        assert file2.resolve() in result

    def test_expand_glob_patterns_directory_input(self, tmp_path):
        """Test expanding when input is a directory."""
        # Create files in directory
        file1 = tmp_path / "file1.txt"
        file2 = tmp_path / "file2.txt"
        
        file1.write_text("content1")
        file2.write_text("content2")
        
        file_ops = FileOperations()
        result = file_ops.expand_glob_patterns([str(tmp_path)])
        
        assert len(result) == 2
        assert file1.resolve() in result
        assert file2.resolve() in result

    def test_expand_glob_patterns_specific_file(self, tmp_path):
        """Test expanding specific file (not a pattern)."""
        test_file = tmp_path / "specific.txt"
        test_file.write_text("content")
        
        file_ops = FileOperations()
        result = file_ops.expand_glob_patterns([str(test_file)])
        
        assert len(result) == 1
        assert test_file.resolve() in result

    def test_expand_glob_patterns_nonexistent_specific_file(self, tmp_path):
        """Test expanding non-existent specific file."""
        nonexistent = tmp_path / "nonexistent.txt"
        
        file_ops = FileOperations()
        result = file_ops.expand_glob_patterns([str(nonexistent)])
        
        assert len(result) == 0

    @patch("pathlib.Path.iterdir")
    def test_expand_glob_patterns_permission_error(self, mock_iterdir, tmp_path):
        """Test handling permission errors during expansion."""
        mock_iterdir.side_effect = PermissionError("Access denied")
        
        file_ops = FileOperations()
        with pytest.raises(FileAccessError, match="Cannot access directory"):
            file_ops.expand_glob_patterns([str(tmp_path)])

    def test_get_files_in_directory(self, tmp_path):
        """Test getting files in single directory."""
        # Create files and subdirectory
        file1 = tmp_path / "file1.txt"
        file2 = tmp_path / "file2.txt"
        sub_dir = tmp_path / "subdir"
        sub_dir.mkdir()
        sub_file = sub_dir / "subfile.txt"
        
        file1.write_text("content1")
        file2.write_text("content2")
        sub_file.write_text("subcontent")
        
        file_ops = FileOperations()
        result = list(file_ops._get_files_in_directory(tmp_path, []))
        
        # Should only get files in root directory, not subdirectory
        assert len(result) == 2
        assert file1.resolve() in result
        assert file2.resolve() in result
        assert sub_file.resolve() not in result

    def test_get_files_recursive(self, tmp_path):
        """Test getting files recursively."""
        # Create nested structure
        file1 = tmp_path / "file1.txt"
        sub_dir = tmp_path / "subdir"
        sub_dir.mkdir()
        sub_file = sub_dir / "subfile.txt"
        
        file1.write_text("content1")
        sub_file.write_text("subcontent")
        
        file_ops = FileOperations()
        result = list(file_ops._get_files_recursive(tmp_path, [], tmp_path))
        
        assert len(result) == 2
        assert file1.resolve() in result
        assert sub_file.resolve() in result

    def test_get_files_recursive_with_exclusions(self, tmp_path):
        """Test recursive file getting with exclusions."""
        # Create structure with files to exclude
        file1 = tmp_path / "file1.txt"
        file2 = tmp_path / "backup.txt"
        sub_dir = tmp_path / "cache"
        sub_dir.mkdir()
        sub_file = sub_dir / "cached.txt"
        
        file1.write_text("content1")
        file2.write_text("backup")
        sub_file.write_text("cached")
        
        file_ops = FileOperations()
        result = list(file_ops._get_files_recursive(
            tmp_path, ["backup*", "cache/*"], tmp_path
        ))
        
        # Should exclude backup.txt and anything in cache directory
        assert len(result) == 1
        assert file1.resolve() in result
        assert file2.resolve() not in result
        assert sub_file.resolve() not in result


class TestConvenienceFunctions:
    """Test cases for convenience functions."""

    def test_expand_file_patterns(self, tmp_path):
        """Test expand_file_patterns convenience function."""
        file1 = tmp_path / "test1.txt"
        file2 = tmp_path / "test2.txt"
        
        file1.write_text("content1")
        file2.write_text("content2")
        
        result = expand_file_patterns(
            ["*.txt"], base_dir=tmp_path
        )
        
        assert len(result) == 2
        assert file1.resolve() in result
        assert file2.resolve() in result

    def test_expand_file_patterns_with_options(self, tmp_path):
        """Test expand_file_patterns with all options."""
        # Create nested structure
        sub_dir = tmp_path / "subdir"
        sub_dir.mkdir()
        
        file1 = tmp_path / "test.txt"
        file2 = sub_dir / "nested.txt"
        file3 = tmp_path / "backup.txt"
        
        file1.write_text("content1")
        file2.write_text("content2")
        file3.write_text("backup")
        
        result = expand_file_patterns(
            ["*.txt"],
            recursive=True,
            exclude_patterns=["backup*"],
            base_dir=tmp_path,
            follow_symlinks=True,
        )
        
        assert len(result) == 2
        assert file1.resolve() in result
        assert file2.resolve() in result
        assert file3.resolve() not in result

    def test_validate_file_list(self, tmp_path, capsys):
        """Test validate_file_list convenience function."""
        good_file = tmp_path / "good.txt"
        bad_file = tmp_path / "nonexistent.txt"
        
        good_file.write_text("content")
        
        result = validate_file_list([good_file, bad_file])
        
        assert result == [good_file]
        
        # Should have printed warning
        captured = capsys.readouterr()
        assert "Warning:" in captured.out


class TestSymlinkHandling:
    """Test cases for symbolic link handling."""

    def test_follow_symlinks_disabled(self, tmp_path):
        """Test that symlinks are ignored when follow_symlinks=False."""
        # Create file and symlink
        real_file = tmp_path / "real.txt"
        real_file.write_text("content")
        
        symlink = tmp_path / "link.txt"
        try:
            symlink.symlink_to(real_file)
        except OSError:
            # Skip test if symlinks not supported (e.g., Windows without admin)
            pytest.skip("Symlinks not supported on this system")
        
        file_ops = FileOperations(follow_symlinks=False)
        result = list(file_ops._get_files_in_directory(tmp_path, []))
        
        # Should only include real file, not symlink
        assert len(result) == 1
        assert real_file.resolve() in result

    def test_follow_symlinks_enabled(self, tmp_path):
        """Test that symlinks are followed when follow_symlinks=True."""
        # Create file and symlink
        real_file = tmp_path / "real.txt"
        real_file.write_text("content")
        
        symlink = tmp_path / "link.txt"
        try:
            symlink.symlink_to(real_file)
        except OSError:
            # Skip test if symlinks not supported
            pytest.skip("Symlinks not supported on this system")
        
        file_ops = FileOperations(follow_symlinks=True)
        result = list(file_ops._get_files_in_directory(tmp_path, []))
        
        # Should include both real file and symlink
        assert len(result) == 2
        assert real_file.resolve() in result
        assert symlink.resolve() in result