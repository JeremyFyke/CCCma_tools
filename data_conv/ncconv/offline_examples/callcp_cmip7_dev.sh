#!/bin/bash

# This is a simple shell script which calls the pycmor interface with some basic options.
# For more options and info see python pycmor.py -h
#
# NCS 12/2018

###############################################################################
# Boring setup steps (user should not need to change)

# make sure path_export.sh has been sourced
bail(){
    echo " *** ERROR *** $1"
    exit 1
}
[ -z "$NCCONV_DIR" ] && bail 'variable NCCONV_DIR not set.. be sure to source path_export.sh'
which pycmor.py > /dev/null 2>&1 || bail 'pycmor.py not on your $PATH variable... source path_export.sh and try again'

unset RUNPATH_ROOT  # not needed if DATAPATH_DB is already defined
unset DATAPATH_DB   # ensure this is resent below

outpath='output'                                # output location of netcdf files produced by CMOR
nemo_mesh_mask='nemo_mesh_mask_rc3.nc'          # define the mask file used (only necessary for runs without a 'time-series-like' mask file saved)

###############################################################################
# Interesting setup steps (user needs to change at least some of these settings)

# Specify the diagnostic pipeline that was used to produce the input data files that ncconv will look for.
# E.g. if the model run being converted used the CanDIAG pipeline for its diagnostics, set diagnostics='CanDIAG'.
# This affects how ncconv finds input files (their filenames) and some internal processing (expected format/structure of files).
diagnostics='CanDIAG'
# diagnostics='CanPROC'

# Specify the project whose CMORization standards are being applied.
# This encapsulates the definitions of output variables as well as CV (controlled vocabulary) content specifying experiment names, model names, etc.
project='CMIP6'
# project='CMIP7'

# Below, specify:
#  runid: the target runid to convert
#  exptable: where to find the run-specific metadata that describes the run (experiment name, model name, etc)
#  chunk: time chunk to be converted
#  DATAPATH_DB: runpath database with the input data files

if [ $diagnostics == 'CanPROC' ]; then

    runid='test-run'
    chunk='100101_100112'
    exptable=experiments.json

    # export DATAPATH_DB=/fs/homeu2/eccc/crd/ords/ccrn/rna001/DEVELOPMENT/i68/online/database.db
    # export DATAPATH_DB=/home/rja001/code/netcdf_conversion/ncconv_new_cmor_diag/netcdfconv/datapath_local.db

    export DATAPATH_DB=$PWD/datapath_local_CanPROC.db


elif [ $diagnostics == 'CanDIAG' ]; then

    runid='v51-cc-fc-lv2'
    chunk='600001_600012'

    exptable=experiments.json

    export DATAPATH_DB=$PWD/datapath_local_CanDIAG.db

fi

if [ ! -f $DATAPATH_DB ]; then
    # A missing database doesn't necessarily cause pycmor to fail (perhaps it should?).
    # Ensure here the specified database actually exists, and bail if it doesn't.
    echo Not found: $DATAPATH_DB
    exit
fi

version="${diagnostics}_v01"

echo "Converting $project using $diagnostics output"
if [ $project == 'CMIP7' ]; then

    tables='atmos_mon_glb'

    cmor_vars='pr_tavg-u-hxy-u'
    # cmor_vars='tas_tavg-h2m-hxy-u'
    # cmor_vars='hurs_tavg-h2m-hxy-u'
    # cmor_vars='uas_tavg-h10m-hxy-u'

    cmor_table='atmos'
    frequency='mon'
    region='glb'
    tables=${cmor_table}_${frequency}_${region}

    # loop over each CMOR table and call pycmor
    for table in $tables; do
        echo "==> Running CMOR table: $table"
        pycmor.py -L \
            -r "$runid" \
            -k "$chunk" \
            --diagnostics "$diagnostics" \
            -m "$nemo_mesh_mask" \
            -p "$project" \
            --exptable "$exptable" \
            -t "$table" \
            -c "$cmor_vars" \
            -o "$outpath" \
            -v "$version" \
        || bail "pycmor.py failed for table $table"
    done
            # --frequency "$frequency" \
            # --region "$region" \


elif [ $project == 'CMIP6' ]; then

    cmor_vars='pr'
    # cmor_vars='tas'
    tables='Amon'

    # loop over each CMOR table and call pycmor
    for table in $tables; do
        echo "==> Running CMOR table: $table"
        pycmor.py -L \
            -r "$runid" \
            -m "$nemo_mesh_mask" \
            -t "$table" \
            -p "$project" \
            -k "$chunk" \
            -o "$outpath" \
            -v "$version" \
            -c "$cmor_vars" \
            --exptable "$exptable" \
            --diagnostics "$diagnostics" \
        || bail "pycmor.py failed for table $table"
    done

fi


