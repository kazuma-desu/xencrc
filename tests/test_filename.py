"""Tests for filename manipulation functionality."""

import pytest
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from src.xencrc.core.filename import FilenameManager
from src.xencrc.core.models import FileOperation, OperationType
from src.xencrc.utils.exceptions import (
    FileNotFoundError,
    FileAccessError,
    PatternNotFoundError
)


class TestFilenameManager:
    """Test the FilenameManager class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.manager = FilenameManager()
        self.unsafe_manager = FilenameManager(allow_unsafe_patterns=True)
        self.temp_dir = Path(tempfile.mkdtemp())
    
    def teardown_method(self):
        """Clean up test fixtures."""
        # Clean up temp directory
        for file in self.temp_dir.rglob('*'):
            if file.is_file():
                file.unlink()
        self.temp_dir.rmdir()
    
    def create_test_file(self, name: str, content: bytes = b"test content") -> Path:
        """Create a test file with known content."""
        filepath = self.temp_dir / name
        filepath.write_bytes(content)
        return filepath


class TestAddCRC32ToFilename:
    """Test adding CRC32 to filenames."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.manager = FilenameManager()
        self.temp_dir = Path(tempfile.mkdtemp())
    
    def teardown_method(self):
        """Clean up test fixtures."""
        # Clean up temp directory
        for file in self.temp_dir.rglob('*'):
            if file.is_file():
                file.unlink()
        self.temp_dir.rmdir()
    
    def create_test_file(self, name: str, content: bytes = b"test content") -> Path:
        """Create a test file with known content."""
        filepath = self.temp_dir / name
        filepath.write_bytes(content)
        return filepath
    
    def test_add_crc32_before_extension(self):
        """Test adding CRC32 before file extension."""
        # Create test file with known content and CRC32
        test_file = self.create_test_file("test.txt", b"hello world")
        
        # Mock the CRC32 calculation to return known value
        with patch.object(self.manager.calculator, 'calculate_file_crc32', return_value="3610A686"):
            operation = self.manager.add_crc32_to_filename(test_file, position="before-ext")
        
        assert operation.original_path == test_file
        assert operation.new_path.name == "test[3610A686].txt"
        assert operation.operation_type == OperationType.ADD_CRC32
        assert operation.filename_changed is True
    
    def test_add_crc32_at_end(self):
        """Test adding CRC32 at end of filename."""
        test_file = self.create_test_file("test.txt", b"hello world")
        
        with patch.object(self.manager.calculator, 'calculate_file_crc32', return_value="3610A686"):
            operation = self.manager.add_crc32_to_filename(test_file, position="end")
        
        assert operation.new_path.name == "test.txt[3610A686]"
    
    def test_add_crc32_custom_format(self):
        """Test adding CRC32 with custom format template."""
        test_file = self.create_test_file("test.txt", b"hello world")
        
        with patch.object(self.manager.calculator, 'calculate_file_crc32', return_value="3610A686"):
            operation = self.manager.add_crc32_to_filename(
                test_file, 
                format_template="_{crc}_"
            )
        
        assert operation.new_path.name == "test_3610A686_.txt"
    
    def test_add_crc32_no_extension(self):
        """Test adding CRC32 to file without extension."""
        test_file = self.create_test_file("testfile", b"hello world")
        
        with patch.object(self.manager.calculator, 'calculate_file_crc32', return_value="3610A686"):
            operation = self.manager.add_crc32_to_filename(test_file)
        
        assert operation.new_path.name == "testfile[3610A686]"
    
    def test_add_crc32_file_already_has_crc32_no_force(self):
        """Test adding CRC32 when file already has one and force=False."""
        test_file = self.create_test_file("test[ABCD1234].txt", b"hello world")
        
        operation = self.manager.add_crc32_to_filename(test_file, force=False)
        
        # Should return operation with no change
        assert operation.original_path == test_file
        assert operation.new_path == test_file
        assert operation.filename_changed is False
    
    def test_add_crc32_file_already_has_crc32_with_force(self):
        """Test adding CRC32 when file already has one and force=True."""
        test_file = self.create_test_file("test[ABCD1234].txt", b"hello world")
        
        with patch.object(self.manager.calculator, 'calculate_file_crc32', return_value="3610A686"):
            operation = self.manager.add_crc32_to_filename(test_file, force=True)
        
        # Should replace existing CRC32
        assert operation.new_path.name == "test[3610A686].txt"
        assert operation.filename_changed is True
    
    def test_add_crc32_file_not_found(self):
        """Test adding CRC32 to non-existent file."""
        non_existent = self.temp_dir / "nonexistent.txt"
        
        with pytest.raises(FileNotFoundError):
            self.manager.add_crc32_to_filename(non_existent)
    
    def test_add_crc32_directory_path(self):
        """Test adding CRC32 to directory path (should fail)."""
        with pytest.raises(FileAccessError):
            self.manager.add_crc32_to_filename(self.temp_dir)
    
    def test_add_crc32_permission_error(self):
        """Test adding CRC32 when file can't be read."""
        test_file = self.create_test_file("test.txt", b"hello world")
        
        # Mock permission error during CRC32 calculation
        with patch.object(self.manager.calculator, 'calculate_file_crc32', 
                         side_effect=PermissionError("Permission denied")):
            with pytest.raises(FileAccessError):
                self.manager.add_crc32_to_filename(test_file)


