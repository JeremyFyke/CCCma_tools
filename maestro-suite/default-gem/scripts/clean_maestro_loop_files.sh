#!/bin/bash
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# Clean temporary loop files for the housing loop container, within maestro
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
#   Note:
#       - if our machines can't see the same file system, we'll need to
#           rethink this
if (( MAESTRO_CLEAN_TMPDIRS == 1 )) && (( loop_index > MAESTRO_TMPDIRS_CLEANUP_LAG )); then
    # find files
    chunk_to_delete=$(( loop_index - MAESTRO_TMPDIRS_CLEANUP_LAG ))
    dirs_to_delete=$( find ${SEQ_WORKBASE}${SEQ_CONTAINER} \( -type d -o \( -type l -xtype d \) \) -name "*+${chunk_to_delete}*" )
    cd $SEQ_EXP_HOME
    [[ -z $dirs_to_delete ]] || rm -rf $dirs_to_delete
fi

if (( MAESTRO_CLEAN_LISTINGS == 1 )) && (( loop_index > MAESTRO_LISTINGS_CLEANUP_LAG )); then
    # find listings files
    chunk_to_delete=$(( loop_index - MAESTRO_LISTINGS_CLEANUP_LAG ))
    SEQ_LISTINGSBASE="${SEQ_WORKBASE%/work/*}/listings"

    # Get job specific listings
    job_listings_to_delete=$( find ${SEQ_LISTINGSBASE}${SEQ_CONTAINER} -type f -name "*+${chunk_to_delete}*.*" )

    # Get loop listings file
    loop_name=$(basename $SEQ_CONTAINER)
    loop_container=$(dirname $SEQ_CONTAINER)
    loop_listings_to_delete=$( find ${SEQ_LISTINGSBASE}${loop_container} -type f -name "${loop_name}*+${chunk_to_delete}*.*" )

    [[ -z $job_listings_to_delete ]]  || rm -f $job_listings_to_delete
    [[ -z $loop_listings_to_delete ]] || rm -f $loop_listings_to_delete
fi
