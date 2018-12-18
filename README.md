# CanPublish

## Purpose
This repository houses or points to all scripts, programs, and dependencies 
needed to convert raw model output from CanESM5 to the final, published form
including conversion to timeseries, unit conversion, and CMOR-ization.

NCS, 12/2018 - updates for pycmor

## pycmor quick setup instructions

- clone this ncvonv repository and checkout the pycmor branch
- setup the anaconda environment (bin/pycmor/ens-setup.sh)
- get the spreadsheet (tables/backup_google_spreadsheet1.py) and store 
  with an .xlsx extension.
- link the pycmor utilities from "bin/pycmor/*" to your working directory
- link the cmor table directory into your working directory (cmor_tools/cmip6-cmor-tables)
- link the user json file into your directory (tables/cccma_user_input.json)
- Edit the callcp.sh script, defining parameters as appropriate and execute.
- Examine the CMIP6 directory for output, and the log files for info & errors.
