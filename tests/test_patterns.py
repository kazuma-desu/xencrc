"""
Unit tests for the PatternManager class.

This module contains comprehensive tests for CRC32 pattern detection,
validation, and manipulation functionality.
"""

import pytest
import re
from src.xencrc.core.patterns import PatternManager
from src.xencrc.utils.exceptions import (
    InvalidCRC32FormatError, 
    PatternNotFoundError, 
    InvalidPatternError
)


class TestPatternManager:
    """Test suite for PatternManager class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.pattern_manager = PatternManager()
    
    def test_init(self):
        """Test PatternManager initialization."""
        pm = PatternManager()
        assert len(pm._compiled_patterns) == len(PatternManager.SAFE_CRC32_PATTERNS)
        assert all(isinstance(p, re.Pattern) for p in pm._compiled_patterns)
    
    def test_init_with_unsafe_patterns(self):
        """Test PatternManager initialization with unsafe patterns enabled."""
        pm = PatternManager(allow_unsafe_patterns=True)
        expected_count = len(PatternManager.SAFE_CRC32_PATTERNS) + len(PatternManager.UNSAFE_CRC32_PATTERNS)
        assert len(pm._compiled_patterns) == expected_count
        assert all(isinstance(p, re.Pattern) for p in pm._compiled_patterns)
    
    # Test CRC32 validation
    def test_validate_crc32_format_valid(self):
        """Test validation of valid CRC32 formats."""
        valid_crcs = [
            "ABCD1234",
            "abcd1234",
            "12345678",
            "FFFFFFFF",
            "00000000",
            "DeadBeef"
        ]
        
        for crc in valid_crcs:
            assert self.pattern_manager.validate_crc32_format(crc), f"Should be valid: {crc}"
    
    def test_validate_crc32_format_invalid(self):
        """Test validation of invalid CRC32 formats."""
        invalid_crcs = [
            "ABCD123",      # Too short
            "ABCD12345",    # Too long
            "ABCDXYZ1",     # Invalid hex characters
            "ABCD 123",     # Contains space
            "",             # Empty string
            "ABCD-123",     # Contains dash
            123456,         # Not a string
            None,           # None value
        ]
        
        for crc in invalid_crcs:
            assert not self.pattern_manager.validate_crc32_format(crc), f"Should be invalid: {crc}"
    
    def test_validate_crc32_strict_valid(self):
        """Test strict validation with valid CRC32."""
        self.pattern_manager.validate_crc32_strict("ABCD1234")  # Should not raise
    
    def test_validate_crc32_strict_invalid(self):
        """Test strict validation with invalid CRC32."""
        with pytest.raises(InvalidCRC32FormatError):
            self.pattern_manager.validate_crc32_strict("INVALID")
    
    def test_normalize_crc32(self):
        """Test CRC32 normalization."""
        test_cases = [
            ("abcd1234", "ABCD1234"),
            ("ABCD1234", "ABCD1234"),
            ("DeadBeef", "DEADBEEF"),
            ("12345678", "12345678"),
        ]
        
        for input_crc, expected in test_cases:
            result = self.pattern_manager.normalize_crc32(input_crc)
            assert result == expected, f"Expected {expected}, got {result}"
    
    def test_normalize_crc32_invalid(self):
        """Test normalization with invalid CRC32."""
        with pytest.raises(InvalidCRC32FormatError):
            self.pattern_manager.normalize_crc32("INVALID")
    
    # Test pattern detection
    def test_find_crc32_in_filename_bracket_format(self):
        """Test detection of bracket format CRC32."""
        filenames = [
            "movie [ABCD1234].mkv",
            "file[12345678].txt",
            "test_[DEADBEEF]_final.mp4",
            "[FFFFFFFF] start.avi"
        ]
        
        for filename in filenames:
            match = self.pattern_manager.find_crc32_in_filename(filename)
            assert match is not None, f"Should find CRC32 in: {filename}"
            assert len(match.group(1)) == 8, "CRC32 should be 8 characters"
    
    def test_find_crc32_in_filename_parentheses_format(self):
        """Test detection of parentheses format CRC32."""
        filenames = [
            "movie (ABCD1234).mkv",
            "file(12345678).txt",
            "test_(DEADBEEF)_final.mp4"
        ]
        
        for filename in filenames:
            match = self.pattern_manager.find_crc32_in_filename(filename)
            assert match is not None, f"Should find CRC32 in: {filename}"
    
    def test_find_crc32_in_filename_underscore_format_safe_mode(self):
        """Test that underscore format CRC32 is NOT detected in safe mode."""
        filenames = [
            "movie_ABCD1234_.mkv",
            "file_12345678_.txt",
            "test_DEADBEEF_final.mp4"
        ]
        
        for filename in filenames:
            match = self.pattern_manager.find_crc32_in_filename(filename)
            assert match is None, f"Should NOT find CRC32 in safe mode: {filename}"
    
    def test_find_crc32_in_filename_dot_format_safe_mode(self):
        """Test that dot format CRC32 is NOT detected in safe mode."""
        filenames = [
            "movie.ABCD1234..mkv",
            "file.12345678..txt",
            "test.DEADBEEF.final.mp4"
        ]
        
        for filename in filenames:
            match = self.pattern_manager.find_crc32_in_filename(filename)
            assert match is None, f"Should NOT find CRC32 in safe mode: {filename}"
    
    def test_find_crc32_in_filename_multiple_formats(self):
        """Test detection when multiple formats are present."""
        filename = "movie[ABCD1234]_EFAB5678_.mkv"
        match = self.pattern_manager.find_crc32_in_filename(filename)
        assert match is not None
        # Should find the first (most specific) pattern
        assert match.group(1) == "ABCD1234"
    
    def test_find_crc32_in_filename_no_match(self):
        """Test when no CRC32 pattern is found."""
        filenames = [
            "movie.mkv",
            "file_ABC123.txt",  # Too short
            "test_ABCD123456789.mp4",  # Too long (9+ chars)
            "movie[INVALID].avi",  # Invalid hex
            "file.txt"
        ]
        
        for filename in filenames:
            match = self.pattern_manager.find_crc32_in_filename(filename)
            assert match is None, f"Should not find CRC32 in: {filename}"
    
    def test_find_crc32_custom_pattern(self):
        """Test detection with custom pattern."""
        filename = "movie#ABCD1234#.mkv"
        custom_pattern = r'#([A-Fa-f0-9]{8})#'
        
        match = self.pattern_manager.find_crc32_in_filename(filename, custom_pattern)
        assert match is not None
        assert match.group(1) == "ABCD1234"
    
    def test_find_crc32_custom_pattern_invalid(self):
        """Test detection with invalid custom pattern."""
        filename = "movie.mkv"
        invalid_pattern = r'[invalid regex'
        
        with pytest.raises(InvalidPatternError):
            self.pattern_manager.find_crc32_in_filename(filename, invalid_pattern)
    
    def test_find_all_crc32_in_filename(self):
        """Test finding all CRC32 patterns in filename."""
        filename = "movie[ABCD1234]_EFAB5678_(12345678).mkv"
        matches = self.pattern_manager.find_all_crc32_in_filename(filename)
        
        assert len(matches) >= 2  # Should find at least 2 patterns
        crc_values = [match.group(1) for match in matches]
        assert "ABCD1234" in crc_values
        assert "12345678" in crc_values
    
    def test_find_crc32_underscore_format_proper_safe_mode(self):
        """Test that underscore CRC32 is NOT detected in safe mode."""
        filenames = [
            "movie_ABCD1234_.mkv",
            "file_12345678_.txt", 
            "test_DEADBEEF_final.mp4"
        ]
        
        for filename in filenames:
            match = self.pattern_manager.find_crc32_in_filename(filename)
            assert match is None, f"Should NOT find CRC32 in safe mode: {filename}"
            crc32 = self.pattern_manager.extract_crc32_from_filename(filename)
            assert crc32 is None, f"Should not extract CRC32 in safe mode: {filename}"
    
    def test_extract_crc32_from_filename(self):
        """Test CRC32 extraction from filename using safe patterns only."""
        test_cases = [
            ("movie[ABCD1234].mkv", "ABCD1234"),
            ("file(deadbeef).txt", "DEADBEEF"),  # Should be normalized to uppercase
            ("test{12345678}.mp4", "12345678"),
            ("test_12345678_.mp4", None),  # Unsafe pattern - should not match
            ("movie.mkv", None),  # No CRC32
        ]
        
        for filename, expected in test_cases:
            result = self.pattern_manager.extract_crc32_from_filename(filename)
            assert result == expected, f"Expected {expected}, got {result} for {filename}"
    
    # Test pattern removal
    def test_remove_crc32_pattern_safe_formats(self):
        """Test removal of safe format CRC32 patterns."""
        test_cases = [
            ("movie[ABCD1234].mkv", "movie.mkv"),
            ("file (12345678) test.txt", "file  test.txt"),
            ("{DEADBEEF}movie.mp4", "movie.mp4"),
        ]
        
        for original, expected in test_cases:
            result = self.pattern_manager.remove_crc32_pattern(original)
            # Clean up extra spaces for comparison
            result_clean = re.sub(r'\s+', ' ', result).strip()
            expected_clean = re.sub(r'\s+', ' ', expected).strip()
            assert result_clean == expected_clean, f"Expected '{expected}', got '{result}'"
    
    def test_remove_crc32_pattern_multiple_formats(self):
        """Test removal of first CRC32 pattern when multiple exist."""
        filename = "movie[ABCD1234]_EFAB5678_.mkv"
        result = self.pattern_manager.remove_crc32_pattern(filename)
        
        # Should remove the first (bracket) pattern but leave the underscore one
        assert "ABCD1234" not in result
        assert "EFAB5678" in result
    
    def test_remove_crc32_pattern_remove_all(self):
        """Test removal of all CRC32 patterns."""
        filename = "movie[ABCD1234]_EFAB5678_(12345678).mkv"
        result = self.pattern_manager.remove_crc32_pattern(filename, remove_all=True)
        
        # Should remove all CRC32 patterns that match our patterns
        assert "ABCD1234" not in result
        assert "12345678" not in result
        assert "movie" in result
        assert ".mkv" in result
        # EFAB5678 might remain if it doesn't match underscore pattern exactly
    
    def test_remove_crc32_pattern_custom_pattern(self):
        """Test removal with custom pattern."""
        filename = "movie#ABCD1234#.mkv"
        custom_pattern = r'#[A-Fa-f0-9]{8}#'
        
        result = self.pattern_manager.remove_crc32_pattern(filename, custom_pattern)
        assert result == "movie.mkv"
    
    def test_remove_crc32_pattern_not_found(self):
        """Test removal when no pattern is found."""
        filename = "movie.mkv"
        
        with pytest.raises(PatternNotFoundError) as exc_info:
            self.pattern_manager.remove_crc32_pattern(filename)
        
        assert filename in str(exc_info.value)
    
    def test_remove_crc32_pattern_custom_not_found(self):
        """Test removal with custom pattern when not found."""
        filename = "movie.mkv"
        custom_pattern = r'#[A-Fa-f0-9]{8}#'
        
        with pytest.raises(PatternNotFoundError):
            self.pattern_manager.remove_crc32_pattern(filename, custom_pattern)
    
    def test_remove_crc32_pattern_invalid_custom(self):
        """Test removal with invalid custom pattern."""
        filename = "movie.mkv"
        invalid_pattern = r'[invalid regex'
        
        with pytest.raises(InvalidPatternError):
            self.pattern_manager.remove_crc32_pattern(filename, invalid_pattern)
    
    # Test pattern info
    def test_get_pattern_info(self):
        """Test getting pattern information."""
        filename = "movie[ABCD1234].mkv"
        info = self.pattern_manager.get_pattern_info(filename)
        
        assert info is not None
        pattern_used, crc32_value, full_match = info
        assert pattern_used == r'\[([A-Fa-f0-9]{8})\]'
        assert crc32_value == "ABCD1234"
        assert full_match == "[ABCD1234]"
    
    def test_get_pattern_info_no_match(self):
        """Test getting pattern info when no match."""
        filename = "movie.mkv"
        info = self.pattern_manager.get_pattern_info(filename)
        assert info is None
    
    # Test filename cleaning
    def test_clean_filename(self):
        """Test filename cleaning after pattern removal."""
        test_cases = [
            ("movie..mkv", "movie.mkv"),
            ("file__test.txt", "file_test.txt"),
            ("movie--.mp4", "movie.mp4"),
            ("  file  .txt", "file.txt"),  # Spaces before extension are cleaned
            ("movie_.mkv", "movie.mkv"),
            ("movie-.mkv", "movie.mkv"),
            ("file test.txt", "file test.txt"),  # Internal spaces preserved when not before extension
        ]
        
        for input_name, expected in test_cases:
            result = self.pattern_manager._clean_filename(input_name)
            assert result == expected, f"Expected '{expected}', got '{result}'"
    
    # Test edge cases
    def test_case_insensitive_matching(self):
        """Test that pattern matching is case insensitive for hex."""
        filenames = [
            "movie[abcd1234].mkv",
            "file[ABCD1234].txt",
            "test[AbCd1234].mp4",
            "video[deadbeef].avi"
        ]
        
        for filename in filenames:
            match = self.pattern_manager.find_crc32_in_filename(filename)
            assert match is not None, f"Should find CRC32 in: {filename}"
            # Extracted CRC32 should be uppercase
            crc32 = self.pattern_manager.extract_crc32_from_filename(filename)
            assert crc32.isupper(), f"CRC32 should be uppercase: {crc32}"
    
    def test_pattern_priority(self):
        """Test that more specific patterns are matched first."""
        # Bracket format should be matched first
        filename = "movie[ABCD1234]EFAB5678.mkv"
        match = self.pattern_manager.find_crc32_in_filename(filename)
        assert match.group(1) == "ABCD1234"  # Should match bracket format first
    
    def test_empty_filename(self):
        """Test handling of empty filename."""
        match = self.pattern_manager.find_crc32_in_filename("")
        assert match is None
        
        crc32 = self.pattern_manager.extract_crc32_from_filename("")
        assert crc32 is None
    
    def test_filename_with_extension_only(self):
        """Test handling of filename with extension only."""
        filename = ".mkv"
        match = self.pattern_manager.find_crc32_in_filename(filename)
        assert match is None


# Integration tests
class TestPatternManagerIntegration:
    """Integration tests for PatternManager with real-world scenarios."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.pattern_manager = PatternManager()
    
    def test_real_world_filenames_safe_patterns(self):
        """Test with real-world filename examples using safe patterns only."""
        test_files = [
            # Anime/TV releases - only safe patterns
            ("[SubGroup] Series S01E01 [1080p][ABCD1234].mkv", "ABCD1234"),
            ("Movie.2023.1080p.BluRay.x264-GROUP[DEADBEEF].mkv", "DEADBEEF"),
            ("Series.S01E01.720p.HDTV.x264-GROUP (12345678).avi", "12345678"),
            
            # Archive files - safe patterns
            ("backup-2023-01-01[ABCD1234].tar.gz", "ABCD1234"),
            ("photos_vacation(DEADBEEF).zip", "DEADBEEF"),
            ("software{CAFEBABE}.zip", "CAFEBABE"),
        ]
        
        for filename, expected_crc in test_files:
            extracted = self.pattern_manager.extract_crc32_from_filename(filename)
            assert extracted == expected_crc, f"Failed for {filename}: expected {expected_crc}, got {extracted}"
    
    def test_real_world_filenames_unsafe_patterns_not_detected(self):
        """Test that real-world filenames with unsafe patterns are not detected in safe mode."""
        test_files = [
            # These should NOT be detected in safe mode
            ("software-v1.2.3_ABCD1234_.zip", None),  # Underscore format
            ("game.iso.DEADBEEF.torrent", None),       # Dot format (at end)
            ("file-CAFEBABE-.txt", None),              # Dash format
            ("movie~12345678~.mkv", None),             # Tilde format
        ]
        
        for filename, expected_crc in test_files:
            extracted = self.pattern_manager.extract_crc32_from_filename(filename)
            assert extracted == expected_crc, f"Should not detect unsafe pattern in {filename}, got {extracted}"
    
    def test_complex_removal_scenarios_safe_patterns(self):
        """Test complex CRC32 removal scenarios using safe patterns only."""
        test_cases = [
            # Multiple CRC32s, remove first (both safe patterns)
            ("[Group] Movie [ABCD1234] (EFAB5678).mkv", "[Group] Movie (EFAB5678).mkv"),
            
            # CRC32 at different positions (safe patterns only)
            ("[ABCD1234] Movie Title.mkv", "Movie Title.mkv"),
            ("Movie Title [ABCD1234].mkv", "Movie Title.mkv"),
            ("Movie [ABCD1234] Title.mkv", "Movie Title.mkv"),
            ("Movie {DEADBEEF} Title.mkv", "Movie Title.mkv"),
        ]
        
        for original, expected_pattern in test_cases:
            result = self.pattern_manager.remove_crc32_pattern(original)
            # Normalize spaces for comparison
            result_normalized = re.sub(r'\s+', ' ', result).strip()
            expected_normalized = re.sub(r'\s+', ' ', expected_pattern).strip()
            assert result_normalized == expected_normalized, f"Expected '{expected_normalized}', got '{result_normalized}'"

