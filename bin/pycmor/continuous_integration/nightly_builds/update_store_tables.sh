#!/bin/bash
#   Update and store the variable tables in a 'variable_tables' directory 
#   in the specified location.
#
#   Clint Seinen 2019-03-14

# define target directories
tar_dir=$1

# navigate to table directory and update the variable tables
cd $NCCONV_DIR/tables
python get_ggle_ss.py

# store updated directory
[ ! -d "$tar_dir" ] && mkdir -p $tar_dir
cp -r variable_tables $tar_dir
cd -
