import os
from setuptools import Extension, setup


def main():
    # Metadata/version live in pyproject.toml; only platform compiler options
    # require executable configuration. Do not import the package while building.
    setup(ext_modules=[Extension(
              "cjson5._core",
              ["src/native/parser.cpp", "src/native/encoder.cpp", "src/native/python.cpp", "src/native/async.cpp"],
              depends=["src/native/parser.hpp", "src/native/encoder.hpp", "src/native/unicode.hpp", "src/native/output.hpp"],
              language="c++",
              extra_compile_args=["/std:c++14", "/utf-8"] if os.name == "nt"
              else ["-std=c++14", "-Wall", "-Wextra"],
          )])


if __name__ == "__main__":
    main()