class TestUnsafePatterns:
    """Test unsafe pattern functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.safe_manager = PatternManager(allow_unsafe_patterns=False)
        self.unsafe_manager = PatternManager(allow_unsafe_patterns=True)
    
    def test_underscore_format_unsafe_only(self):
        """Test that underscore format is only detected with unsafe patterns enabled."""
        filenames = [
            "movie_ABCD1234_.mkv",
            "file_12345678_.txt",
            "test_DEADBEEF_final.mp4"
        ]
        
        for filename in filenames:
            # Safe mode should not find it
            safe_match = self.safe_manager.find_crc32_in_filename(filename)
            assert safe_match is None, f"Safe mode should not find CRC32 in: {filename}"
            
            # Unsafe mode should find it
            unsafe_match = self.unsafe_manager.find_crc32_in_filename(filename)
            assert unsafe_match is not None, f"Unsafe mode should find CRC32 in: {filename}"
    
    def test_dot_format_unsafe_only(self):
        """Test that dot format is only detected with unsafe patterns enabled."""
        filenames = [
            "movie.ABCD1234..mkv",
            "file.12345678..txt",
            "test.DEADBEEF.final.mp4"
        ]
        
        for filename in filenames:
            # Safe mode should not find it
            safe_match = self.safe_manager.find_crc32_in_filename(filename)
            assert safe_match is None, f"Safe mode should not find CRC32 in: {filename}"
            
            # Unsafe mode should find it
            unsafe_match = self.unsafe_manager.find_crc32_in_filename(filename)
            assert unsafe_match is not None, f"Unsafe mode should find CRC32 in: {filename}"
    
    def test_dash_format_unsafe_only(self):
        """Test that dash format is only detected with unsafe patterns enabled."""
        filenames = [
            "movie-ABCD1234-.mkv",
            "file-12345678-.txt",
            "test-DEADBEEF-final.mp4"
        ]
        
        for filename in filenames:
            # Safe mode should not find it
            safe_match = self.safe_manager.find_crc32_in_filename(filename)
            assert safe_match is None, f"Safe mode should not find CRC32 in: {filename}"
            
            # Unsafe mode should find it
            unsafe_match = self.unsafe_manager.find_crc32_in_filename(filename)
            assert unsafe_match is not None, f"Unsafe mode should find CRC32 in: {filename}"
    
    def test_tilde_format_unsafe_only(self):
        """Test that tilde format is only detected with unsafe patterns enabled."""
        filenames = [
            "movie~ABCD1234~.mkv",
            "file~12345678~.txt",
            "test~DEADBEEF~final.mp4"
        ]
        
        for filename in filenames:
            # Safe mode should not find it
            safe_match = self.safe_manager.find_crc32_in_filename(filename)
            assert safe_match is None, f"Safe mode should not find CRC32 in: {filename}"
            
            # Unsafe mode should find it
            unsafe_match = self.unsafe_manager.find_crc32_in_filename(filename)
            assert unsafe_match is not None, f"Unsafe mode should find CRC32 in: {filename}"
    

    
    def test_safe_patterns_work_in_both_modes(self):
        """Test that safe patterns work in both safe and unsafe modes."""
        filenames = [
            "movie[ABCD1234].mkv",
            "file(12345678).txt",
            "test{DEADBEEF}.mp4"
        ]
        
        for filename in filenames:
            # Both modes should find safe patterns
            safe_match = self.safe_manager.find_crc32_in_filename(filename)
            assert safe_match is not None, f"Safe mode should find CRC32 in: {filename}"
            
            unsafe_match = self.unsafe_manager.find_crc32_in_filename(filename)
            assert unsafe_match is not None, f"Unsafe mode should find CRC32 in: {filename}"
    
    def test_dynamic_pattern_switching(self):
        """Test dynamically enabling/disabling unsafe patterns."""
        filename = "test_ABCD1234_.mkv"
        
        # Start with safe patterns
        manager = PatternManager(allow_unsafe_patterns=False)
        match_before = manager.find_crc32_in_filename(filename)
        assert match_before is None
        
        # Enable unsafe patterns
        manager.set_allow_unsafe_patterns(True)
        match_after = manager.find_crc32_in_filename(filename)
        assert match_after is not None
        assert match_after.group(1) == "ABCD1234"
        
        # Disable unsafe patterns again
        manager.set_allow_unsafe_patterns(False)
        match_disabled = manager.find_crc32_in_filename(filename)
        assert match_disabled is None
    
    def test_removal_with_unsafe_patterns(self):
        """Test CRC32 removal with unsafe patterns."""
        filename = "movie_ABCD1234_.mkv"
        
        # Safe mode should not be able to remove it
        with pytest.raises(PatternNotFoundError):
            self.safe_manager.remove_crc32_pattern(filename)
        
        # Unsafe mode should be able to remove it
        result = self.unsafe_manager.remove_crc32_pattern(filename)
        assert "ABCD1234" not in result
        assert "movie" in result
        assert ".mkv" in result
    
    def test_extraction_with_unsafe_patterns(self):
        """Test CRC32 extraction with unsafe patterns."""
        test_cases = [
            ("movie_ABCD1234_.mkv", "ABCD1234"),
            ("file.DEADBEEF..txt", "DEADBEEF"),
            ("test-12345678-.mp4", "12345678"),
            ("video~CAFEBABE~.avi", "CAFEBABE"),
        ]
        
        for filename, expected_crc in test_cases:
            # Safe mode should not extract
            safe_result = self.safe_manager.extract_crc32_from_filename(filename)
            assert safe_result is None, f"Safe mode should not extract from: {filename}"
            
            # Unsafe mode should extract
            unsafe_result = self.unsafe_manager.extract_crc32_from_filename(filename)
            assert unsafe_result == expected_crc, f"Expected {expected_crc}, got {unsafe_result}"


class TestSafeVsUnsafePatterns:
    """Test suite for safe vs unsafe pattern behavior."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.safe_manager = PatternManager(allow_unsafe_patterns=False)
        self.unsafe_manager = PatternManager(allow_unsafe_patterns=True)
    
    def test_safe_patterns_only_by_default(self):
        """Test that only safe patterns are detected by default."""
        # These should be found (safe patterns)
        safe_filenames = [
            "movie[ABCD1234].mkv",
            "file(12345678).txt", 
            "test{DEADBEEF}.mp4"
        ]
        
        for filename in safe_filenames:
            match = self.safe_manager.find_crc32_in_filename(filename)
            assert match is not None, f"Should find CRC32 in safe pattern: {filename}"
        
        # These should NOT be found (unsafe patterns, disabled by default)
        unsafe_filenames = [
            "movie_ABCD1234_.mkv",     # underscore both sides
            "file.12345678..txt",      # dot both sides  
            "test-DEADBEEF-.mp4",      # dash both sides
            "movie_ABCD1234.mkv",      # underscore at end
            "file.12345678.txt",       # dot at end
            "test-DEADBEEF.mp4"        # dash at end
        ]
        
        for filename in unsafe_filenames:
            match = self.safe_manager.find_crc32_in_filename(filename)
            assert match is None, f"Should NOT find CRC32 in unsafe pattern (safe mode): {filename}"
    
    def test_unsafe_patterns_when_enabled(self):
        """Test detection when unsafe patterns are enabled."""
        # All patterns should now be detected (except bare format which is not supported)
        all_filenames = [
            ("movie[ABCD1234].mkv", "ABCD1234"),      # safe
            ("file(12345678).txt", "12345678"),       # safe
            ("test{DEADBEEF}.mp4", "DEADBEEF"),       # safe
            ("movie_ABCD1234_.mkv", "ABCD1234"),      # unsafe
            ("file.12345678..txt", "12345678"),       # unsafe
            ("test-DEADBEEF-.mp4", "DEADBEEF"),       # unsafe
            ("movie_ABCD1234.mkv", "ABCD1234"),       # unsafe (underscore at end)
            # Note: bare format (filmABCD1234.txt) is NOT supported - too ambiguous
        ]
        
        for filename, expected_crc in all_filenames:
            match = self.unsafe_manager.find_crc32_in_filename(filename)
            assert match is not None, f"Should find CRC32 with unsafe patterns enabled: {filename}"
            assert match.group(1).upper() == expected_crc, f"Expected {expected_crc}, got {match.group(1)}"
    
    def test_dynamic_pattern_switching(self):
        """Test dynamically enabling/disabling unsafe patterns."""
        filename = "movie_ABCD1234.mkv"  # Unsafe pattern
        
        # Start with safe patterns only
        manager = PatternManager(allow_unsafe_patterns=False)
        match_before = manager.find_crc32_in_filename(filename)
        assert match_before is None, "Should not find unsafe pattern initially"
        
        # Enable unsafe patterns
        manager.set_allow_unsafe_patterns(True)
        match_after = manager.find_crc32_in_filename(filename)
        assert match_after is not None, "Should find unsafe pattern after enabling"
        assert match_after.group(1) == "ABCD1234"
        
        # Disable unsafe patterns again
        manager.set_allow_unsafe_patterns(False)
        match_disabled = manager.find_crc32_in_filename(filename)
        assert match_disabled is None, "Should not find unsafe pattern after disabling"
    
    def test_safe_patterns_always_work(self):
        """Test that safe patterns work regardless of unsafe pattern setting."""
        safe_filename = "movie[ABCD1234].mkv"
        
        # Should work with safe patterns only
        match_safe = self.safe_manager.find_crc32_in_filename(safe_filename)
        assert match_safe is not None
        assert match_safe.group(1) == "ABCD1234"
        
        # Should also work with unsafe patterns enabled
        match_unsafe = self.unsafe_manager.find_crc32_in_filename(safe_filename)
        assert match_unsafe is not None
        assert match_unsafe.group(1) == "ABCD1234"
    
    def test_pattern_priority_safe_first(self):
        """Test that safe patterns are matched before unsafe patterns."""
        # Filename with both safe and unsafe patterns
        filename = "movie[ABCD1234]_EFAB5678_.mkv"
        
        match = self.unsafe_manager.find_crc32_in_filename(filename)
        assert match is not None
        # Should match the safe pattern (bracket) first
        assert match.group(1) == "ABCD1234", "Safe patterns should have priority"
    
    def test_removal_respects_pattern_safety(self):
        """Test that pattern removal respects safe/unsafe settings."""
        # Safe pattern removal should work in both modes
        safe_filename = "movie[ABCD1234].mkv"
        
        result_safe = self.safe_manager.remove_crc32_pattern(safe_filename)
        assert result_safe == "movie.mkv"
        
        result_unsafe = self.unsafe_manager.remove_crc32_pattern(safe_filename)
        assert result_unsafe == "movie.mkv"
        
        # Unsafe pattern removal should only work with unsafe patterns enabled
        unsafe_filename = "movie_ABCD1234.mkv"
        
        with pytest.raises(PatternNotFoundError):
            self.safe_manager.remove_crc32_pattern(unsafe_filename)
        
        result_unsafe_enabled = self.unsafe_manager.remove_crc32_pattern(unsafe_filename)
        assert result_unsafe_enabled == "movie.mkv"