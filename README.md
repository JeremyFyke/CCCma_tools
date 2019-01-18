# CCCma NetCDF cmorization

## Purpose
This repository houses or points to all scripts, programs, and dependencies 
needed to convert raw model output from CanESM5 to the final, published form
including conversion to timeseries, unit conversion, and CMOR-ization.

## pycmor quick setup instructions

1. clone this ncconv repository and checkout the pycmor branch:

        git clone --recursive -b pycmor git@gitlab.science.gc.ca:CanESM/ncconv.git

2. activate the environment (Required for each new shell. Install as below on your first time):

        source activate CMOR

3. Change into the ncconv repo

        cd ncconv

4. Configure a working directory by executing the script: 

        bin/pycmor/config-pycmor

5. Finally, follow the instructions to:
  - modify your PATH to include the ncconv/bin and ncconv/bin/pycmor dirs
    - this can be done by sourcing the `path_export.sh` file that gets placed in working 
      directory after you call the `config-pycmor` script.
  - Edit the `callcp.sh` script, defining parameters as appropriate and execute.
  - ensure cmor table directory is correctly set in callcp.sh (`ncconv/cmor_tools/cmip6-cmor-tables`)
  - ensure the correct database is set in callcp.sh 
  - Then you can execute ./callcp.sh
  - Examine the `WRK_DIR/CMIP6` directory for output, and the log files for info & errors.


## Installing the CMOR Anaconda environment

- If you have not before, then setup the anaconda environment:

        ncconv/bin/pycmor/env-setup.sh
    
- This is once off per account.

## The config-pycmor script

This script will:

- create a new working directory (`wrk[09][0-9]`) and:
  - link in the CMOR table directory (`ncconv/cmor_tools/cmip6-cmor-tables/`)
  - link in the default user json file to `WRK_DIR` (`ncconv/tables/cccma_user_input.json`)
  - clones in the latest experiment table to `WRK_DIR` (`ncconv/cmip6_experiments/cmip6_experiment.txt`) 
  - log what commit hash for `ncconv` was used when the `config-pycmor` was ran
  - creates `path_export.sh` file, which can be sourced to include `ncconv/bin` and `ncconv/bin/pycmor` dirs
    in your `$PATH` var.
