#!/usr/bin/env python3
"""Prometheus - AI-Powered Cross-Game Save Reverse Engineering & Smart Editor Factory"""
from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="prometheus-save-forge",
    version="1.0.0",
    author="MoWang-727",
    description="AI-Powered Cross-Game Save Reverse Engineering & Smart Editor Factory",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/MoWang-727/Prometheus",
    packages=find_packages(include=["core", "core.*", "agents", "agents.*", "api", "api.*"]),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Intended Audience :: End Users/Desktop",
        "Topic :: Games/Entertainment",
        "Topic :: Software Development :: Reverse Engineering",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: C",
        "Programming Language :: C#",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.10",
    install_requires=requirements,
    entry_points={
        "console_scripts": [
            "prometheus=cli:main",
        ],
    },
)
