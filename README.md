# CanPublish

## Purpose
This repository houses or points to all scripts, programs, and dependencies 
needed to convert raw model output from CanESM5 to the final, published form
including conversion to timeseries, unit conversion, and CMOR-ization.

NCS, 12/2018 - updates for pycmor

## pycmor quick setup instructions

- clone this ncvonv repository
- get the spreadsheet (tables/backup_google_spreadsheet1.py)
- pycmor utilities are in "bin/pycmor"
- setup the anaconda environment (bin/pycmor/ens-setup.sh)
- Edit the callcp.sh script, defining parameters as appropriate and execute.
