#!/usr/bin/env python
'''
Set validation info in CCCma tables.
Optionally set version string.
'''

import argparse
import csv
import json
import os
import sys

from collections import OrderedDict
from update_cccma_tables import is_implemented, set_region_case

# Known status values from the validation system:
ALLOWED_STATUSES = {'rejected', 'under investigation', 'unexamined', 'approved'}
# Add the "no validation" status to account for DR variables that are have never
# been produced by the model (hence never enter the validation system and have no
# entry in its database).
ALLOWED_STATUSES.add('no validation')



def parse_args():
    ''' Parse command line arguments'''
    descrip = '''Update CCCma tables with variable approval statuses from A4D validation app database.
Optionally, initialize the version string (e.g. "v20190429")'''
    parser = argparse.ArgumentParser(description=descrip, formatter_class=argparse.RawDescriptionHelpFormatter)

    # Required arguments
    parser.add_argument('tables_dir', type=str,
                        help='directory containing CCCma tables json files')
    parser.add_argument('validation_file', type=str,
                        help='file containing information from the validation database')


    def parse_input_list(input_str: str, sep=',') -> list:
        '''Create list of input args separated by separator "sep" (str)'''
        input_args = input_str.split(sep)
        # Guard against leading, trailing, or repeated instances of the separator
        input_args = [s for s in input_args if s not in ['']]
        return input_args

    # Optional arguments
    parser.add_argument('-c', '--clobber', action='store_true', default=False,
                        help='overwrite any existing files')
    parser.add_argument('--set-version', type=str,
                        help=f'set version string, example: --set-version v20190429')
    parser.add_argument('--uid_file', type=str,
                        help='json file mapping CMIP7 DR uid strings to compound names')
    default = '.validation'
    parser.add_argument('--outdir', type=str, default=default,
                        help=f'output top-level directory, default: {default}')
    parser.add_argument('--filter_tables', type=parse_input_list,
                        help='string filtering of table names (comma-separated list, OR condition), examples:' \
                        ' "atmos_mon_glb", "mon,day"')
    parser.add_argument('--set-region-case', action='store_true', default=False,
                        help='fix upper-case regions in output list of variable names')
    
    return parser.parse_args()

