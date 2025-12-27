from setuptools import setup, find_packages

setup(
    name="data-quality-validator",
    version="0.1.0",
    description="A tool for validating data quality across various sources",
    packages=find_packages(),
    install_requires=[
        "pandas>=1.5.0",
        "numpy>=1.24.0",
        "pydantic>=2.0.0",
        "python-dotenv>=1.0.0",
        "click>=8.0.0",
        "rich>=13.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-cov>=4.0.0",
            "black>=23.0.0",
            "flake8>=6.0.0",
            "mypy>=1.0.0",
        ],
        "database": [
            "sqlalchemy>=2.0.0",
            "psycopg2-binary>=2.9.0",
        ],
        "excel": [
            "openpyxl>=3.1.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "dqv=data_quality_validator.cli:main",
        ],
    },
    python_requires=">=3.8",
)
