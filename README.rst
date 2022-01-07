=================================================
Integrated Modelling System Infrastructure (IMSI)
=================================================


.. image:: https://img.shields.io/pypi/v/imsi.svg
        :target: https://pypi.python.org/pypi/imsi

.. image:: https://readthedocs.org/projects/imsi/badge/?version=latest
        :target: https://imsi.readthedocs.io/en/latest/?version=latest
        :alt: Documentation Status


The Integrated Modelling System Infrastructure (IMSI) is a comprehensive python based package used to download, configure, 
build and run the suite of models in the CCCma Integrated Modelling System.


* [Open Government License - Canada version 2.0](https://open.canada.ca/en/open-government-licence-canada)
* Documentation: https://imsi.readthedocs.io.


Installation
------------

You can install imsi as below. It is recommendad to install it in a python or conda virtual environment.
    
.. code-block bash    
    #python3 -m venv /path/to/new/virtual/environment # or
    # conda create -n imsi-test python=3.10


    git clone git@gitlab.com:swartn/imsi.git
    cd imsi
    pip install .      # for usage
    # pip install -e . # for development
    
Basic usage
-----------

python3 imsi/cli.py  setup --runid='def'

Features
--------

* TODO
