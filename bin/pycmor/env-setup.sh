#!/bin/bash
# setup the Anaconda environment for pycmor 
# ncs 12/2018, modified from the CMOR website

SCRIPT=$(readlink -f "$0")
SCRIPTPATH=$(dirname "$SCRIPT")

conda config --set ssl_verify False

conda env create -f $SCRIPTPATH/CMOR.yml
