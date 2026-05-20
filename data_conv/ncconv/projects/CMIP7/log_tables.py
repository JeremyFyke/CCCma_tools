#!/usr/bin/env python
'''
Make logfile of table chksums. For CMOR and/or CCCma tables.
Use to quickly make a logfile of hashes that can be compared with those of incoming changes.

Unlike in get_cmor_tables.py, this script only knows about the files in the dir, so the
produced logfile doesn't give info about the source repo for the tables (project, tag, etc).
It also doesn't care if the tables are CMOR tables or CCCma tables.
'''

import argparse
import json
import os
import sys

from get_cmor_tables import file_chksums, LOG_FILENAME

def parse_args():
    ''' Parse command line arguments'''
    descrip = '''Write version logfile for CMOR or CCCma tables'''
    parser = argparse.ArgumentParser(description=descrip)

    # Required arguments
    parser.add_argument('tables_dir', type=str,
                        help="directory containing tables to log")
    parser.add_argument('outfile', type=str,
                        help='output file name (json)')
    
    # Optional arguments
    parser.add_argument('-c', '--clobber', action='store_true', default=False,
                        help='if output file exists, overwrite it')

    return parser.parse_args()

if __name__ == '__main__':

    args = parse_args()
    tables_dir = args.tables_dir
    outfile = args.outfile

    if os.path.exists(outfile):
        if not args.clobber:
            print(f'Not overwriting existing file: {outfile}')
            sys.exit()

    # Compute table chksums
    chksums = file_chksums(tables_dir, skip=[LOG_FILENAME])

    # Write log file
    out = {
        'chksums': chksums
    }
    with open(outfile, 'w') as f:
        json.dump(out, f, indent=4)
        print(f'Wrote tables version log: {outfile}')
