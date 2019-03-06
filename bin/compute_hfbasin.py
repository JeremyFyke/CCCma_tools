#!/usr/bin/env python
'''
The heat transports in each basin are calculated online, but need to be processed and combined
'''

import argparse
import subprocess
import xarray as xr
import numpy as np

invars = ['sohtatl','sophtadv','sophtldf']

def get_options():
    description = ''
    parser = argparse.ArgumentParser(description=
            "Expand 15 strait files to 16 and reorder")

    parser.add_argument('pfx', help='Filename prefix', type = str)
    for var in invars:
        parser.add_argument(var,  type = str)
    parser.add_argument('out', help='Name of the output file', type = str)

    return parser.parse_args()

if __name__ == "__main__":
    args = get_options()
    # Access all three of the heat transport components
    for var in invars:
        access_cmd = 'access {inp} {pfx}_{inp}.nc'.format(inp = var, pfx = args.pfx)
        subprocess.call(access_cmd,shell=True)

