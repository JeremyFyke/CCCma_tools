# CCCma NetCDF cmorization

## Purpose
This repository houses or points to all scripts, programs, and dependencies 
needed to convert raw model output from CanESM5 to the final, published form
including conversion to timeseries, unit conversion, and CMOR-ization.

## pycmor quick setup instructions

- clone this ncconv repository and checkout the pycmor branch
    - to do this is one command, plus get the submodules run 
      `git clone --recursive -b pycmor git@gitlab.science.gc.ca:CanESM/ncconv.git`
- If you have not before, then setup the anaconda environment (`ncconv/bin/pycmor/env-setup.sh`). Once off per account.
- activate the environment (`source activate CMOR`). Required for each new shell.
- execute the script: 

    ncconv/bin/pycmor/config-pycmor


This script will:

- create a working directory (`WRK_DIR`) and:
    - link in the pycmor utilities from "`ncconv/bin/pycmor/*`" to `WRK_DIR`
    - link in the CMOR table directory (`ncconv/cmor_tools/cmip6-cmor-tables/`)
    - link in the default user json file to `WRK_DIR` (`ncconv/tables/cccma_user_input.json`)
    - link in the experiment table to `WRK_DIR` (`ncconv/cmip6_experiments/cmip6_experiment.txt`)  

Finally, follow the instrcutions and:

    - modify your PATH to include the ncconv/bin and ncconv/bin/pycmor dirs
    - ensure the correct database is set to access saved files (e.g. export DATAPATH_DB=/space/hall2/sitestore/eccc/crd/ccrn/users/cpd103/rc3-pictrl/datapath_local.db)
    - Edit the `callcp.sh` script, defining parameters as appropriate and execute.
    - ensure cmor table directory is correctly set in callcp.sh (`ncconv/cmor_tools/cmip6-cmor-tables`)
    - Examine the `WRK_DIR/CMIP6` directory for output, and the log files for info & errors.