if __name__ == '__main__':

    args = parse_args()
    args = parse_args()
    tables_dir = args.tables_dir
    output_base_dir = args.outdir
    set_version = args.set_version
    if set_version:
        version_str = set_version
        set_version = True
        assert isinstance(version_str, str)
        assert len(version_str) == 9
        assert version_str.startswith('v')

    # Get validation info from the file
    validation_file = args.validation_file

    validations = {}
    if validation_file.endswith('.csv'):
        with open(validation_file) as f:
            reader = csv.reader(f)
            for k,row in enumerate(reader):
                if k == 0:
                    header = row
                    assert header == ['uid', 'cmip7_compound_name', 'aggregate_status'], \
                        f'How are varaibles identified in the validation file? Found these headers in csv file: {header}'
                else:
                    uid, var_name, status = row
                    validations[var_name] = {
                        'uid': uid,
                        'cmip7_compound_name': var_name,
                        'status': status,
                    }
    else:
        raise ValueError(f'Unknown validation file type: {validation_file}')
    
    if args.uid_file:
        # Sanity check on consistency of UID between DR and validation file
        with open(args.uid_file) as f:
            vars = json.load(f)['Compound Name']
        # Ensure vars dict is keyed by cmip7 compound name
        vars = {var_info['cmip7_compound_name']: var_info for var_info in vars.values()}
        # Check UID agrees between DR and validations file
        for var_name in validations:
            var_info = vars[var_name] # this dict has info on the variable from the DR
            if validations[var_name]['uid'] != var_info['uid']:
                raise Exception(f'Inconsistent UID between validation file and DR for {var_name}')


    # Get list of all possible variable status results
    validation_statuses = set([val_info['status'] for val_info in validations.values()])
    if not validation_statuses.issubset(ALLOWED_STATUSES):
        raise Exception(f'Found unrecognized validation statuses: {validation_statuses.difference(ALLOWED_STATUSES)}\
                        \nAllowed statuses are: {ALLOWED_STATUSES}')

    # Loop over CCCma tables
    if not os.path.exists(tables_dir):
        raise ValueError(f'Dir does not exist: {tables_dir}')

    diags, source_id = tables_dir.split(os.path.sep)[-2:]
    assert diags.startswith('cccma-tables-')
    output_dir = os.path.join(output_base_dir, diags, source_id)

    table_list = os.listdir(tables_dir)
    table_list = [filename for filename in table_list if filename.endswith('.json')]
    table_list = [filename for filename in table_list if 
                  filename.startswith('CMIP7-CCCma') and filename.count('CMIP7-CCCma') == 1]
    if args.filter_tables:
        table_list = [filename for filename in table_list if any([s in filename for s in args.filter_tables])]

    var_list = []
    validated_but_not_implemented = set()
    implemented_but_not_validated = set()
    status_count = {status: 0 for status in ALLOWED_STATUSES}
    for filename in sorted(table_list):
        with open(os.path.join(tables_dir, filename), 'r') as f:
            cccma_vars = json.load(f)
        cccma_table = OrderedDict()
        var_names = sorted(cccma_vars.keys())
        # Note: this sorting of variable names should remain consistent with how they're sorted in update_cccma_tables.py,
        # so that git diffs of old/new CCCma tables don't show diffs that are just due to the list of variables in the file
        # being re-ordered.
        for var_name in var_names:
            cccma_var_info = cccma_vars[var_name]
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

           # Extract short variable name and branding suffix from compound name
            realm, variable_id, branding_suffix, frequency, region = cmip7_compound_name.split('.')
            assert frequency == cccma_var_info['frequency']
            assert region == cccma_var_info['region']
            assert var_name == f'{variable_id}_{branding_suffix}'
 
            # Initialize dict containing info about the variable that will be included in its
            # validation table entry
            # var_info = OrderedDict({attr: cccma_var_info[attr] for attr in include_attrs})
            cccma_table[var_name] = cccma_var_info

            # Get info from the validation database
            if cmip7_compound_name in validations:
                # There is a validation result for the variable
                status = validations[cmip7_compound_name]['status']
                if not is_implemented(cccma_var_info):
                    # If it's been validated, it must have been implemented. So this might indicate errors.
                    # (Or, it might be fine if the CCCma tables used here are not up to date with latest 
                    # implementations.)
                    validated_but_not_implemented.add(cmip7_compound_name)

                    if status == 'approved':
                        # This is suspicious. A non-implemented variable might have been removed from the
                        # CCCma tables because an error was discovered. If so, it should not have "approved"
                        # status. 
                        # raise Exception(f'Variable is approved but not implemented: {var_name}')
                        status = 'no validation'
                        print(f'WARNING: variable is approved but not implemented: {var_name}')

            else:
                # There is no validation result for the variable
                status = 'no validation'
                if is_implemented(cccma_var_info):
                    # There are a few reasons why an implemented variable might not have made it to the
                    # validation system. So this might be expected, but warn user about it.
                    implemented_but_not_validated.add(cmip7_compound_name)

            cccma_var_info.update({
                'CCCma validation status': status,
            })

            status_count[status] += 1

            if set_version:
                cccma_var_info.update({
                    'CCCma version': version_str
                })

        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        outfile = os.path.join(output_dir, filename)
        if os.path.exists(outfile) and not args.clobber:
            print(f'File already exists: {outfile}  (invoke with -c to overwrite)')
            continue
        with open(outfile, 'w') as f:
            json.dump(cccma_table, f, indent=2)
            print(f'Wrote {outfile}')

    # Warn user about possibly dodgy cases
    n = len(validated_but_not_implemented)
    if n > 0:
        print(f'\nFound {n} variables that have a validation status but are not implemented in these CCCma tables:')
        for var_name in sorted(validated_but_not_implemented):
            print(var_name)
    n = len(implemented_but_not_validated)
    if n > 0:
        print(f'\nFound {n} variables that were implemented in CCCma tables but have no validation status')
        filename = 'implemented_but_not_validated.txt'
        with open(filename, 'w') as f:
            f.write('\n'.join(sorted(implemented_but_not_validated)))
            print(f'Wrote list to {filename}')

    # Show user count of variables by status
    order = ['approved', 'rejected', 'under investigation', 'unexamined', 'no validation']
    assert set(order) == ALLOWED_STATUSES
    n = sum(status_count.values())
    print(f'\nVariable count by validation status (total {n} DR variables):')
    m = max([len(s) for s in order])
    fmt = f'%{m}s'
    for status in order:
        s = f'  {fmt % status}: {status_count[status]}'
        if status == 'no validation':
            s += ' (no entry in validation system)'
        print(s)

