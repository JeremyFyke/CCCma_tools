#!/bin/bash
#   After the nightly build conversion job, this script verifies that
#   conversion for the desired table actually completed properly, by 
#   making sure that the number variables identified in the cmor table 
#   had entries written into the var_hashes.json file.
#
# Clint Seinen 2019-03-12

tab=$1

# get number of variables in CMOR table
num_vars_in_CMOR_table=`grep -h 'variables inspected' pycmor-driver-log_*_${tab}.log | grep -o '[0-9]*'`

# count number of entries in the resulting var_hashes.json file
num_vars_in_hash_file=`grep "\-${tab}\-" var_hashes.json | wc -l`

echo "$num_vars_in_CMOR_table variables identified in $tab table"
echo "$num_vars_in_hash_file variables from $tab logs in var_hashes.json"

# check if conversion executed properly 
if [ "$num_vars_in_CMOR_table" -eq "$num_vars_in_hash_file" ]; then
    echo "${tab} conversion completed"
else
    echo "${tab} conversion appears to have been interrupted!"
    exit 1
fi
