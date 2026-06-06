#!/bin/bash
# Run this script in the ncconv local working dir to set up a runpath database with input files for ncconv


# RUNPATH_ROOT=/space/hall5/sitestore/eccc/crd/ccrn/users/rja001/data/nic_test_data/copied_15Oct2025
RUNPATH_ROOT=/fs/site8/eccc/crd/cccma/users/rrd001/canesm_runs/v51-cc-fc-lv2/data

# DB_FILE=datapath_local.db
# diagnostics='CanPROC'
diagnostics='CanDIAG'
DB_FILE="datapath_local_${diagnostics}.db"


if [ -e "$RUNPATH_ROOT/$DB_FILE" ]; then
    # Use database from the run's output dir
    export DATAPATH_DB=$RUNPATH_ROOT/$DB_FILE
else
    # Use database in the current working dir (will be created if necessary)
    export DATAPATH_DB=$PWD/$DB_FILE
    # Note, using DATAPATH_DB=./$DB_FILE doesn't work, 'fdb create' requires the full path
fi
if [ ! -e "$DATAPATH_DB" ]; then
    # If the database doesn't already exist, create it
    echo "Creating "$DATAPATH_DB" for "$RUNPATH_ROOT
    export RUNPATH_ROOT
    fdb create
    if [ "$?" -ne 0 ]; then  # check exit status for fdb create
        echo "Failed to create "$DATAPATH_DB
        exit
    else
        echo "Created "$DATAPATH_DB
    fi
else
    echo "File exists: "$DATAPATH_DB
fi
echo "Using "$DATAPATH_DB" for input files in "$RUNPATH_ROOT
