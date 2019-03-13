#!/bin/bash
#   Store the working directory, sans the input directory, in
#   a 'work_dir' in the specified location.
#   
#   Clint Seinen 2019-03-14

# define target directories
tar_dir=$1

# create directory
[ ! -d "${tar_dir}" ] && mkdir -p $tar_dir
store_dir=${tar_dir}/work_dir
mkdir $store_dir

# copy files
files=`ls | grep -v '\<input\>' | grep -v 'pycmor_nightly_build'`
for f in $files; do
    cp -rL $f ${store_dir}/
done
# Note: had to hard code in the exclusion of the linked output dir
#       'pycmor_nightly_builds' to avoid copy problems and useless
#       duplication. This is suboptimal, a better method could 
#       developed that makes it ignore the output directory.
