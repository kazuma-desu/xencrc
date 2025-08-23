"""Unit tests for CRC32Calculator."""

import io
import tempfile
from pathlib import Path
import pytest

from xencrc.core.crc32 import CRC32Calculator


class TestCRC32Calculator:
    """Test cases for CRC32Calculator class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.calculator = CRC32Calculator()
    
    def test_init_default_chunk_size(self):
        """Test default chunk size initialization."""
        calc = CRC32Calculator()
        assert calc.chunk_size == 65536
    
    def test_init_custom_chunk_size(self):
        """Test custom chunk size initialization."""
        calc = CRC32Calculator(chunk_size=1024)
        assert calc.chunk_size == 1024
    
    def test_calculate_stream_crc32_empty(self):
        """Test CRC32 calculation for empty stream."""
        stream = io.BytesIO(b"")
        result = self.calculator.calculate_stream_crc32(stream)
        assert result == "00000000"
    
    def test_calculate_stream_crc32_known_vectors(self):
        """Test CRC32 calculation with known test vectors."""
        # Known CRC32 test vectors
        test_vectors = [
            (b"", "00000000"),
            (b"a", "E8B7BE43"),
            (b"abc", "352441C2"),
            (b"message digest", "20159D7F"),
            (b"abcdefghijklmnopqrstuvwxyz", "4C2750BD"),
            (b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789", "1FC2E6D2"),
            (b"1234567890" * 8, "7CA94A72"),
            (b"hello world", "0D4A1185"),
        ]
        
        for data, expected_crc in test_vectors:
            stream = io.BytesIO(data)
            result = self.calculator.calculate_stream_crc32(stream)
            assert result == expected_crc, f"Failed for data: {data!r}"
    
    def test_calculate_stream_crc32_large_data(self):
        """Test CRC32 calculation with data larger than chunk size."""
        # Create data larger than default chunk size (65536 bytes)
        large_data = b"A" * 100000
        stream = io.BytesIO(large_data)
        
        # Calculate with default chunk size
        result1 = self.calculator.calculate_stream_crc32(stream)
        
        # Calculate with smaller chunk size to ensure chunking works
        small_calc = CRC32Calculator(chunk_size=1024)
        stream.seek(0)
        result2 = small_calc.calculate_stream_crc32(stream)
        
        # Results should be identical regardless of chunk size
        assert result1 == result2
        assert len(result1) == 8
        assert all(c in "0123456789ABCDEF" for c in result1)
    
    def test_calculate_file_crc32_success(self):
        """Test successful file CRC32 calculation."""
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp.write(b"hello world")
            tmp.flush()
            
            filepath = Path(tmp.name)
            try:
                result = self.calculator.calculate_file_crc32(filepath)
                assert result == "0D4A1185"
            finally:
                filepath.unlink()
    
    def test_calculate_file_crc32_empty_file(self):
        """Test CRC32 calculation for empty file."""
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            # File is empty by default
            filepath = Path(tmp.name)
            try:
                result = self.calculator.calculate_file_crc32(filepath)
                assert result == "00000000"
            finally:
                filepath.unlink()
    
    def test_calculate_file_crc32_file_not_found(self):
        """Test FileNotFoundError for non-existent file."""
        non_existent = Path("/non/existent/file.txt")
        with pytest.raises(FileNotFoundError, match="File not found"):
            self.calculator.calculate_file_crc32(non_existent)
    
    def test_calculate_file_crc32_directory(self):
        """Test ValueError when path is a directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            dirpath = Path(tmpdir)
            with pytest.raises(ValueError, match="Path is not a file"):
                self.calculator.calculate_file_crc32(dirpath)
    
    def test_format_crc32_basic(self):
        """Test basic CRC32 formatting."""
        result = self.calculator.format_crc32(0xABCD1234, "[{crc}]")
        assert result == "[ABCD1234]"
    
    def test_format_crc32_various_templates(self):
        """Test CRC32 formatting with various templates."""
        crc_value = 0x12345678
        
        test_cases = [
            ("[{crc}]", "[12345678]"),
            ("({crc})", "(12345678)"),
            ("_{crc}_", "_12345678_"),
            (".{crc}.", ".12345678."),
            ("file_{crc}.ext", "file_12345678.ext"),
            ("{crc}", "12345678"),
        ]
        
        for template, expected in test_cases:
            result = self.calculator.format_crc32(crc_value, template)
            assert result == expected
    
    def test_format_crc32_small_value(self):
        """Test CRC32 formatting with small values (padding)."""
        result = self.calculator.format_crc32(0x123, "[{crc}]")
        assert result == "[00000123]"
    
    def test_format_crc32_string_basic(self):
        """Test CRC32 string formatting."""
        result = self.calculator.format_crc32_string("ABCD1234", "[{crc}]")
        assert result == "[ABCD1234]"
    
    def test_format_crc32_string_lowercase(self):
        """Test CRC32 string formatting with lowercase input."""
        result = self.calculator.format_crc32_string("abcd1234", "[{crc}]")
        assert result == "[ABCD1234]"
    
    def test_format_crc32_string_short(self):
        """Test CRC32 string formatting with short input (padding)."""
        result = self.calculator.format_crc32_string("123", "[{crc}]")
        assert result == "[00000123]"
    
    def test_validate_crc32_string_valid(self):
        """Test validation of valid CRC32 strings."""
        valid_strings = [
            "ABCD1234",
            "abcd1234",
            "12345678",
            "00000000",
            "FFFFFFFF",
        ]
        
        for crc_string in valid_strings:
            assert self.calculator.validate_crc32_string(crc_string)
    
    def test_validate_crc32_string_invalid(self):
        """Test validation of invalid CRC32 strings."""
        invalid_strings = [
            "ABCD123",      # Too short
            "ABCD12345",    # Too long
            "ABCG1234",     # Invalid hex characters
            "ABCD-234",     # Invalid character
            "",             # Empty string
            "12 345678",    # Space in string
            None,           # Not a string
            123,            # Not a string
        ]
        
        for crc_string in invalid_strings:
            assert not self.calculator.validate_crc32_string(crc_string)
    
    def test_chunked_reading_consistency(self):
        """Test that different chunk sizes produce same results."""
        # Create test data
        test_data = b"The quick brown fox jumps over the lazy dog. " * 1000
        
        # Test with different chunk sizes
        chunk_sizes = [1, 64, 1024, 8192, 65536]
        results = []
        
        for chunk_size in chunk_sizes:
            calc = CRC32Calculator(chunk_size=chunk_size)
            stream = io.BytesIO(test_data)
            result = calc.calculate_stream_crc32(stream)
            results.append(result)
        
        # All results should be identical
        assert all(result == results[0] for result in results)
        assert len(results[0]) == 8
    
    def test_stream_position_reset(self):
        """Test that stream position doesn't affect calculation."""
        test_data = b"test data for position check"
        stream = io.BytesIO(test_data)
        
        # Calculate CRC32 from beginning
        result1 = self.calculator.calculate_stream_crc32(stream)
        
        # Reset stream and calculate again
        stream.seek(0)
        result2 = self.calculator.calculate_stream_crc32(stream)
        
        assert result1 == result2
    
    def test_binary_data_handling(self):
        """Test CRC32 calculation with binary data including null bytes."""
        binary_data = bytes(range(256))  # All possible byte values
        stream = io.BytesIO(binary_data)
        
        result = self.calculator.calculate_stream_crc32(stream)
        
        # Should handle binary data without issues
        assert len(result) == 8
        assert all(c in "0123456789ABCDEF" for c in result)
        
        # Verify consistency
        stream.seek(0)
        result2 = self.calculator.calculate_stream_crc32(stream)
        assert result == result2