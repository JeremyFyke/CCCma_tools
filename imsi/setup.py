"""The setup script."""

from setuptools import setup, find_packages
from imsi import __version__

with open("README.rst") as readme_file:
    readme = readme_file.read()

history = ""

requirements = [
    "isodate",
    "cftime",
    "xarray",
    "dataclasses",
    "json5",
    "click",
    "pydantic",
    "omegaconf",
    "pandas",
    "rich",
]
test_requires = ["coverage", "pytest"]
extras = {
    "test": test_requires,
}

setup(
    author="CCCma Technical Development Team",
    author_email="",
    python_requires=">=3.10",
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: Open Government License Canada",
        "Natural Language :: English",
        "Programming Language :: Python :: 3.10",
    ],
    description="Integrated Modelling System Infrastructure (IMSI) is a comprehensive software project used to download, configure, build and run the suite of models in the CCCma Integrated Modelling System.",
    entry_points={
        "console_scripts": [
            "imsi=imsi.cli.entry:cli",
        ],
    },
    install_requires=requirements,
    license="Open Government License Canada 2.0",
    long_description=readme + "\n\n" + history,
    include_package_data=True,
    keywords="imsi",
    name="imsi",
    packages=find_packages(include=["imsi", "imsi.*"]),
    package_data={ "imsi" : ["shell_interface/config_hooks_collection_config.json", "cli/*.sh"] },
    test_suite="tests",
    extras_require={"tests": test_requires},
    url="",
    version=__version__,
    zip_safe=False,
)
