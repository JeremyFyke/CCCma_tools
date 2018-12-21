# CanPublish

## Purpose
This repository houses or points to all scripts, programs, and dependencies 
needed to convert raw model output from CanESM5 to the final, published form
including conversion to timeseries, unit conversion, and CMOR-ization.

NCS, 12/2018 - updates for pycmor

## pycmor quick setup instructions

- clone this ncconv repository and checkout the pycmor branch
    - to do this is one command, plus get the submodules run 
      `git clone --recursive -b pycmor git@gitlab.science.gc.ca:CanESM/ncconv.git`
- setup the anaconda environment (`ncconv/bin/pycmor/env-setup.sh`). Once off per account.
- activate the environment (`source activate CMOR`). Required for each new shell.
- create a working directory (`WRK_DIR`) and:
    - link in the pycmor utilities from "`ncconv/bin/pycmor/*`" to `WRK_DIR`
    - link in the cmor table directory into `WRK_DIR` (`ncconv/cmor_tools/cmip6-cmor-tables`)
    - link in the default user json file to `WRK_DIR` (`ncconv/tables/cccma_user_input.json`)
    - link in the experiment table to `WRK_DIR` (`ncconv/cmip6_experiments/cmip6_experiments.txt`)  
    - get the spreadsheet (by executing `ncconv/tables/backup_google_spreadsheet1.py`)
    - Edit the `callcp.sh` script, defining parameters as appropriate and execute.
    - Examine the `WRK_DIR/CMIP6` directory for output, and the log files for info & errors.
