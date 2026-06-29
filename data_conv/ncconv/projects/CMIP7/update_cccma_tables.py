#!/usr/bin/env python
'''
Update CCCma tables when there's a data request update.

For CMIP7, this takes as input two json files produced by the DR API.
'''

import argparse
import json
import os
import shutil
from collections import OrderedDict, defaultdict

def set_region_case(region: str) -> str:
    '''
    Set region case as used in CMIP7 DR v1.2.2.3.
    Prior to v1.2.2.3, region was in upper case (e.g. "GLB" instead of "glb").
    '''
    if region in ['30S-90S']:
        pass
    else:
        region = region.lower()
    return region

def get_cccma_table_name(var_info: dict) -> str:
    '''
    Return name of CMIP7 CCCma table.
    CMIP7 CCCma tables are named by realm + frequency + region.
    Example: atmos_mon_glb
    '''
    realm = var_info['modeling_realm']
    if ' ' in realm:
        # If more than one realm, use the first one (primary realm)
        realm = realm.split()[0]
    frequency = var_info['frequency']
    region = var_info['region']
    region = set_region_case(region)
    return f'{realm}_{frequency}_{region}'

def is_implemented(cccma_var_info: dict) -> bool:
    '''
    Check attribute values in CCCma table variable entry to see if a variable
    has been implemented. Returning True if it has, otherwise return False.
    '''
    implemented = \
        isinstance(cccma_var_info['CCCma TS var name'], str) \
    and len(cccma_var_info['CCCma TS var name'].strip()) > 0 \
    and isinstance(cccma_var_info['CCCma diag file'], str) \
    and len(cccma_var_info['CCCma diag file'].strip()) > 0
    return implemented

def parse_args():
    ''' Parse command line arguments'''
    descrip = '''Update CCCma tables from Data Request'''
    parser = argparse.ArgumentParser(description=descrip)

    # Required arguments
    parser.add_argument('diagnostics', type=str,
                        help='diagnostic pipeline, examples: "CanDIAG", "CanPROC"')
    parser.add_argument('source_id', type=str,
                        help='model name, example: "CanESM5"')
    parser.add_argument('dreq_current', type=str,
                        help='json file with data request variables info for current CCCma tables')
    parser.add_argument('dreq_updated', type=str,
                        help='json file with data request variables info for updated CCCma tables')
    
    # Optional arguments:
    parser.add_argument('--cccma-tables', type=str,
                        help='comma-separated list of CCCma tables to produce, \
                            example: "ocean_mon_glb,atmos_mon_glb" \
                            (default: produce all of them)')
    parser.add_argument('--cmor-tables-dir', type=str,
                        help=f'directory with CMOR tables to check against')
    parser.add_argument('-cs', '--clean-slate', action='store_true', default=False,
                        help='overwrite any previous version of the new CCCma tables dir \
                            (ensures a clean slate for the updated tables)')
    
    return parser.parse_args()


