=================================================
Integrated Modelling System Infrastructure (IMSI)
=================================================

.. image:: https://readthedocs.org/projects/imsi/badge/?version=latest
        :target: https://imsi.readthedocs.io/en/latest/?version=latest
        :alt: Documentation Status


The Integrated Modelling System Infrastructure (IMSI) is a comprehensive python based package used to download, configure, 
build and run the suite of models in the CCCma Integrated Modelling System.


* Documentation: https://imsi.readthedocs.io.

License
-------
* `Open Government License - Canada version 2.0 <https://open.canada.ca/en/open-government-licence-canada>`_

Installation
------------

imsi is normally pre-installed on support machines by technical staff, and users need only source
an environment.

You can install imsi as below. It is recommendad to install it in a python or conda virtual environment.
    
.. code-block::  

    python3 -m venv /path/to/new/virtual/environment 
    source /path/to/new/virtual/environment/activate
    # conda create -n imsi-test python=3.10

    git clone git@gitlab.com:cccma/imsi.git
    cd imsi
    pip install .      # for usage
    # pip install -e . # for development
    
Basic usage
-----------

.. code-block:: 

    imsi -h # for help
    #
    # Setup a CanESM5.1 p1 CMIP6 piControl run
    imsi setup --repo=https://gitlab.com/cccma/canesm --ver=develop_canesm --exp=cmip6-piControl --model=canesm51_p1 --runid=imsi-test
    imsi build  # compile executables 
    ./save_restart_files.sh
    imsi submit # submit the run

Integration with CLI Tool
-------------------------

Group virtual environments are provided so that developers/users don't need to install imsi each time they want to use it. We have designed an interface, called the imsi-cli that performs the technical lifting to acheive this. The CLI is meant to interface with the cli provided in the main imsi source code (imsi-src).

To activate the CLI environments, users have two options. These options differ in how environments are created around imsi.

The first, we call the "Pythonpath" environment. Use this is if you don't plan on making changes to any of imsi's dependencies or changes to the main cli interface within the imsi-src code:

.. code-block::

    source /home/scrd102/cccma_libs/imsi/pyenv_3.9_imsi-cli-pp_2024-08-23/bin/activate

The second version builds virtual environments for each imsi command. This introduces a small performance penalty, but users have the flexibility to change imsi's environment and dependencies freely and can change the imsi-src cli interface reasonably flexibly. This environment is more suited for imsi development.

.. code-block::

    source /home/scrd102/cccma_libs/imsi/pyenv_3.9_imsi-cli-uv_2024-08-23/bin/activate
    
For more techincal details please see the imsi-cli subtree in this repo.