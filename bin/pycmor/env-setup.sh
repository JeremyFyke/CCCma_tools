#!/bin/bash
# setup the Anaconda environment for pycmor 
# ncs 12/2018, modified from the CMOR website

conda config --set ssl_verify False

conda create -n tCMOR
conda install ipython, xarray, netCDF4, openpyxl
conda install-c conda-forge cmor
source activate tCMOR
