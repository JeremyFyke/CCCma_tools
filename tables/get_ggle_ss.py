#!/usr/bin/python/
'''
Back up google spreadsheet. Requires that the sheet is viewable to the world.
Can run this at the bash prompt like so:
    python get_ggle_ss.py 
Also output spreadsheet content to json files. 

Last Updated: 2019-01-07 Clint Seinen
'''

import os
import urllib
import datetime
import openpyxl as xp
import json

#---------------------
# Set Paths and Links
#---------------------
# pertinent paths
backup_dir      = '.'                                           # Directory in which to save the backup spreadsheet.
variable_dir    = os.path.join(backup_dir, 'variable_tables')   # Directory in which to put the variable json files.

# pertinent URLS
url_google_drive = 'https://drive.google.com/drive/u/1/folders/1UPZoy0oSWz3ZQPiH5twI1T5mWAzvpWNs' # drive dir containing spreadsheets

# list of spreadsheets to download 
#   notes:  - a list is used incase we wish to download "override sheets". The first entry in the list, l_gs, should be the 
#           primary spreadsheet, any after should be the override sheets.
#           - if file name is provided, then we check that it matches the filename found in the google drive link
# -- Main spreadsheet
l_gs = []
d = {
    'url_google_sheet'  : 'https://docs.google.com/spreadsheets/d/17PRU53FCW8R_Rfcx1MtMuAvBHUavJQRIuOR7T4jkdZs',
    'url_google_drive'  : url_google_drive,
    'filename'          : 'output_variables_piControl_historical_priority123_dreq01.00.27_18Dec2018.xlsx',
}
l_gs += [d]
# -- CANOE override sheet
#d = {
#    'url_google_sheet'  : 'https://docs.google.com/spreadsheets/d/1fQ4svFPYBkjMvQrRxKqhuyNYLrGIW8AX6CqXEohYHuk',
#    'url_google_drive'  : url_google_drive,
#    'filename'          : 'output_variables_piControl_historical_priority123_dreq01.00.27_19Dec2018_CANOE.xlsx',
#}
#l_gs += [d]

#----------
# Set Flags
#----------
delete_ss               = True
export_sheet_as_json    = True
add_json_metadata       = True
use_dreqPy              = not True	# 18dec.18, JA: don't turn this on, but I'm leaving the option here in case we want to incorporate this later
json_column_sort        = True

if json_column_sort:
    # Show the parameters (columns) in the json file ordered in the same way as columns in the spreadsheet. 
    # For json_column_sort=False the parameters (columns) will show up in case-sensitive alphabetical order.
    from collections import OrderedDict as odict
    def make_odict(d, l):
        '''Create an ordered dict (odict) by adding keys of dict d in the order given by list l.'''
        d1 = odict()
        for p in l: d1.update({p: d[p]})
        return d1

##################
# Download sheets
l_filepath = []
for dg in l_gs:
    url_google_sheet = dg['url_google_sheet']
    url_google_drive = dg['url_google_drive']

    # Get name of file to back up. 
    urlname     = url_google_drive
    url         = urllib.urlopen(urlname)
    w           = url.read()  
    sheet_hash  = url_google_sheet.split('/')[-1]
    l           = w.split(sheet_hash)
    assert len(l) == 2
    l = l[1].split('google-apps.spreadsheet')
    l = l[0].split('\\x22')
    l = [s for s in l if s.startswith('output_variables') and 'dreq' in s]
    assert len(l) == 1
    l_filename = l

    ext = 'xlsx'
    if 'filename' in dg:
        # Check that we got the expected filename.  
        filename0 = '_'.join(l_filename) + '.' + ext
        assert filename0 == dg['filename']

    # Add date & time of backup to the filename.
    time_fmt    = '%d%b%Y_%Hh%Mm%SsUTC'    # use h,m,s characters to indicate hours, min, seconds because using ':' can cause problems when manipulating the filename later
    s_date      = datetime.datetime.utcnow().strftime(time_fmt)
    l_filename += ['_BACKUP']
    l_filename += [s_date]
    filename    = '_'.join(l_filename) + '.' + ext

    # Export the google spreadsheet as an xlsx file.
    urlname     = os.path.join(url_google_sheet, 'export?exportFormat=' + ext)
    filepath    = os.path.join(backup_dir, filename)
    if not os.path.isdir(backup_dir): 
        os.makedirs(backup_dir)
        os.chmod(backup_dir, 0755)  
    urllib.urlretrieve(urlname, filepath)
    print 'Wrote backup file: ' + filepath

    # Make the backup file read-only to prevent accidental modification. 
    os.chmod(filepath, 0444)
    l_filepath.append(filepath)

