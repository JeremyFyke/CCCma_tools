#!/usr/bin/env python
'''
Make logfile of CMOR table chksums.
Use to quickly make a logfile of hashes that can be compared with those of incoming changes.

Unlike in get_cmor_tables.py, this script only knows about the files in the dir, so the
produced logfile doesn't give info about the source repo for the tables (project, tag, etc).
'''

import argparse
import json
import os
import sys

from get_cmor_tables import file_chksums, LOG_FILENAME

def parse_args():
    ''' Parse command line arguments'''
    descrip = '''Write CMOR table version logfile'''
    parser = argparse.ArgumentParser(description=descrip)

    # Required arguments
    parser.add_argument('cmor_tables_dir', type=str,
                        help="directory containing CMOR tables to log")
    parser.add_argument('outfile', type=str,
                        help='output file name (json)')
    
    # Optional arguments
    parser.add_argument('-c', '--clobber', action='store_true', default=False,
                        help='if output file exists, overwrite it')

    return parser.parse_args()

if __name__ == '__main__':

    args = parse_args()
    cmor_tables_dir = args.cmor_tables_dir
    outfile = args.outfile

    if os.path.exists(outfile):
        if not args.clobber:
            print(f'Not overwriting existing file: {outfile}')
            sys.exit()

    # Compute CMOR table chksums
    chksums = file_chksums(cmor_tables_dir, skip=[LOG_FILENAME])

    # Write log file
    out = {
        'chksums': chksums
    }
    with open(outfile, 'w') as f:
        json.dump(out, f, indent=4)
        print(f'Wrote CMOR tables version log: {outfile}')