if __name__ == '__main__':

    args = parse_args()
    diagnostics = args.diagnostics
    source_id = args.source_id
    path_cmor_tables = args.cmor_tables_dir
    
    use_cccma_tables = args.cccma_tables
    if use_cccma_tables:
        use_cccma_tables = use_cccma_tables.split(',')

    # For now write this only for CMIP7, but trying to make CMIP7-specific 
    # logic explicit in this script in case generalizing later.
    project = 'CMIP7'

    # Output filename for results of check_attrs
    check_attrs_outfile = '.cccma_table_check_attrs.json'

    path_cccma_tables_old = f'cccma-tables-{diagnostics}/{source_id}'
    if not os.path.exists(path_cccma_tables_old):
        raise ValueError(f'Path not found: {path_cccma_tables_old}')

    # Load files containing DR info
    with open(args.dreq_current, 'r') as f:
        dreq_current = json.load(f)
        print(f'Loaded {args.dreq_current}')
    with open(args.dreq_updated, 'r') as f:
        dreq_updated = json.load(f)
        print(f'Loaded {args.dreq_updated}')
    dreq_updated_version = dreq_updated["Header"]["dreq content version"]

    if project in ['CMIP7']:
        # Check that both input files (current and updated DR files) are keyed by uid
        # The uid attribute provides continuity across CMIP7 DR versions
        # Example uid: "19bebf2a-81b1-11e6-92de-ac72891c3257"
        for d in [dreq_current, dreq_updated]:
            # Should be sufficient to just check the first entry
            var_name, var_info = next(iter(d['Compound Name'].items()))
            if var_name != var_info['uid']:
                raise ValueError(f'DR variable info files should be keyed by uid, found: {var_name}')
    else:
        # If this script is ever adapted to other projects, they would need a dict key that
        # functions like uid (i.e., some string that serves as a unique identifier of variables).
        raise ValueError(f'Specify how tohandle DR info files for project {project}')
            
    # Initialize new tables from the updated DR, importing info from previous tables as we go.

    # Include these attributes defined by the data request (DR).
    # (If there's a reason to modify the DR attributes included in CCCma tables, whether adding
    # or removing attributes, changing this list is the place to do it.)
    include_dreq_attrs = []
    include_dreq_attrs.append('cmip7_compound_name')
    include_dreq_attrs.append('cmip6_compound_name')
    include_dreq_attrs.append('long_name')
    include_dreq_attrs.append('frequency')
    include_dreq_attrs.append('region')
    include_dreq_attrs.append('standard_name')
    include_dreq_attrs.append('units')
    include_dreq_attrs.append('dimensions')
    include_dreq_attrs.append('cell_measures')

    # Attribute renaming, if needed due to table_utils or other parts of ncconv already assuming these names.
    # Attributes that appear in CMOR tables should not be renamed!
    # (It will mess up the comparison with CMOR tables, below.)
    rename_attr = OrderedDict({
        # DR attribute name     CCCma table attribute name
        'cmip7_compound_name':  'CMIP7 Compound Name',
        'cmip6_compound_name':  'CMIP6 Compound Name',
    })

    # Default settings for CCCma-specific attributes
    cccma_var_defaults = OrderedDict({
        "CCCma TS var name": "",
        "CCCma diag file": "",
        "CCCma optional deck": "",
        "CCCma units": "",
        "CCCma hist file": "",
        "CCCma hist var names": "",
        "CCCma hist var frequency": "",
        "CCCma comment": ""
    })
    if diagnostics == 'CanPROC':
        cccma_var_defaults.pop("CCCma optional deck")

    new_cccma_tables = defaultdict(dict)
    for uid, var_info in dreq_updated['Compound Name'].items():

        # Initialize CCCma tables entry for a requested variable
        cccma_var_info = OrderedDict({
            "CMIP7 Compound Name": var_info['cmip7_compound_name'],
            "CMIP6 Compound Name": var_info['cmip6_compound_name'],
        })
        for attr in include_dreq_attrs:
            if attr in rename_attr:
                cccma_attr = rename_attr[attr]
            else:
                cccma_attr = attr
            cccma_var_info[cccma_attr] = var_info[attr]
            if attr == 'region' and dreq_updated_version == 'v1.2.2.2':
                # For initial version of CCCma tables based on DR v1.2.2.2 (Nov 2025), region was
                # made lowercase, so repeat this here in order to be able to reproduce the previous
                # results when v1.2.2.2 is the "updated" version.
                cccma_var_info[cccma_attr] = set_region_case(cccma_var_info[cccma_attr])
        cccma_var_info.update(cccma_var_defaults)
        # (defaults will be overidden below if the info is available from the previous CCCma tables)

        cccma_table_name = get_cccma_table_name(var_info)
        if use_cccma_tables:
            if cccma_table_name not in use_cccma_tables:
                continue

        # Find previous entry for this variable, if there is one
        if uid in dreq_current['Compound Name']:
            current_var_info = dreq_current['Compound Name'][uid]

            if get_cccma_table_name(current_var_info) != cccma_table_name:
                raise Exception(f'CCCma table name mismatch! uid = {uid}')

            # var_name should be the variable name used to key the "variable_entry" dict in CMOR tables
            # For CMIP7 CMOR tables this is the branded variable name
            var_name = current_var_info['branded_variable_name']

            cccma_table_filename = f'{project}-CCCma_{cccma_table_name}.json'

            cccma_table_filepath = os.path.join(path_cccma_tables_old, cccma_table_filename)
            with open(cccma_table_filepath, 'r') as f:
                cccma_table_old = json.load(f)
            if var_name in cccma_table_old:
                # If variable is in the previous table, keep all the CCCma-specific info
                current_cccma_var_info = cccma_table_old[var_name]
                for attr in cccma_var_defaults:
                    if attr in current_cccma_var_info:
                        cccma_var_info[attr] = current_cccma_var_info[attr]

        # Set var_name to the "variable_entry" key in the _updated_ CMOR tables
        # (i.e., the CMOR tables derived from the updated DR)
        # (it can differ between DR versions if the branding algorithm has been updated)
        var_name = var_info['branded_variable_name']
        if var_name in new_cccma_tables[cccma_table_name]:
            raise ValueError(f'{var_name} was already defined for CCCma table {cccma_table_name}')
        new_cccma_tables[cccma_table_name][var_name] = cccma_var_info



    if path_cmor_tables:
        # Check attributes against CMOR tables.
        # This check should succeed if the CMOR tables are derived from the updated DR.
        # It's a consistency check on the metadata in CMOR tables against the DR input to this script.
        # It's optional because CCCma tables can be written without doing this check.
        # However it's advisable because we wouldn't want to create CCCma tables that are inconsistent
        # with the same project's CMOR tables that are being used by ncconv.

        # Find out version of CMOR tables from the logfile
        logfile = os.path.join(path_cmor_tables, 'cmor_tables_version_log.json')
        if not os.path.exists(logfile):
            raise Exception(f'Missing logfile: {logfile}')
        with open(logfile, 'r') as f:
            d = json.load(f)
            cmor_tables_version = d['version']
            del d

        # Check consistency between CMOR tables (as indicated by their logfile) 
        # and DR (as indicated in the dreq_updated input file).
        # Example version string for CMIP7 CMOR tables: "DR-1.2.2.2-v1.0.1"
        if project in ['CMIP7']:
            cmor_tables_dreq_version = 'v' + cmor_tables_version.split('-')[1]
        else:
            raise ValueError(f'Specify CMOR tables verisoning for project {project}')
        if cmor_tables_dreq_version != dreq_updated_version:
            raise Exception(f'DR version mismatch:\
                            \n  CMOR tables: {cmor_tables_version} \
                            \n  DR: {dreq_updated_version}')

        if project in ['CMIP7']:
            # Get long_name overrides file so that long_name can be compared to CMOR tables
            # without throwing misleading errors.
            with open(f'cmor-tables/{project}_long_name_overrides.json', 'r') as f:
                long_name_overrides = json.load(f)['long_name_overrides']

        # Check attributes in each CCCma table
        for cccma_table_name, cccma_table in new_cccma_tables.items():

            # Get corresponding CMOR table
            cmor_table = None
            if project in ['CMIP7']:
                # Example filename: CMIP7-CCCma_ocean_day_glb.json
                realm, frequency, region = cccma_table_name.split('_')
                cmor_table_name = realm  # example: "ocean"
                filename_cmor_table = f'{project}_{cmor_table_name}.json'
            filepath_cmor_table = os.path.join(path_cmor_tables, filename_cmor_table)
            with open(filepath_cmor_table, 'r') as f:
                cmor_table_vars = json.load(f)['variable_entry']
                print(f'Loaded {filepath_cmor_table}')

            for var_name, cccma_var_info in cccma_table.items():
                cmip7_compound_name = cccma_var_info['CMIP7 Compound Name']
                cmor_var_info = cmor_table_vars[var_name]
                for attr in include_dreq_attrs:
                    # Check attribute value against CMOR table
                    if project in ['CMIP7']:
                        if attr in ['frequency', 'region']:
                            # These attributes aren't in the CMIP7 CMOR tables
                            # (because they're keyed by branded name).
                            continue
                        elif attr == 'dimensions':
                            # In CMIP7 CMOR tables dimensions is a list, so convert it to
                            # whitespace-delimited string for the comparison.
                            cmor_var_info[attr] = ' '.join(cmor_var_info[attr])
                        elif attr == 'long_name':
                            if cmip7_compound_name in long_name_overrides:
                                # Including this variable in the overrides file means that the long
                                # name in the CMOR tables will be overridden when CMORizing.
                                # So don't compare it to CMOR tables.
                                # This applies to very few variables (16 out of ~2000 in DR v1.2.2.3).
                                print(f'For {cmip7_compound_name} using {attr} override: ' +
                                      f'{long_name_overrides[cmip7_compound_name]}')
                                continue
                        elif attr in ['cell_measures']:
                            # cell_measures in the the CMIP7 CMOR tables, but should be ignored
                            # for all variables, in preference of the overrides file.
                            continue
                    if attr in rename_attr:
                        # If the attribute is renamed in the CCCma tables, assume it
                        # does not correspond to a CMOR tables attribute
                        continue
                    if cccma_var_info[attr] != cmor_var_info[attr]:
                        raise ValueError(
                            f'CMOR tables attribute mismatch for {var_name} in {cccma_table_name}' + 
                            f' ({cmip7_compound_name}):' +
                            'f\n   CMOR table: {attr} = {cmor_var_info[attr]}' +
                            'f\n  CCCma table: {attr} = {cccma_var_info[attr]}')

    # Write new tables to output dir
    # path_cccma_tables_new = f'cccma-tables-{diagnostics}/{source_id}_{cmor_tables_version}'
    path_cccma_tables_new = f'cccma-tables-{diagnostics}/{source_id}_{dreq_updated_version}'
    assert path_cccma_tables_new != path_cccma_tables_old
    assert os.path.normpath(path_cccma_tables_new) != os.path.normpath(path_cccma_tables_old)
    if os.path.exists(path_cccma_tables_new):
        if args.clean_slate:
            shutil.rmtree(path_cccma_tables_new)
            os.makedirs(path_cccma_tables_new)
    else:
        os.makedirs(path_cccma_tables_new)
    for cccma_table_name in sorted(new_cccma_tables):
        cccma_table_new = OrderedDict()
        for var_name, cccma_var_info in sorted(new_cccma_tables[cccma_table_name].items()):
            cccma_table_new[var_name] = cccma_var_info
        outfile = os.path.join(path_cccma_tables_new, f'{project}-CCCma_{cccma_table_name}.json')
        with open(outfile, 'w') as f:
            json.dump(cccma_table_new, f, indent=2)
            print(f'Wrote {outfile} for {len(cccma_table_new)} variables')

    # Write simple text file listing which variables have been implemented in the CCCma tables.
    var_list = []
    for cccma_table_name in new_cccma_tables:
        for cccma_var_info in new_cccma_tables[cccma_table_name].values():
            if is_implemented(cccma_var_info):
                var_list.append(cccma_var_info['CMIP7 Compound Name'])
    var_list = sorted(var_list, key=str.lower)
    outfile = f'implemented_{diagnostics}_{source_id}.txt'
    with open(outfile, 'w') as f:
        f.write('\n'.join(var_list))
        print(f'Wrote {outfile} listing {len(var_list)} implemented DR variables in CCCma tables')
