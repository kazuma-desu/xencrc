# XenCRC Test Suite

This directory contains a comprehensive test suite for the XenCRC CLI tool, providing thorough coverage of all functionality and edge cases.

## Test Structure

### Core Test Files

- **`conftest.py`** - Pytest configuration and shared fixtures
- **`test_*.py`** - Individual test modules for each component

### Test Categories

#### Unit Tests
- `test_crc32.py` - CRC32 calculation engine tests
- `test_patterns.py` - Pattern detection and management tests  
- `test_filename.py` - Filename manipulation tests
- `test_models.py` - Data model validation tests
- `test_exceptions.py` - Exception hierarchy tests
- `test_file_ops.py` - File operation utilities tests
- `test_sfv.py` - SFV file management tests
- `test_progress.py` - Progress indication tests
- `test_rich_output.py` - Terminal output formatting tests

#### CLI Tests
- `test_cli_main.py` - Main CLI interface tests
- `test_cli_edit.py` - Edit command tests
- `test_cli_verify.py` - Verify command tests
- `test_cli_sfv.py` - SFV command tests
- `test_main_entry.py` - Application entry point tests

#### Integration Tests
- `test_integration.py` - End-to-end workflow tests
- `test_performance.py` - Performance and scalability tests
- `test_coverage.py` - Comprehensive coverage validation tests

#### Infrastructure Tests
- `test_structure.py` - Project structure validation

## Test Data

### Generated Test Files
- `data/` - Test files with known CRC32 values
- `data/sfv_samples/` - Sample SFV files for testing
- `data/filename_samples/` - Files with various CRC32 patterns

### Test Fixtures
- Sample files with known content and CRC32 values
- Nested directory structures for recursive testing
- Large files for performance testing
- Unicode and special character test cases

## Running Tests

### Basic Test Execution
```bash
# Run all tests
uv run pytest tests/

# Run fast tests only (exclude slow performance tests)
uv run pytest tests/ -m "not slow"

# Run specific test categories
uv run pytest tests/test_integration.py -m integration
uv run pytest tests/test_performance.py -m performance
```

### Coverage Analysis
```bash
# Generate coverage report
uv run pytest tests/ --cov=src/xencrc --cov-report=term-missing --cov-report=html

# Fast coverage (exclude slow tests)
uv run pytest tests/ --cov=src/xencrc --cov-report=term-missing -m "not slow"
```

### Test Scripts
```bash
# Run comprehensive test suite
python tests/run_comprehensive_tests.py

# Generate test data
python tests/generate_test_data.py
```

## Test Coverage

Current coverage: **91.98%**

### Coverage by Module
- Core CRC32 engine: 100%
- Pattern management: 86.52%
- Filename operations: 95.58%
- Data models: 98.05%
- SFV management: 92.12%
- CLI interfaces: 80-92%
- UI components: 95-99%
- Exception handling: 100%

### Uncovered Areas
Most uncovered lines are:
- Error handling paths for rare edge cases
- Platform-specific code paths
- Interactive confirmation prompts
- Some CLI error conditions

## Test Features

### Comprehensive Fixtures
- **Known CRC32 Values**: Test files with predetermined checksums
- **Nested Directories**: Complex directory structures for recursive testing
- **Large Files**: 10MB+ files for performance validation
- **Unicode Support**: International filename and content testing
- **Error Simulation**: Mocked failures for error path testing

### Performance Testing
- **Memory Efficiency**: Validates constant memory usage for large files
- **Throughput Testing**: Measures processing speed and scalability
- **Concurrent Access**: Tests thread safety and parallel processing
- **Scalability Limits**: Tests with thousands of files

### Integration Testing
- **Complete Workflows**: End-to-end feature testing
- **CLI Integration**: Full command-line interface validation
- **Error Recovery**: Graceful handling of various failure scenarios
- **Cross-Platform**: Tests for different operating systems

### Edge Case Coverage
- Empty files and directories
- Very long filenames and paths
- Special characters and Unicode
- Circular symlinks
- Permission errors
- Malformed input files

## Test Markers

Tests are categorized with pytest markers:

- `@pytest.mark.slow` - Performance tests that take significant time
- `@pytest.mark.integration` - End-to-end integration tests
- `@pytest.mark.performance` - Performance and scalability tests
- `@pytest.mark.coverage` - Coverage validation tests

## Continuous Integration

The test suite is designed for CI/CD environments:

- Fast test subset for quick feedback
- Comprehensive test suite for release validation
- Coverage reporting with HTML output
- Performance benchmarking
- Cross-platform compatibility testing

## Test Data Generation

The `generate_test_data.py` script creates:

- Files with known CRC32 checksums
- Various SFV file formats (valid, malformed, empty)
- Filename patterns for testing detection
- Binary and text files with different characteristics

## Best Practices

### Writing New Tests
1. Use descriptive test names that explain the scenario
2. Include both positive and negative test cases
3. Test edge cases and boundary conditions
4. Use appropriate fixtures for test data
5. Mock external dependencies appropriately
6. Validate both success and error paths

### Test Organization
1. Group related tests in classes
2. Use clear docstrings for test purposes
3. Keep tests focused and atomic
4. Use parametrized tests for multiple similar scenarios
5. Separate unit, integration, and performance tests

### Performance Considerations
1. Mark slow tests appropriately
2. Use reasonable timeouts for performance tests
3. Clean up resources in test teardown
4. Monitor memory usage in performance tests
5. Use appropriate test data sizes

## Troubleshooting

### Common Issues
- **Import Errors**: Ensure `uv sync` has been run
- **Permission Errors**: Some tests may fail on restricted filesystems
- **Performance Variance**: Performance tests may vary based on hardware
- **Unicode Issues**: Some filesystems don't support Unicode filenames

### Debugging Tests
```bash
# Run with verbose output
uv run pytest tests/ -v

# Run specific failing test
uv run pytest tests/test_module.py::TestClass::test_method -v

# Show print statements
uv run pytest tests/ -s

# Drop into debugger on failure
uv run pytest tests/ --pdb
```

## Contributing

When adding new features:

1. Write tests first (TDD approach)
2. Ensure new code has >90% coverage
3. Add integration tests for new workflows
4. Update test documentation
5. Consider performance implications
6. Test cross-platform compatibility

The test suite is a critical part of XenCRC's quality assurance and should be maintained and expanded as the codebase grows.