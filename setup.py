import os

from setuptools import Extension, find_packages, setup


def main():
    setup(name="cjson5",
          version="0.1.0",
          description="C++ implementation of a JSON5 serializer/deserializer",
          author="Thomas Kearvell",
          author_email="tom.kearvell@gmail.com",
          license_files=["LICENSE", "docs/UNICODE-LICENSE.txt"],
          package_dir={"": "src"},
          packages=find_packages("src"),
          ext_modules=[Extension(
              "cjson5._core",
              ["src/native/parser.cpp", "src/native/python.cpp"],
              depends=["src/native/parser.hpp", "src/native/unicode.hpp"],
              language="c++",
              extra_compile_args=["/std:c++14"] if os.name == "nt"
              else ["-std=c++14", "-Wall", "-Wextra"],
          )])


if __name__ == "__main__":
    main()
