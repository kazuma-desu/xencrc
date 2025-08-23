"""CRC32 calculation engine for XenCRC."""

import pycrc32
from pathlib import Path
from typing import BinaryIO, Optional


class CRC32Calculator:
    """Handles CRC32 calculation for files and streams with memory-efficient chunked reading."""
    
    def __init__(self, chunk_size: int = 65536):
        """Initialize calculator with configurable chunk size.
        
        Args:
            chunk_size: Size of chunks to read from files (default 64KB)
        """
        self.chunk_size = chunk_size
    
    def calculate_file_crc32(self, filepath: Path) -> str:
        """Calculate CRC32 for a file, return 8-character uppercase hex string.
        
        Args:
            filepath: Path to the file to calculate CRC32 for
            
        Returns:
            8-character uppercase hex string (e.g., "ABCD1234")
            
        Raises:
            FileNotFoundError: If the file doesn't exist
            PermissionError: If the file can't be read
            OSError: For other file access errors
        """
        if not filepath.exists():
            raise FileNotFoundError(f"File not found: {filepath}")
        
        if not filepath.is_file():
            raise ValueError(f"Path is not a file: {filepath}")
        
        try:
            with open(filepath, 'rb') as file:
                return self.calculate_stream_crc32(file)
        except PermissionError:
            raise PermissionError(f"Permission denied reading file: {filepath}")
        except OSError as e:
            raise OSError(f"Error reading file {filepath}: {e}")
    
    def calculate_stream_crc32(self, stream: BinaryIO) -> str:
        """Calculate CRC32 for a binary stream.
        
        Args:
            stream: Binary stream to calculate CRC32 for
            
        Returns:
            8-character uppercase hex string (e.g., "ABCD1234")
        """
        hasher = pycrc32.Hasher()
        
        while True:
            chunk = stream.read(self.chunk_size)
            if not chunk:
                break
            hasher.update(chunk)
        
        # Get the final CRC32 value and format as 8-character uppercase hex
        crc = hasher.finalize()
        return f"{crc & 0xFFFFFFFF:08X}"
    
    def format_crc32(self, crc_value: int, format_template: str) -> str:
        """Format CRC32 value according to a template.
        
        Args:
            crc_value: CRC32 value as integer
            format_template: Template string with {crc} placeholder
            
        Returns:
            Formatted CRC32 string
            
        Examples:
            format_crc32(0xABCD1234, "[{crc}]") -> "[ABCD1234]"
            format_crc32(0xABCD1234, "_{crc}_") -> "_ABCD1234_"
        """
        crc_hex = f"{crc_value & 0xFFFFFFFF:08X}"
        return format_template.format(crc=crc_hex)
    
    def format_crc32_string(self, crc_string: str, format_template: str) -> str:
        """Format CRC32 hex string according to a template.
        
        Args:
            crc_string: CRC32 as 8-character hex string
            format_template: Template string with {crc} placeholder
            
        Returns:
            Formatted CRC32 string
            
        Examples:
            format_crc32_string("ABCD1234", "[{crc}]") -> "[ABCD1234]"
            format_crc32_string("abcd1234", "_{crc}_") -> "_ABCD1234_"
        """
        # Ensure uppercase and 8 characters
        crc_normalized = crc_string.upper().zfill(8)
        return format_template.format(crc=crc_normalized)
    
    def validate_crc32_string(self, crc_string: str) -> bool:
        """Validate that a string is a valid 8-character hex CRC32.
        
        Args:
            crc_string: String to validate
            
        Returns:
            True if valid CRC32 format, False otherwise
        """
        if not isinstance(crc_string, str):
            return False
        
        if len(crc_string) != 8:
            return False
        
        try:
            int(crc_string, 16)
            return True
        except ValueError:
            return False