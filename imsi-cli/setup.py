from setuptools import setup, find_packages

requires = ["pipx", "Click", "GitPython"]
test_requires = ["pytest", "coverage"]

extras = {
    "test": test_requires,
}

setup(
    name="imsi-cli",
    version="0.1.0",
    py_modules=[
        "imsi_entry",
        "imsi_commands",
        "imsi_setup",
        "imsi_standalone_commands",
    ],
    packages=find_packages(),
    install_requires=requires,
    test_requires=test_requires,
    extras_require=extras,
    entry_points={
        "console_scripts": [
            "imsi=imsi_entry:cli",
        ],
    },
)
