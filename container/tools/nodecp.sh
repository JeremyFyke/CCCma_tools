#!/bin/bash
# Copy files from node storage to network storage

mkdir -p ${OUTPUT_DIR}
cp -rfp ${SLURM_TMPDIR}/* ${OUTPUT_DIR}
