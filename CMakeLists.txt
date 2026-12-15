cmake_minimum_required(VERSION 3.22)
project(cjson5 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 14)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(cjson5_native STATIC src/native/parser.cpp src/native/encoder.cpp)
target_include_directories(cjson5_native PUBLIC src/native)
if(MSVC)
    # Source/test Unicode literals must not depend on the host ANSI code page.
    target_compile_options(cjson5_native PUBLIC /utf-8)
endif()

option(CJSON5_BUILD_BENCHMARKS "Build native storage accounting tool" OFF)
if(CJSON5_BUILD_BENCHMARKS)
    add_executable(cjson5_storage benchmarks/storage.cpp)
    target_link_libraries(cjson5_storage PRIVATE cjson5_native)
endif()

include(CTest)
if(BUILD_TESTING)
    add_executable(cjson5_native_tests tests/native/test_parser.cpp)
    target_link_libraries(cjson5_native_tests PRIVATE cjson5_native)
    add_test(NAME native_parser COMMAND cjson5_native_tests)

    add_executable(cjson5_encoder_tests tests/native/test_encoder.cpp)
    target_link_libraries(cjson5_encoder_tests PRIVATE cjson5_native)
    add_test(NAME native_encoder COMMAND cjson5_encoder_tests)

    if(CJSON5_BUILD_BENCHMARKS)
        add_test(NAME native_storage COMMAND cjson5_storage 100)
    endif()
endif()
