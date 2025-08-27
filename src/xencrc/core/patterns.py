"""
CRC32 pattern management for filename operations.

This module provides the PatternManager class for detecting, validating,
and manipulating CRC32 patterns in filenames. It supports common CRC32
formats and allows custom pattern matching.
"""

import re
from typing import ClassVar
from typing import List
from typing import Match
from typing import Optional
from typing import Tuple

from ..utils.exceptions import InvalidCRC32FormatError
from ..utils.exceptions import InvalidPatternError
from ..utils.exceptions import PatternNotFoundError


class PatternManager:
    """
    Manages CRC32 pattern detection and manipulation in filenames.

    This class provides functionality to:
    - Detect CRC32 patterns in filenames using predefined or custom patterns
    - Validate CRC32 format and structure
    - Remove CRC32 patterns from filenames
    - Support multiple common CRC32 formatting conventions
    """

    # Safe patterns - unambiguous CRC32 formats with clear, uncommon delimiters
    # These are very unlikely to appear naturally in filenames with 8 hex characters
    SAFE_CRC32_PATTERNS: ClassVar[list[str]] = [
        r"\[([A-Fa-f0-9]{8})\]",  # [ABCD1234] - bracket format
        r"\(([A-Fa-f0-9]{8})\)",  # (ABCD1234) - parentheses format
        r"\{([A-Fa-f0-9]{8})\}",  # {ABCD1234] - brace format
    ]

    # Unsafe patterns - potentially ambiguous formats that might match unintended content
    # These require explicit enabling via allow_unsafe_patterns flag
    UNSAFE_CRC32_PATTERNS: ClassVar[list[str]] = [
        r"_([A-Fa-f0-9]{8})_",  # _ABCD1234_ - underscore format (both sides)
        r"\.([A-Fa-f0-9]{8})\.",  # .ABCD1234. - dot format (both sides)
        r"-([A-Fa-f0-9]{8})-",  # -ABCD1234- - dash format (both sides)
        r"~([A-Fa-f0-9]{8})~",  # ~ABCD1234~ - tilde format (both sides)
        r"_([A-Fa-f0-9]{8})(?=\.|$)",  # _ABCD1234 - underscore format (at end or before extension)
        r"\.([A-Fa-f0-9]{8})(?=\.|$)",  # .ABCD1234 - dot format (at end or before extension)
        r"-([A-Fa-f0-9]{8})(?=\.|$)",  # -ABCD1234 - dash format (at end or before extension)
        r"~([A-Fa-f0-9]{8})(?=\.|$)",  # ~ABCD1234 - tilde format (at end or before extension)
        # Note: Bare format (ABCD1234) is NOT supported - too ambiguous and error-prone
    ]

    def __init__(self, allow_unsafe_patterns: bool = False):
        """Initialize the PatternManager with compiled regex patterns.

        Args:
            allow_unsafe_patterns: If True, include potentially ambiguous patterns
        """
        self.allow_unsafe_patterns = allow_unsafe_patterns
        self._update_compiled_patterns()

    def _update_compiled_patterns(self):
        """Update compiled patterns based on current settings."""
        patterns = self.SAFE_CRC32_PATTERNS.copy()
        if self.allow_unsafe_patterns:
            patterns.extend(self.UNSAFE_CRC32_PATTERNS)
        self._compiled_patterns = [re.compile(pattern) for pattern in patterns]
        self._all_patterns = patterns

    def set_allow_unsafe_patterns(self, allow: bool):
        """Enable or disable unsafe pattern matching.

        Args:
            allow: If True, enable unsafe patterns; if False, use only safe patterns
        """
        if self.allow_unsafe_patterns != allow:
            self.allow_unsafe_patterns = allow
            self._update_compiled_patterns()

    def find_crc32_in_filename(
        self, filename: str, custom_pattern: Optional[str] = None
    ) -> Optional[Match[str]]:
        """
        Find the first CRC32 pattern match in a filename.

        Args:
            filename: The filename to search for CRC32 patterns
            custom_pattern: Optional custom regex pattern to use instead of predefined patterns

        Returns:
            Match object if a CRC32 pattern is found, None otherwise

        Raises:
            InvalidPatternError: If custom_pattern is provided but invalid
        """
        if custom_pattern:
            try:
                pattern = re.compile(custom_pattern)
                match = pattern.search(filename)
                if match and len(match.groups()) >= 1:
                    # Validate that the captured group looks like a CRC32
                    potential_crc = match.group(1)
                    if self.validate_crc32_format(potential_crc):
                        return match
                return None
            except re.error as e:
                raise InvalidPatternError(custom_pattern, str(e)) from e

        # Try predefined patterns in order of specificity
        for pattern in self._compiled_patterns:
            match = pattern.search(filename)
            if match:
                return match

        return None

    def find_all_crc32_in_filename(
        self, filename: str, custom_pattern: Optional[str] = None
    ) -> List[Match[str]]:
        """
        Find all CRC32 pattern matches in a filename.

        Args:
            filename: The filename to search for CRC32 patterns
            custom_pattern: Optional custom regex pattern to use instead of predefined patterns

        Returns:
            List of Match objects for all CRC32 patterns found

        Raises:
            InvalidPatternError: If custom_pattern is provided but invalid
        """
        matches = []

        if custom_pattern:
            try:
                pattern = re.compile(custom_pattern)
                for match in pattern.finditer(filename):
                    if len(match.groups()) >= 1:
                        # Validate that the captured group looks like a CRC32
                        potential_crc = match.group(1)
                        if self.validate_crc32_format(potential_crc):
                            matches.append(match)
                return matches
            except re.error as e:
                raise InvalidPatternError(custom_pattern, str(e)) from e

        # Try all enabled patterns
        for pattern in self._compiled_patterns:
            matches.extend(pattern.finditer(filename))

        return matches

    def extract_crc32_from_filename(
        self, filename: str, custom_pattern: Optional[str] = None
    ) -> Optional[str]:
        """
        Extract the CRC32 value from a filename.

        Args:
            filename: The filename to extract CRC32 from
            custom_pattern: Optional custom regex pattern to use

        Returns:
            The CRC32 value as uppercase 8-character hex string, or None if not found
        """
        match = self.find_crc32_in_filename(filename, custom_pattern)
        if match and len(match.groups()) >= 1:
            return match.group(1).upper()
        return None

    def remove_crc32_pattern(
        self,
        filename: str,
        custom_pattern: Optional[str] = None,
        remove_all: bool = False,
    ) -> str:
        """
        Remove CRC32 pattern(s) from a filename.

        Args:
            filename: The filename to remove CRC32 patterns from
            custom_pattern: Optional custom regex pattern to use for removal
            remove_all: If True, remove all CRC32 patterns; if False, remove only the first

        Returns:
            The filename with CRC32 pattern(s) removed

        Raises:
            PatternNotFoundError: If no CRC32 pattern is found in the filename
            InvalidPatternError: If custom_pattern is provided but invalid
        """
        original_filename = filename

        if custom_pattern:
            return self._remove_with_custom_pattern(
                filename, custom_pattern=custom_pattern, remove_all=remove_all
            )

        # Use enabled (pre-compiled) patterns
        filename, patterns_tried = self._remove_with_enabled_patterns(
            filename, remove_all=remove_all
        )

        if filename == original_filename:
            raise PatternNotFoundError(original_filename, patterns_tried)

        return self._clean_filename(filename)

    def _remove_with_custom_pattern(
        self, filename: str, *, custom_pattern: str, remove_all: bool
    ) -> str:
        """Remove pattern(s) using a user-provided regex pattern.

        Raises InvalidPatternError on invalid regex. Raises PatternNotFoundError
        if the pattern does not match the filename.
        """
        try:
            pattern = re.compile(custom_pattern)
        except re.error as e:
            raise InvalidPatternError(custom_pattern, str(e)) from e

        if remove_all:
            new_filename = pattern.sub("", filename)
        else:
            new_filename = pattern.sub("", filename, count=1)

        if new_filename == filename:
            raise PatternNotFoundError(filename, [custom_pattern])
        return self._clean_filename(new_filename)

    def _remove_with_enabled_patterns(
        self, filename: str, *, remove_all: bool
    ) -> tuple[str, list[str]]:
        """Remove pattern(s) using the enabled compiled patterns.

        Returns the possibly modified filename and the list of patterns tried.
        """
        patterns_tried: list[str] = []
        if remove_all:
            # Remove all CRC32 patterns by repeatedly checking until no more matches
            patterns_tried = self._all_patterns.copy()
            changed = True
            while changed:
                changed = False
                for pattern in self._compiled_patterns:
                    if pattern.search(filename):
                        new_filename = pattern.sub("", filename, count=1)
                        if new_filename != filename:
                            filename = new_filename
                            changed = True
                            break  # Start over with all patterns
        else:
            # Remove only the first match found
            for i, pattern in enumerate(self._compiled_patterns):
                patterns_tried.append(self._all_patterns[i])
                if pattern.search(filename):
                    filename = pattern.sub("", filename, count=1)
                    break
        return filename, patterns_tried

    def validate_crc32_format(self, crc32: str) -> bool:
        """
        Validate that a string is a properly formatted CRC32.

        Args:
            crc32: The string to validate as a CRC32

        Returns:
            True if the string is a valid 8-character hexadecimal CRC32, False otherwise
        """
        if not isinstance(crc32, str):
            return False

        # Must be exactly 8 characters
        if len(crc32) != 8:
            return False

        # Must be valid hexadecimal
        try:
            int(crc32, 16)
            return True
        except ValueError:
            return False

    def validate_crc32_strict(self, crc32: str) -> None:
        """
        Strictly validate CRC32 format, raising an exception if invalid.

        Args:
            crc32: The string to validate as a CRC32

        Raises:
            InvalidCRC32FormatError: If the CRC32 format is invalid
        """
        if not self.validate_crc32_format(crc32):
            raise InvalidCRC32FormatError(crc32)

    def normalize_crc32(self, crc32: str) -> str:
        """
        Normalize a CRC32 to uppercase 8-character format.

        Args:
            crc32: The CRC32 string to normalize

        Returns:
            Normalized CRC32 as uppercase 8-character hex string

        Raises:
            InvalidCRC32FormatError: If the input is not a valid CRC32
        """
        self.validate_crc32_strict(crc32)
        return crc32.upper()

    def get_pattern_info(self, filename: str) -> Optional[Tuple[str, str, str]]:
        """
        Get information about the CRC32 pattern found in a filename.

        Args:
            filename: The filename to analyze

        Returns:
            Tuple of (pattern_used, crc32_value, full_match) if found, None otherwise
        """
        for i, pattern in enumerate(self._compiled_patterns):
            match = pattern.search(filename)
            if match:
                return (
                    self._all_patterns[i],  # Pattern used
                    match.group(1).upper(),  # CRC32 value
                    match.group(0),  # Full match
                )
        return None

    def _clean_filename(self, filename: str) -> str:
        """
        Clean up a filename after pattern removal.

        This method removes duplicate separators and cleans up spacing
        that might result from pattern removal.

        Args:
            filename: The filename to clean

        Returns:
            Cleaned filename
        """
        # Remove duplicate dots, underscores, and dashes
        filename = re.sub(r"\.{2,}", ".", filename)  # Multiple dots
        filename = re.sub(r"_{2,}", "_", filename)  # Multiple underscores
        filename = re.sub(r"-{2,}", "-", filename)  # Multiple dashes

        # Remove leading/trailing separators (but preserve extension dot and internal spaces)
        filename = filename.strip(" _-")

        # Handle cases where removal left orphaned separators before extension
        # e.g., "file_.ext" -> "file.ext", "file .ext" -> "file.ext"
        filename = re.sub(r"[_\-\s]+\.", ".", filename)

        return filename
