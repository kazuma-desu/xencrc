"""File operation utilities for XenCRC.

This module provides utilities for file system operations including:
- Glob pattern expansion
- Recursive directory processing
- Exclude pattern filtering
- File existence and permission validation
"""

import fnmatch
import os
from pathlib import Path
from typing import Generator, List, Optional, Set, Union

from .exceptions import FileAccessError, FileNotFoundError


class FileOperations:
    """Utility class for file system operations."""

    def __init__(self, follow_symlinks: bool = False):
        """Initialize FileOperations.
        
        Args:
            follow_symlinks: Whether to follow symbolic links during traversal
        """
        self.follow_symlinks = follow_symlinks

    def expand_glob_patterns(
        self,
        patterns: List[str],
        recursive: bool = False,
        exclude_patterns: Optional[List[str]] = None,
        base_dir: Optional[Path] = None,
    ) -> List[Path]:
        """Expand glob patterns to file paths.
        
        Args:
            patterns: List of glob patterns to expand
            recursive: Whether to process directories recursively
            exclude_patterns: List of patterns to exclude from results
            base_dir: Base directory for relative patterns (defaults to current dir)
            
        Returns:
            List of resolved file paths
            
        Raises:
            FileAccessError: If directory cannot be accessed
        """
        if base_dir is None:
            base_dir = Path.cwd()
        
        exclude_patterns = exclude_patterns or []
        all_files: Set[Path] = set()
        
        for pattern in patterns:
            try:
                # Handle absolute vs relative patterns
                if Path(pattern).is_absolute():
                    pattern_path = Path(pattern)
                else:
                    pattern_path = base_dir / pattern
                
                # If pattern is a directory, process it
                if pattern_path.is_dir():
                    if recursive:
                        files = self._get_files_recursive(
                            pattern_path, exclude_patterns, base_dir
                        )
                    else:
                        files = self._get_files_in_directory(
                            pattern_path, exclude_patterns
                        )
                    all_files.update(files)
                else:
                    # Handle glob patterns
                    if Path(pattern).is_absolute():
                        # Absolute pattern - use the pattern as-is but glob from its parent
                        if recursive and "**" not in pattern:
                            parent = pattern_path.parent
                            name = pattern_path.name
                            glob_pattern = Path("**") / name
                            matches = list(parent.glob(str(glob_pattern)))
                        else:
                            # Try to glob from parent directory
                            parent = pattern_path.parent
                            name = pattern_path.name
                            
                            # Check if this is actually a glob pattern or just a literal filename
                            is_glob_pattern = any(char in name for char in "*?")
                            
                            # For brackets, only treat as glob if it's a character class pattern
                            # Simple [CRC32] patterns in filenames should be treated as literals
                            if "[" in name and "]" in name:
                                # Check if it looks like a CRC32 pattern [8 hex chars]
                                import re
                                crc_pattern = re.compile(r'\[[A-Fa-f0-9]{8}\]')
                                if crc_pattern.search(name):
                                    # This looks like a CRC32 pattern, treat as literal
                                    is_glob_pattern = False
                                else:
                                    # Might be a glob character class, treat as glob
                                    is_glob_pattern = True
                            
                            if is_glob_pattern:
                                matches = list(parent.glob(name))
                            else:
                                # Not a glob, check if file exists
                                matches = [pattern_path] if pattern_path.exists() else []
                    else:
                        # Relative pattern - glob from base_dir
                        if recursive and "**" not in pattern:
                            glob_pattern = Path("**") / pattern
                        else:
                            glob_pattern = pattern
                        
                        matches = list(base_dir.glob(str(glob_pattern)))
                        if not matches:
                            # Check if this is actually a glob pattern or just a literal filename
                            is_glob_pattern = any(char in pattern for char in "*?")
                            
                            # For brackets, only treat as glob if it's a character class pattern
                            if "[" in pattern and "]" in pattern:
                                # Check if it looks like a CRC32 pattern [8 hex chars]
                                import re
                                crc_pattern = re.compile(r'\[[A-Fa-f0-9]{8}\]')
                                if crc_pattern.search(pattern):
                                    # This looks like a CRC32 pattern, treat as literal
                                    is_glob_pattern = False
                                else:
                                    # Might be a glob character class, treat as glob
                                    is_glob_pattern = True
                            
                            if not is_glob_pattern:
                                # Not a glob pattern, check if file exists
                                full_path = base_dir / pattern
                                if full_path.exists():
                                    matches = [full_path]
                    
                    # Filter matches
                    for match in matches:
                        if match.is_file() and not self._is_excluded(
                            match, exclude_patterns, base_dir
                        ):
                            all_files.add(match.resolve())
                            
            except (OSError, PermissionError) as e:
                raise FileAccessError(f"Cannot access pattern '{pattern}': {e}") from e
        
        return sorted(all_files)

    def _get_files_recursive(
        self, directory: Path, exclude_patterns: List[str], base_dir: Optional[Path] = None
    ) -> Generator[Path, None, None]:
        """Recursively get all files in directory.
        
        Args:
            directory: Directory to traverse
            exclude_patterns: Patterns to exclude
            base_dir: Base directory for relative path calculations
            
        Yields:
            File paths that match criteria
            
        Raises:
            FileAccessError: If directory cannot be accessed
        """
        if base_dir is None:
            base_dir = directory
            
        try:
            for item in directory.iterdir():
                if item.is_symlink() and not self.follow_symlinks:
                    continue
                    
                if item.is_file():
                    if not self._is_excluded(item, exclude_patterns, base_dir):
                        yield item.resolve()
                elif item.is_dir():
                    # Check if directory itself should be excluded
                    if not self._is_excluded(item, exclude_patterns, base_dir):
                        yield from self._get_files_recursive(item, exclude_patterns, base_dir)
                        
        except (OSError, PermissionError) as e:
            raise FileAccessError(
                f"Cannot access directory '{directory}': {e}"
            ) from e

    def _get_files_in_directory(
        self, directory: Path, exclude_patterns: List[str]
    ) -> Generator[Path, None, None]:
        """Get files in a single directory (non-recursive).
        
        Args:
            directory: Directory to scan
            exclude_patterns: Patterns to exclude
            
        Yields:
            File paths that match criteria
            
        Raises:
            FileAccessError: If directory cannot be accessed
        """
        try:
            for item in directory.iterdir():
                if item.is_symlink() and not self.follow_symlinks:
                    continue
                    
                if item.is_file():
                    if not self._is_excluded(item, exclude_patterns, directory):
                        yield item.resolve()
                        
        except (OSError, PermissionError) as e:
            raise FileAccessError(
                f"Cannot access directory '{directory}': {e}"
            ) from e

    def _is_excluded(
        self, path: Path, exclude_patterns: List[str], base_dir: Path
    ) -> bool:
        """Check if path matches any exclude pattern.
        
        Args:
            path: Path to check
            exclude_patterns: List of exclude patterns
            base_dir: Base directory for relative pattern matching
            
        Returns:
            True if path should be excluded
        """
        if not exclude_patterns:
            return False
            
        # Get relative path for pattern matching
        try:
            relative_path = path.relative_to(base_dir)
        except ValueError:
            # Path is not relative to base_dir, use full path
            relative_path = path
            
        path_str = str(relative_path)
        filename = path.name
        
        for pattern in exclude_patterns:
            # Check against full relative path
            if fnmatch.fnmatch(path_str, pattern):
                return True
            # Check against filename only
            if fnmatch.fnmatch(filename, pattern):
                return True
                
        return False

    def validate_file_access(self, filepath: Path) -> None:
        """Validate that a file exists and is accessible.
        
        Args:
            filepath: Path to validate
            
        Raises:
            FileNotFoundError: If file doesn't exist
            FileAccessError: If file cannot be accessed
        """
        if not filepath.exists():
            raise FileNotFoundError(f"File not found: {filepath}")
            
        if not filepath.is_file():
            raise FileAccessError(f"Path is not a file: {filepath}")
            
        try:
            # Test read access
            filepath.open("rb").close()
        except (OSError, PermissionError) as e:
            raise FileAccessError(
                f"Cannot read file '{filepath}': {e}"
            ) from e

    def validate_files_access(self, filepaths: List[Path]) -> List[Path]:
        """Validate multiple files and return accessible ones.
        
        Args:
            filepaths: List of file paths to validate
            
        Returns:
            List of accessible file paths
            
        Note:
            This method logs errors for inaccessible files but continues
            processing other files, following requirement 8.1 and 8.2.
        """
        accessible_files = []
        
        for filepath in filepaths:
            try:
                self.validate_file_access(filepath)
                accessible_files.append(filepath)
            except (FileNotFoundError, FileAccessError) as e:
                # Log error but continue with other files
                # In a real implementation, this would use proper logging
                print(f"Warning: {e}")
                continue
                
        return accessible_files

    def get_relative_path(self, filepath: Path, base_dir: Path) -> Path:
        """Get relative path from base directory.
        
        Args:
            filepath: File path to make relative
            base_dir: Base directory
            
        Returns:
            Relative path from base_dir to filepath
        """
        try:
            return filepath.relative_to(base_dir)
        except ValueError:
            # If filepath is not under base_dir, return absolute path
            return filepath.resolve()

    def ensure_directory_exists(self, directory: Path) -> None:
        """Ensure directory exists, creating it if necessary.
        
        Args:
            directory: Directory path to ensure exists
            
        Raises:
            FileAccessError: If directory cannot be created
        """
        try:
            directory.mkdir(parents=True, exist_ok=True)
        except (OSError, PermissionError) as e:
            raise FileAccessError(
                f"Cannot create directory '{directory}': {e}"
            ) from e

    def is_writable_directory(self, directory: Path) -> bool:
        """Check if directory is writable.
        
        Args:
            directory: Directory to check
            
        Returns:
            True if directory is writable
        """
        if not directory.exists():
            return False
            
        if not directory.is_dir():
            return False
            
        return os.access(directory, os.W_OK)


# Convenience functions for common operations

def expand_file_patterns(
    patterns: List[str],
    recursive: bool = False,
    exclude_patterns: Optional[List[str]] = None,
    base_dir: Optional[Path] = None,
    follow_symlinks: bool = False,
) -> List[Path]:
    """Convenience function to expand file patterns.
    
    Args:
        patterns: List of glob patterns to expand
        recursive: Whether to process directories recursively
        exclude_patterns: List of patterns to exclude from results
        base_dir: Base directory for relative patterns
        follow_symlinks: Whether to follow symbolic links
        
    Returns:
        List of resolved file paths
    """
    file_ops = FileOperations(follow_symlinks=follow_symlinks)
    return file_ops.expand_glob_patterns(
        patterns, recursive, exclude_patterns, base_dir
    )


def validate_file_list(filepaths: List[Path]) -> List[Path]:
    """Convenience function to validate a list of files.
    
    Args:
        filepaths: List of file paths to validate
        
    Returns:
        List of accessible file paths
    """
    file_ops = FileOperations()
    return file_ops.validate_files_access(filepaths)