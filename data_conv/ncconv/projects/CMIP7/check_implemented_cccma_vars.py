#!/usr/bin/env python


import argparse
import json
import os

from update_cccma_tables import is_implemented, set_region_case

def parse_args():
    ''' Parse command line arguments'''
    descrip = '''Count implemented variables and output a text file listing them.'''
    descrip += '''\nExample:'''
    descrip += '''\n  ./check_implemented_cccma_vars.py cccma-tables-CanDIAG/CanESM5-1 vars.txt'''
    parser = argparse.ArgumentParser(description=descrip, formatter_class=argparse.RawDescriptionHelpFormatter)

    # Required arguments
    parser.add_argument('tables_dir', type=str,
                        help='directory containing CCCma tables json files')
    parser.add_argument('outfile', type=str,
                        help='output file name (.txt)')

    # Optional arguments
    parser.add_argument('--set-region-case', action='store_true', default=False,
                        help='fix upper-case regions in output list of variable names')
    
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
        # _, realm, frequency, region = filename.strip('.json').split('_')
        for var_name, cccma_var_info in cccma_vars.items():
            cmip7_compound_name = cccma_var_info['CMIP7 Compound Name']
            if args.set_region_case:
                # If altering the region case in the outupt list, reconstruct the compound name.
                # The CMIP7 compound name as given in the CCCma table file is ignored, except 
                # to get the realm if needed.
                frequency = cccma_var_info['frequency']
                region = set_region_case(cccma_var_info['region'])
                root_name, branding_suffix = var_name.split('_')
                if 'modeling_realm' not in cccma_var_info:
                    realm = cccma_var_info['CMIP7 Compound Name'].split('.')[0]
                else:
                    realm = cccma_var_info['modeling_realm']
                cmip7_compound_name = f'{realm}.{root_name}.{branding_suffix}.{frequency}.{region}'
            if is_implemented(cccma_var_info):
                var_list.append(cmip7_compound_name)
    var_list = sorted(var_list, key=str.lower)
    with open(outfile, 'w') as f:
        f.write('\n'.join(var_list))
        print(f'Wrote {outfile} listing {len(var_list)} implemented DR variables for CCCma tables in {tables_dir}')