class TestRemoveCRC32FromFilename:
    """Test removing CRC32 from filenames."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.manager = FilenameManager()
        self.temp_dir = Path(tempfile.mkdtemp())
    
    def teardown_method(self):
        """Clean up test fixtures."""
        # Clean up temp directory
        for file in self.temp_dir.rglob('*'):
            if file.is_file():
                file.unlink()
        self.temp_dir.rmdir()
    
    def create_test_file(self, name: str, content: bytes = b"test content") -> Path:
        """Create a test file with known content."""
        filepath = self.temp_dir / name
        filepath.write_bytes(content)
        return filepath
    
    def test_remove_crc32_bracket_format(self):
        """Test removing CRC32 in bracket format."""
        test_file = self.create_test_file("test[ABCD1234].txt", b"content")
        
        operation = self.manager.remove_crc32_from_filename(test_file)
        
        assert operation.original_path == test_file
        assert operation.new_path.name == "test.txt"
        assert operation.operation_type == OperationType.REMOVE_CRC32
        assert operation.filename_changed is True
    
    def test_remove_crc32_parentheses_format(self):
        """Test removing CRC32 in parentheses format."""
        test_file = self.create_test_file("test(ABCD1234).txt", b"content")
        
        operation = self.manager.remove_crc32_from_filename(test_file)
        
        assert operation.new_path.name == "test.txt"
    

    
    def test_remove_crc32_custom_pattern(self):
        """Test removing CRC32 with custom pattern."""
        test_file = self.create_test_file("test-ABCD1234-file.txt", b"content")
        
        operation = self.manager.remove_crc32_from_filename(
            test_file, 
            custom_pattern=r'-([A-Fa-f0-9]{8})-'
        )
        
        assert operation.new_path.name == "testfile.txt"
    
    def test_remove_crc32_multiple_patterns_remove_first(self):
        """Test removing only first CRC32 when multiple exist."""
        test_file = self.create_test_file("test[ABCD1234](EF125678).txt", b"content")
        
        operation = self.manager.remove_crc32_from_filename(test_file, remove_all=False)
        
        # Should remove the first match (bracket format)
        assert operation.new_path.name == "test(EF125678).txt"
    
    def test_remove_crc32_multiple_patterns_remove_all(self):
        """Test removing all CRC32 patterns when multiple exist."""
        test_file = self.create_test_file("test[ABCD1234](EF125678).txt", b"content")
        
        operation = self.manager.remove_crc32_from_filename(test_file, remove_all=True)
        
        # Should remove all CRC32 patterns
        assert operation.new_path.name == "test.txt"
    
    def test_remove_crc32_multiple_patterns_remove_all_proper(self):
        """Test removing all CRC32 patterns when multiple exist with proper patterns."""
        test_file = self.create_test_file("test[ABCD1234](EF125678)file.txt", b"content")
        
        operation = self.manager.remove_crc32_from_filename(test_file, remove_all=True)
        
        # Should remove both bracket and parentheses patterns
        assert operation.new_path.name == "testfile.txt"
    
    def test_remove_crc32_no_pattern_found(self):
        """Test removing CRC32 when no pattern exists."""
        test_file = self.create_test_file("test.txt", b"content")
        
        operation = self.manager.remove_crc32_from_filename(test_file)
        
        # Should return operation with no change
        assert operation.original_path == test_file
        assert operation.new_path == test_file
        assert operation.filename_changed is False
    



class TestExtractCRC32FromFilename:
    """Test extracting CRC32 from filenames."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.manager = FilenameManager()
        self.temp_dir = Path(tempfile.mkdtemp())
    
    def teardown_method(self):
        """Clean up test fixtures."""
        # Clean up temp directory
        for file in self.temp_dir.rglob('*'):
            if file.is_file():
                file.unlink()
        self.temp_dir.rmdir()
    
    def create_test_file(self, name: str, content: bytes = b"test content") -> Path:
        """Create a test file with known content."""
        filepath = self.temp_dir / name
        filepath.write_bytes(content)
        return filepath
    
    def test_extract_crc32_bracket_format(self):
        """Test extracting CRC32 from bracket format."""
        test_file = self.create_test_file("test[ABCD1234].txt", b"content")
        
        crc32 = self.manager.extract_crc32_from_filename(test_file)
        
        assert crc32 == "ABCD1234"
    
    def test_extract_crc32_parentheses_format(self):
        """Test extracting CRC32 from parentheses format."""
        test_file = self.create_test_file("test(abcd1234).txt", b"content")
        
        crc32 = self.manager.extract_crc32_from_filename(test_file)
        
        assert crc32 == "ABCD1234"  # Should be normalized to uppercase
    
    def test_extract_crc32_custom_pattern(self):
        """Test extracting CRC32 with custom pattern."""
        test_file = self.create_test_file("test-ABCD1234-file.txt", b"content")
        
        crc32 = self.manager.extract_crc32_from_filename(
            test_file, 
            custom_pattern=r'-([A-Fa-f0-9]{8})-'
        )
        
        assert crc32 == "ABCD1234"
    
    def test_extract_crc32_no_pattern(self):
        """Test extracting CRC32 when no pattern exists."""
        test_file = self.create_test_file("test.txt", b"content")
        
        crc32 = self.manager.extract_crc32_from_filename(test_file)
        
        assert crc32 is None
    
    def test_extract_crc32_multiple_patterns(self):
        """Test extracting CRC32 when multiple patterns exist (should return first)."""
        test_file = self.create_test_file("test[ABCD1234](EF125678).txt", b"content")
        
        crc32 = self.manager.extract_crc32_from_filename(test_file)
        
        assert crc32 == "ABCD1234"  # Should return first match
    



