"""Core business logic module for XenCRC."""

from .patterns import PatternManager
from .crc32 import CRC32Calculator
from .filename import FilenameManager
from .models import FileOperation, OperationType, VerificationResult, VerificationStatus

__all__ = [
    'PatternManager', 
    'CRC32Calculator', 
    'FilenameManager',
    'FileOperation',
    'OperationType',
    'VerificationResult',
    'VerificationStatus'
]
