#!/usr/bin/env python


import argparse
import json
import os
import shutil
from collections import OrderedDict, defaultdict

from update_cccma_tables import is_implemented

def parse_args():
    ''' Parse command line arguments'''
    descrip = '''Count implemented variables and output a text file listing them'''
    parser = argparse.ArgumentParser(description=descrip)

    # Required arguments
    parser.add_argument('tables_dir', type=str,
                        help='directory containing CCCma tables json files')
    parser.add_argument('outfile', type=str,
                        help='output file name (txt)')
    
    return parser.parse_args()

if __name__ == '__main__':

    args = parse_args()
    args = parse_args()
    tables_dir = args.tables_dir
    outfile = args.outfile

    ld = os.listdir(tables_dir)
    var_list = []
    for filename in sorted(ld):
        with open(os.path.join(tables_dir, filename), 'r') as f:
            cccma_vars = json.load(f)
        for var_name, cccma_var_info in cccma_vars.items():
            if is_implemented(cccma_var_info):
                var_list.append(cccma_var_info['CMIP7 Compound Name'])
    var_list = sorted(var_list, key=str.lower)
    with open(outfile, 'w') as f:
        f.write('\n'.join(var_list))
        print(f'Wrote {outfile} listing {len(var_list)} implemented DR variables for CCCma tables in {tables_dir}')