#############################
# Export sheets to json files
if export_sheet_as_json:
    d_gs = {}
    # d_gs is a dict keyed by MIP table names, to store the spreadsheet contents.
    # Allowing multiple input files (in l_filepath) allows that more than one spreadsheet file might contain the contents.
    # If a subsequent input file has the same variables in the same miptable as a previous one, this will overwrite the
    # contents in d_gs from the previous file. 
    # In organizing the variables this way, we assume that the tuple (MIP table, CMOR variable name) uniquely identifies variables.
    # Check that this assumption holds in the current version of the data request:
    tvl = ('mipTable', 'label')	# ver. 01.00.27: this uniquely identifies the items

    if use_dreqPy:
        '''
        This assumes the data request python software (dreqPy) is loaded as module dq. 
        '''
        assert q.checkUnique('CMORvar', tvl, dq), 'attributes in tuple tvl do not uniquely identify CMORvar items (data request version: ' + dreqPy_version + ')'
        # Get list of all allowable CMOR variable names. These are the short names (e.g. "tas", "ua").
        l_CMORvar = sorted([itm.label for itm in dq.coll['CMORvar'].items])
        # If for some reason there are allowable CMOR var names that aren't in the data request software,
        # add them to l_CMORvar. The code below will skip rows that don't have a CMOR var name listed in l_CMORvar.
        
    # load all spread sheets into dictionary d_gs, overwriting variables if an 
    #   overwriting spreadsheet was used.
    for filepath in l_filepath:
        wb = xp.load_workbook(filepath, read_only=True, data_only=True)
        print 'Loaded spreadsheet: ' + filepath

        l_miptable = wb.sheetnames	# each sheet in the spreadsheet represents a MIP table
        for miptable in l_miptable:
            if miptable not in d_gs:
                d_gs[miptable] = {}

            ws = wb[miptable]
            
            # Read contents of the sheet into a list of lists (like a 2D matrix).
            row = []
            for k,r in enumerate(ws.rows):
                col = [c.value for c in r]
                row += [col]
            
            col0 = row[0]	# get column headers
            p_CMORvar = 'CMOR Name'
            #m_CMORvar = col0.index(p_CMORvar)  # index of column that contains the CMOR variable name
            ld = []
            for col in row:
                if col == col0: continue  # skip the column headers (they can occur more than once)
                if len(col) < len(col0): continue # skip the row if it has too few columns
                d = {s : col[k] for k,s in enumerate(col0)}
                ld += [d]
                        
            # Populate the d_gs[miptable] dict.
            for d in ld:
            #for k,d in enumerate(ld):
                v = d[p_CMORvar]
                
                # Handle the possible case of entries like 'DREQ: hurs, TWIKI: rhs'
                s0 = 'DREQ:'
                if v.startswith(s0):
                    v = v.strip(s0).strip()
                    v = v.split(',')[0]
                else:
                    assert s0 not in v	# make sure not to miss a case of this
                    
                if use_dreqPy:
                    if v not in l_CMORvar:
                        #print ' '*20, miptable, v
                        continue
                if v in d_gs[miptable]: 
                    print 'Warning: overwriting CMOR variable ' + v + ' in MIP table ' + miptable
                d_gs[miptable][v] = d
                
                if json_column_sort:
                    d_gs[miptable][v] = make_odict(d, col0)

        # delete spreadsheets if desired						
        if delete_ss:
            print("Wrote {} into dictionary.. \n\t .. deleting xlsx file".format(filepath))
            os.remove(filepath)
    
    # write dictionary to JSON files
    if not os.path.isdir(variable_dir): 
        os.makedirs(variable_dir)
        os.chmod(variable_dir, 0755)
    
    l_miptable = sorted( d_gs.keys(), key=str.lower )
    
    for miptable in l_miptable:
        jsonfile = 'CMIP6_' + miptable + '.json'
        filepath = os.path.join(variable_dir, jsonfile)

        if add_json_metadata:
            # Include info about where the json contents came from
            s = '_metadata_'
            assert s not in d_gs[miptable]
            source_files = " ".join([ os.path.basename(f) for f in l_filepath ])
            d = {
                'Source file' 		: source_files
            ,	'MIP table'			: miptable
            }
            d_gs[miptable][s] = d

        sort_keys = True
        if json_column_sort:
            d_gs[miptable] = make_odict( d_gs[miptable], sorted(d_gs[miptable].keys()) )
            sort_keys = False
            # If input is an ordered dict, need to turn off alphabetical sorting (the sort_keys=True option) to preserve the order that's already specified in the dict. 
        
        with open(filepath, 'w') as f:
            #json.dump(d_gs[miptable], f, indent=2)
            w = json.dumps(d_gs[miptable], indent=2, sort_keys=sort_keys)			
            f.write(w)
            os.chmod(filepath, 0744)
            print 'Wrote output file: ' + filepath

        if not True:
            # testing that I can reload the json file and get the same info back
            with open(filepath, 'r') as f:
                d = json.load(f)
                print 'Loaded json file: ' + filepath
                assert d == d_gs[miptable]
