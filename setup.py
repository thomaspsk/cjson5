import os
from pathlib import Path

from setuptools import Extension, find_packages, setup


def main():
    setup(name="cjson5",
          version="0.1.0rc1",
          description="C++ implementation of a JSON5 serializer/deserializer",
          long_description=Path(__file__).with_name("README.md").read_text(encoding="utf-8"),
          long_description_content_type="text/markdown",
          url="https://github.com/thomaspsk/cjson5",
          project_urls={"Issues": "https://github.com/thomaspsk/cjson5/issues",
                        "Source": "https://github.com/thomaspsk/cjson5"},
          python_requires=">=3.11",
          classifiers=["Development Status :: 3 - Alpha",
                       "Programming Language :: Python :: 3",
                       "Programming Language :: Python :: Implementation :: CPython",
                       "Programming Language :: C++"],
          author="Thomas Kearvell",
          author_email="tom.kearvell@gmail.com",
          license_files=["LICENSE", "docs/UNICODE-LICENSE.txt"],
          package_dir={"": "src"},
          packages=find_packages("src"),
          package_data={"cjson5": ["*.pyi", "py.typed"]},
          ext_modules=[Extension(
              "cjson5._core",
              ["src/native/parser.cpp", "src/native/encoder.cpp", "src/native/python.cpp", "src/native/async.cpp"],
              depends=["src/native/parser.hpp", "src/native/encoder.hpp", "src/native/unicode.hpp"],
              language="c++",
              extra_compile_args=["/std:c++14", "/utf-8"] if os.name == "nt"
              else ["-std=c++14", "-Wall", "-Wextra"],
          )])


if __name__ == "__main__":
    main()
