# imsi-cli

The imsi-cli provides a decoupled interface for running imsi (also called imsi-src to refer to the base imsi source -- e.g., this repository). 

It relies heavily on [pipx](https://github.com/pypa/pipx), specifically, `pipx run ...` [read more here](https://pipx.pypa.io/stable/docs/#pipx-run).

`pipx run ...` creates an ephemeral (i.e. temporary) virtual environment while running CLI commands such as those provided by imsi-src.

The behaviour is the following:

1. When an imsi-cli command is issued, a virtual environment is created in `~/.local` that imsi-src is installed to.
2. When `imsi setup ...` is issued, it clones imsi-src to a temporary location it runs the setup steps provided in the imsi source code. 
    * To save time, users can specify a submodule with `--imsi_submodule` that directs imsi-cli to a repository with imsi-src (e.g. CCCma_tools). This option saves cloning irrelevant code.
    * If no `--imsi_submodule` path is provided, it will simply clone the repository specified in `--repo`. 
3. imsi-cli related commands are saved to a log file `.imsi-cli.log`. 

# Installation (developers/technical staff only)

imsi-cli is a python package. This means it should be run in a virtual environment, even though it creates and manages virtual environments behind the scenes. The imsi-cli itself has few dependencies, and due to being decoupled from imsi-src as much as possible, shouldn't need to be installed frequently. As such, it should be safe to provide group level access to `imsi-cli`. To do so, follow these steps:

## Step 1.

Clone a version of `imsi` containing the `imsi-cli` code.

## Step 2.

Create a virtual environment with `python>=3.6`, though versions of python that are in `security` phase and not end-of-life should be used. Please consult [this webpage](https://devguide.python.org/versions/) for more information.

## Step 3.

Install `imsi-cli` in the new environment with `pip install .`