class TestBatchProcessFiles:
    """Test batch processing of multiple files."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.manager = FilenameManager()
        self.temp_dir = Path(tempfile.mkdtemp())
    
    def teardown_method(self):
        """Clean up test fixtures."""
        # Clean up temp directory
        for file in self.temp_dir.rglob('*'):
            if file.is_file():
                file.unlink()
        self.temp_dir.rmdir()
    
    def create_test_file(self, name: str, content: bytes = b"test content") -> Path:
        """Create a test file with known content."""
        filepath = self.temp_dir / name
        filepath.write_bytes(content)
        return filepath
    
    def test_batch_add_crc32(self):
        """Test batch adding CRC32 to multiple files."""
        files = [
            self.create_test_file("file1.txt", b"content1"),
            self.create_test_file("file2.txt", b"content2"),
            self.create_test_file("file3.txt", b"content3")
        ]
        
        with patch.object(self.manager.calculator, 'calculate_file_crc32', 
                         side_effect=["AAAA1111", "BBBB2222", "CCCC3333"]):
            operations = self.manager.batch_process_files(files, "add")
        
        assert len(operations) == 3
        assert all(op.operation_type == OperationType.ADD_CRC32 for op in operations)
        assert operations[0].new_path.name == "file1[AAAA1111].txt"
        assert operations[1].new_path.name == "file2[BBBB2222].txt"
        assert operations[2].new_path.name == "file3[CCCC3333].txt"
    
    def test_batch_remove_crc32(self):
        """Test batch removing CRC32 from multiple files."""
        files = [
            self.create_test_file("file1[AAAA1111].txt", b"content1"),
            self.create_test_file("file2[BBBB2222].txt", b"content2"),
            self.create_test_file("file3.txt", b"content3")  # No CRC32
        ]
        
        operations = self.manager.batch_process_files(files, "remove")
        
        assert len(operations) == 3
        assert all(op.operation_type == OperationType.REMOVE_CRC32 for op in operations)
        assert operations[0].new_path.name == "file1.txt"
        assert operations[1].new_path.name == "file2.txt"
        assert operations[2].new_path.name == "file3.txt"  # No change
    
    def test_batch_process_with_errors(self):
        """Test batch processing with some files causing errors."""
        files = [
            self.create_test_file("file1.txt", b"content1"),
            self.temp_dir / "nonexistent.txt",  # Doesn't exist
            self.create_test_file("file3.txt", b"content3")
        ]
        
        with patch.object(self.manager.calculator, 'calculate_file_crc32', 
                         side_effect=["AAAA1111", "CCCC3333"]):
            operations = self.manager.batch_process_files(files, "add")
        
        assert len(operations) == 3
        # First and third should succeed, second should create error operation
        assert operations[0].new_path.name == "file1[AAAA1111].txt"
        assert operations[1].original_path == operations[1].new_path  # No change for error
        assert operations[2].new_path.name == "file3[CCCC3333].txt"
    
    def test_batch_process_invalid_operation(self):
        """Test batch processing with invalid operation type."""
        files = [self.create_test_file("file1.txt", b"content1")]
        
        with pytest.raises(ValueError, match="Unsupported operation"):
            self.manager.batch_process_files(files, "invalid_operation")


class TestExecuteOperations:
    """Test executing file operations."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.manager = FilenameManager()
        self.temp_dir = Path(tempfile.mkdtemp())
    
    def teardown_method(self):
        """Clean up test fixtures."""
        # Clean up temp directory
        for file in self.temp_dir.rglob('*'):
            if file.is_file():
                file.unlink()
        self.temp_dir.rmdir()
    
    def create_test_file(self, name: str, content: bytes = b"test content") -> Path:
        """Create a test file with known content."""
        filepath = self.temp_dir / name
        filepath.write_bytes(content)
        return filepath
    
    def test_execute_operation_success(self):
        """Test successful execution of file operation."""
        original_file = self.create_test_file("test.txt", b"content")
        new_path = self.temp_dir / "test[ABCD1234].txt"
        
        operation = FileOperation(
            original_path=original_file,
            new_path=new_path,
            operation_type=OperationType.ADD_CRC32,
            dry_run=False
        )
        
        result = self.manager.execute_operation(operation)
        
        assert result is True
        assert not original_file.exists()
        assert new_path.exists()
        assert new_path.read_bytes() == b"content"
    
    def test_execute_operation_dry_run(self):
        """Test dry run execution (should not actually rename)."""
        original_file = self.create_test_file("test.txt", b"content")
        new_path = self.temp_dir / "test[ABCD1234].txt"
        
        operation = FileOperation(
            original_path=original_file,
            new_path=new_path,
            operation_type=OperationType.ADD_CRC32,
            dry_run=True
        )
        
        result = self.manager.execute_operation(operation)
        
        assert result is True
        assert original_file.exists()  # Original should still exist
        assert not new_path.exists()   # New should not exist
    
    def test_execute_operation_no_change(self):
        """Test executing operation with no filename change."""
        original_file = self.create_test_file("test.txt", b"content")
        
        operation = FileOperation(
            original_path=original_file,
            new_path=original_file,  # Same path
            operation_type=OperationType.ADD_CRC32,
            dry_run=False
        )
        
        result = self.manager.execute_operation(operation)
        
        assert result is True
        assert original_file.exists()
    
    def test_execute_operation_target_exists(self):
        """Test executing operation when target file already exists."""
        original_file = self.create_test_file("test.txt", b"content")
        target_file = self.create_test_file("test[ABCD1234].txt", b"existing")
        
        operation = FileOperation(
            original_path=original_file,
            new_path=target_file,
            operation_type=OperationType.ADD_CRC32,
            dry_run=False
        )
        
        with pytest.raises(FileAccessError, match="Target file already exists"):
            self.manager.execute_operation(operation)
    
    def test_execute_operations_multiple(self):
        """Test executing multiple operations."""
        files = [
            self.create_test_file("file1.txt", b"content1"),
            self.create_test_file("file2.txt", b"content2")
        ]
        
        operations = [
            FileOperation(
                original_path=files[0],
                new_path=self.temp_dir / "file1[AAAA1111].txt",
                operation_type=OperationType.ADD_CRC32,
                dry_run=False
            ),
            FileOperation(
                original_path=files[1],
                new_path=self.temp_dir / "file2[BBBB2222].txt",
                operation_type=OperationType.ADD_CRC32,
                dry_run=False
            )
        ]
        
        results = self.manager.execute_operations(operations)
        
        assert results == [True, True]
        assert not files[0].exists()
        assert not files[1].exists()
        assert (self.temp_dir / "file1[AAAA1111].txt").exists()
        assert (self.temp_dir / "file2[BBBB2222].txt").exists()


