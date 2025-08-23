"""Filename manipulation system for CRC32 operations."""

import re
from pathlib import Path
from typing import List, Optional

from .crc32 import CRC32Calculator
from .patterns import PatternManager
from .models import FileOperation, OperationType
from ..utils.exceptions import (
    FileNotFoundError, 
    PatternNotFoundError, 
    InvalidCRC32FormatError,
    FileAccessError,
    handle_file_error,
    safe_execute,
    with_error_recovery
)


class FilenameManager:
    """
    Manages CRC32 operations on filenames including adding, removing, and extracting checksums.
    
    This class provides high-level operations for manipulating CRC32 checksums in filenames,
    integrating the CRC32Calculator and PatternManager to provide a complete filename
    manipulation system.
    """
    
    def __init__(self, chunk_size: int = 65536, allow_unsafe_patterns: bool = False):
        """
        Initialize the FilenameManager.
        
        Args:
            chunk_size: Chunk size for CRC32 calculation (default 64KB)
            allow_unsafe_patterns: If True, enable potentially ambiguous pattern matching
        """
        self.calculator = CRC32Calculator(chunk_size)
        self.patterns = PatternManager(allow_unsafe_patterns)
    
    def add_crc32_to_filename(
        self, 
        filepath: Path, 
        position: str = "before-ext", 
        format_template: str = "[{crc}]", 
        force: bool = False
    ) -> FileOperation:
        """
        Add CRC32 checksum to a filename at the specified position.
        
        Args:
            filepath: Path to the file to add CRC32 to
            position: Where to place the CRC32 ("before-ext" or "end")
            format_template: Template for formatting CRC32 (e.g., "[{crc}]")
            force: If True, overwrite existing CRC32 in filename
            
        Returns:
            FileOperation describing the operation
            
        Raises:
            FileNotFoundError: If the file doesn't exist
            FileAccessError: If the file can't be read
            InvalidCRC32FormatError: If existing CRC32 format is invalid and force=False
        """
        if not filepath.exists():
            raise FileNotFoundError(f"File not found: {filepath}")
        
        if not filepath.is_file():
            raise FileAccessError(f"Path is not a file: {filepath}")
        
        # Check if filename already contains CRC32
        existing_crc = self.extract_crc32_from_filename(filepath)
        if existing_crc and not force:
            # File already has CRC32 and force is not specified
            # Return operation with same path (no change)
            return FileOperation(
                original_path=filepath,
                new_path=filepath,
                operation_type=OperationType.ADD_CRC32,
                dry_run=False
            )
        
        # Calculate CRC32 for the file with comprehensive error handling
        try:
            calculated_crc = self.calculator.calculate_file_crc32(filepath)
        except (PermissionError, OSError, IOError) as e:
            raise handle_file_error(str(filepath), e)
        
        # Format the CRC32 according to template
        formatted_crc = self.calculator.format_crc32_string(calculated_crc, format_template)
        
        # Generate new filename
        original_name = filepath.name
        
        # If force=True and CRC32 exists, remove it first
        if existing_crc and force:
            try:
                clean_name = self.patterns.remove_crc32_pattern(original_name)
            except PatternNotFoundError:
                # This shouldn't happen since we found CRC32, but handle gracefully
                clean_name = original_name
        else:
            clean_name = original_name
        
        # Add CRC32 at specified position
        new_name = self._insert_crc32_at_position(clean_name, formatted_crc, position)
        new_path = filepath.parent / new_name
        
        return FileOperation(
            original_path=filepath,
            new_path=new_path,
            operation_type=OperationType.ADD_CRC32,
            dry_run=False
        )
    
    def remove_crc32_from_filename(
        self, 
        filepath: Path, 
        custom_pattern: Optional[str] = None, 
        remove_all: bool = False
    ) -> FileOperation:
        """
        Remove CRC32 checksum from a filename.
        
        Args:
            filepath: Path to the file to remove CRC32 from
            custom_pattern: Optional custom regex pattern for CRC32 detection
            remove_all: If True, remove all CRC32 patterns; if False, remove first match
            
        Returns:
            FileOperation describing the operation
            
        Raises:
            PatternNotFoundError: If no CRC32 pattern is found in filename
        """
        original_name = filepath.name
        
        try:
            new_name = self.patterns.remove_crc32_pattern(
                original_name, 
                custom_pattern=custom_pattern, 
                remove_all=remove_all
            )
        except PatternNotFoundError:
            # No CRC32 found, return operation with same path
            return FileOperation(
                original_path=filepath,
                new_path=filepath,
                operation_type=OperationType.REMOVE_CRC32,
                dry_run=False
            )
        
        new_path = filepath.parent / new_name
        
        return FileOperation(
            original_path=filepath,
            new_path=new_path,
            operation_type=OperationType.REMOVE_CRC32,
            dry_run=False
        )
    
    def extract_crc32_from_filename(
        self, 
        filepath: Path, 
        custom_pattern: Optional[str] = None
    ) -> Optional[str]:
        """
        Extract CRC32 checksum from a filename if present.
        
        Args:
            filepath: Path to extract CRC32 from
            custom_pattern: Optional custom regex pattern for CRC32 detection
            
        Returns:
            CRC32 as uppercase 8-character hex string if found, None otherwise
        """
        return self.patterns.extract_crc32_from_filename(filepath.name, custom_pattern)
    
    def batch_process_files(
        self, 
        files: List[Path], 
        operation: str, 
        **kwargs
    ) -> List[FileOperation]:
        """
        Process multiple files with the specified operation.
        
        Args:
            files: List of file paths to process
            operation: Operation type ("add" or "remove")
            **kwargs: Additional arguments for the operation
            
        Returns:
            List of FileOperation objects describing all operations
            
        Raises:
            ValueError: If operation type is not supported
        """
        operations = []
        
        for filepath in files:
            try:
                if operation == "add":
                    op = self.add_crc32_to_filename(filepath, **kwargs)
                elif operation == "remove":
                    op = self.remove_crc32_from_filename(filepath, **kwargs)
                else:
                    raise ValueError(f"Unsupported operation: {operation}")
                
                operations.append(op)
                
            except (FileNotFoundError, FileAccessError, PatternNotFoundError) as e:
                # Create a failed operation for error tracking
                operations.append(FileOperation(
                    original_path=filepath,
                    new_path=filepath,
                    operation_type=OperationType.ADD_CRC32 if operation == "add" else OperationType.REMOVE_CRC32,
                    dry_run=False
                ))
        
        return operations
    
    def execute_operation(self, operation: FileOperation) -> bool:
        """
        Execute a file operation (perform the actual rename).
        
        Args:
            operation: FileOperation to execute
            
        Returns:
            True if successful, False otherwise
            
        Raises:
            FileAccessError: If the file operation fails
        """
        if operation.dry_run or not operation.filename_changed:
            return True
        
        try:
            # Check if target already exists and would cause overwrite
            if operation.would_overwrite:
                raise FileAccessError(
                    f"Target file already exists: {operation.new_path}"
                )
            
            # Perform the rename
            operation.original_path.rename(operation.new_path)
            return True
            
        except (OSError, PermissionError, IOError) as e:
            raise handle_file_error(str(operation.original_path), e)
    
    def execute_operations(self, operations: List[FileOperation]) -> List[bool]:
        """
        Execute multiple file operations.
        
        Args:
            operations: List of FileOperation objects to execute
            
        Returns:
            List of boolean results for each operation
        """
        results = []
        
        for operation in operations:
            try:
                result = self.execute_operation(operation)
                results.append(result)
            except FileAccessError:
                results.append(False)
        
        return results
    
    def _insert_crc32_at_position(self, filename: str, formatted_crc: str, position: str) -> str:
        """
        Insert formatted CRC32 into filename at specified position.
        
        Args:
            filename: Original filename
            formatted_crc: CRC32 formatted according to template
            position: Where to insert ("before-ext" or "end")
            
        Returns:
            New filename with CRC32 inserted
        """
        if position == "before-ext":
            # Insert before the last extension
            path_obj = Path(filename)
            if path_obj.suffix:
                # Has extension: "file.txt" -> "file[CRC32].txt"
                stem = path_obj.stem
                suffix = path_obj.suffix
                return f"{stem}{formatted_crc}{suffix}"
            else:
                # No extension: "file" -> "file[CRC32]"
                return f"{filename}{formatted_crc}"
        
        elif position == "end":
            # Insert at the very end
            return f"{filename}{formatted_crc}"
        
        else:
            raise ValueError(f"Unsupported position: {position}. Use 'before-ext' or 'end'")
    
    @with_error_recovery(max_retries=2)
    def execute_operation_with_retry(self, operation: FileOperation) -> bool:
        """
        Execute a file operation with retry capability.
        
        Args:
            operation: FileOperation to execute
            
        Returns:
            True if successful, False otherwise
        """
        return self.execute_operation(operation)
    
    def create_backup(self, filepath: Path) -> Optional[Path]:
        """
        Create a backup of a file before modification.
        
        Args:
            filepath: Path to the file to backup
            
        Returns:
            Path to the backup file, or None if backup failed
        """
        try:
            backup_path = filepath.with_suffix(filepath.suffix + '.xencrc_backup')
            counter = 1
            
            # Find a unique backup name
            while backup_path.exists():
                backup_path = filepath.with_suffix(f'{filepath.suffix}.xencrc_backup.{counter}')
                counter += 1
            
            # Copy the file
            import shutil
            shutil.copy2(filepath, backup_path)
            return backup_path
            
        except (OSError, IOError) as e:
            # Backup failed, but don't fail the operation
            import logging
            logging.warning(f"Failed to create backup for {filepath}: {e}")
            return None
    
    def restore_backup(self, original_path: Path, backup_path: Path) -> bool:
        """
        Restore a file from backup.
        
        Args:
            original_path: Path where the original file should be restored
            backup_path: Path to the backup file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if backup_path.exists():
                import shutil
                shutil.move(backup_path, original_path)
                return True
            return False
        except (OSError, IOError) as e:
            import logging
            logging.error(f"Failed to restore backup from {backup_path} to {original_path}: {e}")
            return False
    
    def cleanup_backup(self, backup_path: Optional[Path]) -> None:
        """
        Clean up a backup file after successful operation.
        
        Args:
            backup_path: Path to the backup file to remove
        """
        if backup_path and backup_path.exists():
            try:
                backup_path.unlink()
            except (OSError, IOError) as e:
                import logging
                logging.warning(f"Failed to cleanup backup file {backup_path}: {e}")