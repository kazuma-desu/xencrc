"""Tests for XenCRC data models."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import pytest

from xencrc.core.models import FileOperation
from xencrc.core.models import OperationType
from xencrc.core.models import VerificationResult
from xencrc.core.models import VerificationStatus


class TestVerificationStatus:
    """Test VerificationStatus enum."""

    def test_enum_values(self):
        """Test that enum has expected values."""
        assert VerificationStatus.PASS.value == "pass"
        assert VerificationStatus.FAIL.value == "fail"
        assert VerificationStatus.ERROR.value == "error"
        assert VerificationStatus.MISSING.value == "missing"


class TestOperationType:
    """Test OperationType enum."""

    def test_enum_values(self):
        """Test that enum has expected values."""
        assert OperationType.ADD_CRC32.value == "add_crc32"
        assert OperationType.REMOVE_CRC32.value == "remove_crc32"


class TestVerificationResult:
    """Test VerificationResult dataclass and validation."""

    def test_valid_pass_result(self):
        """Test creating a valid PASS verification result."""
        result = VerificationResult(
            filepath=Path("test.txt"),
            expected_crc32="ABCD1234",
            actual_crc32="ABCD1234",
            status=VerificationStatus.PASS,
        )

        assert result.filepath == Path("test.txt")
        assert result.expected_crc32 == "ABCD1234"
        assert result.actual_crc32 == "ABCD1234"
        assert result.status == VerificationStatus.PASS
        assert result.is_success is True
        assert result.has_error is False
        assert result.crc32_mismatch is False

    def test_valid_fail_result(self):
        """Test creating a valid FAIL verification result."""
        result = VerificationResult(
            filepath=Path("test.txt"),
            expected_crc32="ABCD1234",
            actual_crc32="EFAB5678",
            status=VerificationStatus.FAIL,
        )

        assert result.status == VerificationStatus.FAIL
        assert result.is_success is False
        assert result.has_error is False
        assert result.crc32_mismatch is True

    def test_valid_error_result(self):
        """Test creating a valid ERROR verification result."""
        result = VerificationResult(
            filepath=Path("test.txt"),
            expected_crc32=None,
            actual_crc32=None,
            status=VerificationStatus.ERROR,
            error_message="File not found",
        )

        assert result.status == VerificationStatus.ERROR
        assert result.error_message == "File not found"
        assert result.is_success is False
        assert result.has_error is True
        assert result.crc32_mismatch is False

    def test_valid_missing_result(self):
        """Test creating a valid MISSING verification result."""
        result = VerificationResult(
            filepath=Path("test.txt"),
            expected_crc32="ABCD1234",  # Can have expected CRC32 from SFV
            actual_crc32=None,  # But no actual CRC32 since file is missing
            status=VerificationStatus.MISSING,
        )

        assert result.status == VerificationStatus.MISSING
        assert result.is_success is False
        assert result.has_error is False
        assert result.crc32_mismatch is False

    def test_invalid_filepath_type(self):
        """Test validation fails with invalid filepath type."""
        with pytest.raises(ValueError, match="filepath must be a Path object"):
            VerificationResult(
                filepath="not_a_path",
                expected_crc32="ABCD1234",
                actual_crc32="ABCD1234",
                status=VerificationStatus.PASS,
            )

    def test_invalid_status_type(self):
        """Test validation fails with invalid status type."""
        with pytest.raises(
            ValueError, match="status must be a VerificationStatus enum"
        ):
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32="ABCD1234",
                actual_crc32="ABCD1234",
                status="pass",  # Should be enum, not string
            )

    def test_invalid_crc32_format_expected(self):
        """Test validation fails with invalid expected CRC32 format."""
        with pytest.raises(
            ValueError, match="expected_crc32 must be 8 hexadecimal characters"
        ):
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32="INVALID",
                actual_crc32="ABCD1234",
                status=VerificationStatus.PASS,
            )

    def test_invalid_crc32_format_actual(self):
        """Test validation fails with invalid actual CRC32 format."""
        with pytest.raises(
            ValueError, match="actual_crc32 must be 8 hexadecimal characters"
        ):
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32="ABCD1234",
                actual_crc32="TOOLONG123",
                status=VerificationStatus.PASS,
            )

    def test_invalid_crc32_non_hex(self):
        """Test validation fails with non-hex CRC32."""
        with pytest.raises(
            ValueError, match="expected_crc32 must be 8 hexadecimal characters"
        ):
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32="ABCG1234",  # G is not hex
                actual_crc32="ABCD1234",
                status=VerificationStatus.PASS,
            )

    def test_invalid_crc32_type(self):
        """Test validation fails with non-string CRC32."""
        with pytest.raises(ValueError, match="expected_crc32 must be a string"):
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32=12345678,  # Should be string
                actual_crc32="ABCD1234",
                status=VerificationStatus.PASS,
            )

    def test_pass_status_missing_expected_crc32(self):
        """Test validation fails for PASS status without expected CRC32."""
        with pytest.raises(
            ValueError,
            match="PASS status requires both expected and actual CRC32 values",
        ):
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32=None,
                actual_crc32="ABCD1234",
                status=VerificationStatus.PASS,
            )

    def test_pass_status_missing_actual_crc32(self):
        """Test validation fails for PASS status without actual CRC32."""
        with pytest.raises(
            ValueError,
            match="PASS status requires both expected and actual CRC32 values",
        ):
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32="ABCD1234",
                actual_crc32=None,
                status=VerificationStatus.PASS,
            )

    def test_pass_status_mismatched_crc32(self):
        """Test validation fails for PASS status with mismatched CRC32."""
        with pytest.raises(
            ValueError, match="PASS status requires matching CRC32 values"
        ):
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32="ABCD1234",
                actual_crc32="EFAB5678",
                status=VerificationStatus.PASS,
            )

    def test_fail_status_missing_expected_crc32(self):
        """Test validation fails for FAIL status without expected CRC32."""
        with pytest.raises(
            ValueError,
            match="FAIL status requires both expected and actual CRC32 values",
        ):
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32=None,
                actual_crc32="ABCD1234",
                status=VerificationStatus.FAIL,
            )

    def test_fail_status_matching_crc32(self):
        """Test validation fails for FAIL status with matching CRC32."""
        with pytest.raises(
            ValueError, match="FAIL status requires different CRC32 values"
        ):
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32="ABCD1234",
                actual_crc32="ABCD1234",
                status=VerificationStatus.FAIL,
            )

    def test_missing_status_with_actual_crc32(self):
        """Test validation fails for MISSING status with actual CRC32."""
        with pytest.raises(
            ValueError, match="MISSING status should not have actual CRC32"
        ):
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32="ABCD1234",
                actual_crc32="EFAB5678",  # This should not be allowed for MISSING
                status=VerificationStatus.MISSING,
            )

    def test_error_status_missing_error_message(self):
        """Test validation fails for ERROR status without error message."""
        with pytest.raises(
            ValueError, match="ERROR status requires a non-empty error message"
        ):
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32=None,
                actual_crc32=None,
                status=VerificationStatus.ERROR,
            )

    def test_error_status_empty_error_message(self):
        """Test validation fails for ERROR status with empty error message."""
        with pytest.raises(
            ValueError, match="ERROR status requires a non-empty error message"
        ):
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32=None,
                actual_crc32=None,
                status=VerificationStatus.ERROR,
                error_message="",
            )

    def test_error_status_whitespace_error_message(self):
        """Test validation fails for ERROR status with whitespace-only error message."""
        with pytest.raises(
            ValueError, match="ERROR status requires a non-empty error message"
        ):
            VerificationResult(
                filepath=Path("test.txt"),
                expected_crc32=None,
                actual_crc32=None,
                status=VerificationStatus.ERROR,
                error_message="   ",
            )

    def test_crc32_case_insensitive_pass(self):
        """Test that CRC32 comparison is case-insensitive for PASS status."""
        result = VerificationResult(
            filepath=Path("test.txt"),
            expected_crc32="abcd1234",
            actual_crc32="ABCD1234",
            status=VerificationStatus.PASS,
        )

        assert result.is_success is True

    def test_crc32_case_insensitive_fail(self):
        """Test that CRC32 comparison is case-insensitive for FAIL status."""
        result = VerificationResult(
            filepath=Path("test.txt"),
            expected_crc32="abcd1234",
            actual_crc32="EFAB5678",
            status=VerificationStatus.FAIL,
        )

        assert result.crc32_mismatch is True


class TestFileOperation:
    """Test FileOperation dataclass and validation."""

    def test_valid_add_operation_dry_run(self):
        """Test creating a valid ADD operation in dry-run mode."""
        operation = FileOperation(
            original_path=Path("test.txt"),
            new_path=Path("test[ABCD1234].txt"),
            operation_type=OperationType.ADD_CRC32,
            dry_run=True,
        )

        assert operation.original_path == Path("test.txt")
        assert operation.new_path == Path("test[ABCD1234].txt")
        assert operation.operation_type == OperationType.ADD_CRC32
        assert operation.dry_run is True
        assert operation.filename_changed is True
        assert operation.is_noop is False
        assert operation.operation_description == "Add CRC32 checksum"

    def test_valid_remove_operation_dry_run(self):
        """Test creating a valid REMOVE operation in dry-run mode."""
        operation = FileOperation(
            original_path=Path("test[ABCD1234].txt"),
            new_path=Path("test.txt"),
            operation_type=OperationType.REMOVE_CRC32,
            dry_run=True,
        )

        assert operation.operation_type == OperationType.REMOVE_CRC32
        assert operation.filename_changed is True
        assert operation.operation_description == "Remove CRC32 checksum"

    def test_valid_operation_with_existing_file(self):
        """Test creating operation with existing original file."""
        with NamedTemporaryFile(delete=False) as temp_file:
            temp_path = Path(temp_file.name)

        try:
            operation = FileOperation(
                original_path=temp_path,
                new_path=temp_path.with_name(
                    f"{temp_path.stem}[ABCD1234]{temp_path.suffix}"
                ),
                operation_type=OperationType.ADD_CRC32,
                dry_run=False,
            )

            assert operation.original_path == temp_path
            assert not operation.dry_run
        finally:
            if temp_path.exists():
                os.unlink(temp_path)

    def test_invalid_original_path_type(self):
        """Test validation fails with invalid original_path type."""
        with pytest.raises(ValueError, match="original_path must be a Path object"):
            FileOperation(
                original_path="not_a_path",
                new_path=Path("test[ABCD1234].txt"),
                operation_type=OperationType.ADD_CRC32,
                dry_run=True,
            )

    def test_invalid_new_path_type(self):
        """Test validation fails with invalid new_path type."""
        with pytest.raises(ValueError, match="new_path must be a Path object"):
            FileOperation(
                original_path=Path("test.txt"),
                new_path="not_a_path",
                operation_type=OperationType.ADD_CRC32,
                dry_run=True,
            )

    def test_invalid_operation_type(self):
        """Test validation fails with invalid operation_type."""
        with pytest.raises(
            ValueError, match="operation_type must be an OperationType enum"
        ):
            FileOperation(
                original_path=Path("test.txt"),
                new_path=Path("test[ABCD1234].txt"),
                operation_type="add_crc32",  # Should be enum, not string
                dry_run=True,
            )

    def test_invalid_dry_run_type(self):
        """Test validation fails with invalid dry_run type."""
        with pytest.raises(ValueError, match="dry_run must be a boolean"):
            FileOperation(
                original_path=Path("test.txt"),
                new_path=Path("test[ABCD1234].txt"),
                operation_type=OperationType.ADD_CRC32,
                dry_run="true",  # Should be bool, not string
            )

    def test_empty_original_path(self):
        """Test validation fails with empty original_path."""
        with pytest.raises(ValueError, match="original_path cannot be empty"):
            FileOperation(
                original_path=Path("."),
                new_path=Path("test[ABCD1234].txt"),
                operation_type=OperationType.ADD_CRC32,
                dry_run=True,
            )

    def test_empty_new_path(self):
        """Test validation fails with empty new_path."""
        with pytest.raises(ValueError, match="new_path cannot be empty"):
            FileOperation(
                original_path=Path("test.txt"),
                new_path=Path("."),
                operation_type=OperationType.ADD_CRC32,
                dry_run=True,
            )

    def test_different_parent_directories(self):
        """Test validation fails when paths have different parent directories."""
        with pytest.raises(
            ValueError, match="original_path and new_path must be in the same directory"
        ):
            FileOperation(
                original_path=Path("dir1/test.txt"),
                new_path=Path("dir2/test[ABCD1234].txt"),
                operation_type=OperationType.ADD_CRC32,
                dry_run=True,
            )

    def test_non_existent_file_non_dry_run(self):
        """Test validation fails for non-existent file in non-dry-run mode."""
        non_existent_path = Path("definitely_does_not_exist.txt")

        with pytest.raises(ValueError, match="original_path does not exist"):
            FileOperation(
                original_path=non_existent_path,
                new_path=Path("definitely_does_not_exist[ABCD1234].txt"),
                operation_type=OperationType.ADD_CRC32,
                dry_run=False,
            )

    def test_no_filename_change(self):
        """Test operation with no filename change."""
        operation = FileOperation(
            original_path=Path("test.txt"),
            new_path=Path("test.txt"),
            operation_type=OperationType.ADD_CRC32,
            dry_run=True,
        )

        assert operation.filename_changed is False
        assert operation.is_noop is True

    def test_would_overwrite_existing_file(self):
        """Test detection of potential file overwrite."""
        with NamedTemporaryFile(delete=False) as temp1, NamedTemporaryFile(
            delete=False
        ) as temp2:
            temp1_path = Path(temp1.name)
            temp2_path = Path(temp2.name)

        try:
            operation = FileOperation(
                original_path=temp1_path,
                new_path=temp2_path,
                operation_type=OperationType.ADD_CRC32,
                dry_run=False,
            )

            assert operation.would_overwrite is True
        finally:
            for path in [temp1_path, temp2_path]:
                if path.exists():
                    os.unlink(path)

    def test_would_not_overwrite_same_file(self):
        """Test that same file is not considered overwrite."""
        with NamedTemporaryFile(delete=False) as temp_file:
            temp_path = Path(temp_file.name)

        try:
            operation = FileOperation(
                original_path=temp_path,
                new_path=temp_path,
                operation_type=OperationType.ADD_CRC32,
                dry_run=False,
            )

            assert operation.would_overwrite is False
        finally:
            if temp_path.exists():
                os.unlink(temp_path)
