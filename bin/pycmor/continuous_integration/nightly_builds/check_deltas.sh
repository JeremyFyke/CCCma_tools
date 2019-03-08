#!/bin/bash
#   The script check checks if, during the nightly-build conversion 
#   for the desired table, a frozen (okayed for publication) variable 
#   has been changed, and exits with a return code of 1 if so.
#
# Clint Seinen 2019-03-11

tab=$1

# define log files that will only exist if deltas occurred
frzn_hash_delta_file="pycmor_logs/${tab}/frozen_hash_delta.log"
hash_delta_file="pycmor_logs/${tab}/hash_delta.log"

# check for frozen deltas and cause failure if any are found
if [ -e "$frzn_hash_delta_file" ]; then
    # get vars for printing purposes
    updated_vars=`cat $frzn_hash_delta_file`

    # output warning
    printf "************* FROZEN HASH UPDATED! **************\n"
    printf "Updated frozen variables:\n"
    for var in $updated_vars; do
        printf "\t${var}\n"
    done

    exit 1
fi

# check for any deltas and output list, but don't cause failure
if [ -e "$hash_delta_file" ]; then
    # get vars for printing purposes
    updated_vars=`cat $hash_delta_file`

    # output list
    printf "UPDATED HASH LIST:\n"
    for var in $updated_vars; do 
        printf "\t${var}\n"
    done
else
    echo "No hashes updated!"
fi

