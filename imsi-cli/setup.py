from setuptools import setup, find_packages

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
    install_requires=[
        "Click",
        "GitPython",
        # upstream imsi dependency. major downside to pythonpath is req to specify here
        "xarray[io]",
    ],
    entry_points={
        "console_scripts": [
            "imsi=imsi_entry:cli",
        ],
    },
)
