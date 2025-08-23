"""Data models for XenCRC file operations and verification results."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional
import re


class VerificationStatus(Enum):
    """Status of a file verification operation."""
    PASS = "pass"
    FAIL = "fail"
    ERROR = "error"
    MISSING = "missing"


class OperationType(Enum):
    """Type of file operation being performed."""
    ADD_CRC32 = "add_crc32"
    REMOVE_CRC32 = "remove_crc32"


@dataclass
class VerificationResult:
    """Result of a CRC32 verification operation."""
    filepath: Path
    expected_crc32: Optional[str]
    actual_crc32: Optional[str]
    status: VerificationStatus
    error_message: Optional[str] = None
    
    def __post_init__(self):
        """Validate data integrity after initialization."""
        self.validate()
    
    def validate(self) -> None:
        """Validate the verification result data integrity."""
        if not isinstance(self.filepath, Path):
            raise ValueError("filepath must be a Path object")
        
        if not isinstance(self.status, VerificationStatus):
            raise ValueError("status must be a VerificationStatus enum")
        
        # Validate CRC32 format if provided
        if self.expected_crc32 is not None:
            self._validate_crc32_format(self.expected_crc32, "expected_crc32")
        
        if self.actual_crc32 is not None:
            self._validate_crc32_format(self.actual_crc32, "actual_crc32")
        
        # Validate status consistency
        if self.status == VerificationStatus.PASS:
            if self.expected_crc32 is None or self.actual_crc32 is None:
                raise ValueError("PASS status requires both expected and actual CRC32 values")
            if self.expected_crc32.upper() != self.actual_crc32.upper():
                raise ValueError("PASS status requires matching CRC32 values")
        
        elif self.status == VerificationStatus.FAIL:
            if self.expected_crc32 is None or self.actual_crc32 is None:
                raise ValueError("FAIL status requires both expected and actual CRC32 values")
            if self.expected_crc32.upper() == self.actual_crc32.upper():
                raise ValueError("FAIL status requires different CRC32 values")
        
        elif self.status == VerificationStatus.MISSING:
            # MISSING status can have expected CRC32 (e.g., from SFV file) but no actual CRC32
            if self.actual_crc32 is not None:
                raise ValueError("MISSING status should not have actual CRC32")
        
        elif self.status == VerificationStatus.ERROR:
            if self.error_message is None or not self.error_message.strip():
                raise ValueError("ERROR status requires a non-empty error message")
    
    def _validate_crc32_format(self, crc32: str, field_name: str) -> None:
        """Validate CRC32 format (8 hex characters)."""
        if not isinstance(crc32, str):
            raise ValueError(f"{field_name} must be a string")
        
        if not re.match(r'^[A-Fa-f0-9]{8}$', crc32):
            raise ValueError(f"{field_name} must be 8 hexadecimal characters")
    
    @property
    def is_success(self) -> bool:
        """Check if verification was successful."""
        return self.status == VerificationStatus.PASS
    
    @property
    def has_error(self) -> bool:
        """Check if verification encountered an error."""
        return self.status == VerificationStatus.ERROR
    
    @property
    def crc32_mismatch(self) -> bool:
        """Check if there's a CRC32 mismatch (FAIL status)."""
        return self.status == VerificationStatus.FAIL


@dataclass
class FileOperation:
    """Represents a file operation (rename, add/remove CRC32)."""
    original_path: Path
    new_path: Path
    operation_type: OperationType
    dry_run: bool = False
    
    def __post_init__(self):
        """Validate data integrity after initialization."""
        self.validate()
    
    def validate(self) -> None:
        """Validate the file operation data integrity."""
        if not isinstance(self.original_path, Path):
            raise ValueError("original_path must be a Path object")
        
        if not isinstance(self.new_path, Path):
            raise ValueError("new_path must be a Path object")
        
        if not isinstance(self.operation_type, OperationType):
            raise ValueError("operation_type must be an OperationType enum")
        
        if not isinstance(self.dry_run, bool):
            raise ValueError("dry_run must be a boolean")
        
        # Validate that paths are not empty
        if str(self.original_path) == "" or str(self.original_path) == ".":
            raise ValueError("original_path cannot be empty")
        
        if str(self.new_path) == "" or str(self.new_path) == ".":
            raise ValueError("new_path cannot be empty")
        
        # Validate that original and new paths have same parent directory
        if self.original_path.parent != self.new_path.parent:
            raise ValueError("original_path and new_path must be in the same directory")
        
        # For non-dry-run operations, validate original file exists (unless it's a no-op error case)
        if not self.dry_run and not self.original_path.exists() and not self.is_noop:
            raise ValueError(f"original_path does not exist: {self.original_path}")
    
    @property
    def filename_changed(self) -> bool:
        """Check if the operation would change the filename."""
        return self.original_path.name != self.new_path.name
    
    @property
    def would_overwrite(self) -> bool:
        """Check if the operation would overwrite an existing file."""
        return self.new_path.exists() and self.new_path != self.original_path
    
    @property
    def is_noop(self) -> bool:
        """Check if the operation is a no-op (paths are identical)."""
        return self.original_path == self.new_path
    
    @property
    def operation_description(self) -> str:
        """Get a human-readable description of the operation."""
        if self.operation_type == OperationType.ADD_CRC32:
            return "Add CRC32 checksum"
        elif self.operation_type == OperationType.REMOVE_CRC32:
            return "Remove CRC32 checksum"
        else:
            return f"Unknown operation: {self.operation_type}"