class TestInsertCRC32AtPosition:
    """Test the internal _insert_crc32_at_position method."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.manager = FilenameManager()
    
    def test_insert_before_extension(self):
        """Test inserting CRC32 before file extension."""
        result = self.manager._insert_crc32_at_position("test.txt", "[ABCD1234]", "before-ext")
        assert result == "test[ABCD1234].txt"
    
    def test_insert_before_extension_no_extension(self):
        """Test inserting CRC32 before extension when file has no extension."""
        result = self.manager._insert_crc32_at_position("testfile", "[ABCD1234]", "before-ext")
        assert result == "testfile[ABCD1234]"
    
    def test_insert_at_end(self):
        """Test inserting CRC32 at end of filename."""
        result = self.manager._insert_crc32_at_position("test.txt", "[ABCD1234]", "end")
        assert result == "test.txt[ABCD1234]"
    
    def test_insert_invalid_position(self):
        """Test inserting CRC32 with invalid position."""
        with pytest.raises(ValueError, match="Unsupported position"):
            self.manager._insert_crc32_at_position("test.txt", "[ABCD1234]", "invalid")
    
    def test_insert_multiple_extensions(self):
        """Test inserting CRC32 with multiple extensions."""
        result = self.manager._insert_crc32_at_position("test.tar.gz", "[ABCD1234]", "before-ext")
        assert result == "test.tar[ABCD1234].gz"  # Should use last extension



class TestUnsafePatterns:
    """Test unsafe pattern functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.safe_manager = FilenameManager(allow_unsafe_patterns=False)
        self.unsafe_manager = FilenameManager(allow_unsafe_patterns=True)
        self.temp_dir = Path(tempfile.mkdtemp())
    
    def teardown_method(self):
        """Clean up test fixtures."""
        # Clean up temp directory
        for file in self.temp_dir.rglob('*'):
            if file.is_file():
                file.unlink()
        self.temp_dir.rmdir()
    
    def create_test_file(self, name: str, content: bytes = b"test content") -> Path:
        """Create a test file with known content."""
        filepath = self.temp_dir / name
        filepath.write_bytes(content)
        return filepath
    
    def test_safe_patterns_only_by_default(self):
        """Test that unsafe patterns are not matched by default."""
        # Underscore at end - should not match with safe patterns only
        test_file = self.create_test_file("test_ABCD1234.txt", b"content")
        
        crc32_safe = self.safe_manager.extract_crc32_from_filename(test_file)
        crc32_unsafe = self.unsafe_manager.extract_crc32_from_filename(test_file)
        
        assert crc32_safe is None  # Safe manager should not find it
        assert crc32_unsafe == "ABCD1234"  # Unsafe manager should find it
    

    
    def test_safe_patterns_work_in_both_modes(self):
        """Test that safe patterns work in both safe and unsafe modes."""
        test_file = self.create_test_file("test[ABCD1234].txt", b"content")
        
        crc32_safe = self.safe_manager.extract_crc32_from_filename(test_file)
        crc32_unsafe = self.unsafe_manager.extract_crc32_from_filename(test_file)
        
        assert crc32_safe == "ABCD1234"
        assert crc32_unsafe == "ABCD1234"
    
    def test_remove_unsafe_pattern_safe_mode(self):
        """Test removing unsafe pattern with safe mode (should not match)."""
        test_file = self.create_test_file("test_ABCD1234.txt", b"content")
        
        operation_safe = self.safe_manager.remove_crc32_from_filename(test_file)
        operation_unsafe = self.unsafe_manager.remove_crc32_from_filename(test_file)
        
        # Safe mode should not change filename
        assert operation_safe.filename_changed is False
        assert operation_safe.new_path.name == "test_ABCD1234.txt"
        
        # Unsafe mode should remove the CRC32
        assert operation_unsafe.filename_changed is True
        assert operation_unsafe.new_path.name == "test.txt"
    
    def test_dynamic_pattern_switching(self):
        """Test dynamically enabling/disabling unsafe patterns."""
        test_file = self.create_test_file("test_ABCD1234.txt", b"content")
        
        # Start with safe patterns
        manager = FilenameManager(allow_unsafe_patterns=False)
        crc32_before = manager.extract_crc32_from_filename(test_file)
        assert crc32_before is None
        
        # Enable unsafe patterns
        manager.patterns.set_allow_unsafe_patterns(True)
        crc32_after = manager.extract_crc32_from_filename(test_file)
        assert crc32_after == "ABCD1234"
        
        # Disable unsafe patterns again
        manager.patterns.set_allow_unsafe_patterns(False)
        crc32_disabled = manager.extract_crc32_from_filename(test_file)
        assert crc32_disabled is None