#!/usr/bin/python/
'''
Back up google spreadsheet. Requires that the sheet is viewable to the world.
Can run this at the bash prompt like so:
	python backup_google_spreadsheet2.py
Also output spreadsheet content to json files. 

18 Dec 2018
'''

import os
import urllib
import datetime
import openpyxl as xp
import json


# URL of the google drive dir containing the spreadsheet to backup. 
# This is used to find the file name, e.g. 'output_variables_not_in_piControl_priority123_dreq01.00.27_13Dec2018'.
url_google_drive = 'https://drive.google.com/drive/u/1/folders/1UPZoy0oSWz3ZQPiH5twI1T5mWAzvpWNs'

# URL of the the spreadsheet to backup.
#url_google_sheet = 'https://docs.google.com/spreadsheets/d/16EBRb-HR_K2-5YxB7I0U7YKSeo4tS-yoSBzVUILu-XM'
url_google_sheet = 'https://docs.google.com/spreadsheets/d/1WAQHs70JMRw1VA8AEiP4QBv74m_k0EDapx29MxWdO84'

# Directory in which to save the backup spreadsheet.
backup_dir = '/home/rcs001/REPOS/ncconv/tables'

# Directory in which to put the variable json files.
variable_dir = os.path.join(backup_dir, 'variable_tables')

#----------
# Set Flags
#----------
download_google_sheet 	= True

export_sheet_as_json	= True

add_json_metadata = True

use_dreqPy = not True	# 18dec.18, JA: don't turn this on, but I'm leaving the option here in case we want to incorporate this later


json_column_sort = True
if json_column_sort:
	# Show the parameters (columns) in the json file ordered in the same way as columns in the spreadsheet. 
	# For json_column_sort=False the parameters (columns) will show up in case-sensitive alphabetical order.
	from collections import OrderedDict as odict
	def make_odict(d, l):
		'''Create an ordered dict (odict) by adding keys of dict d in the order given by list l.'''
		d1 = odict()
		for p in l: d1.update({p: d[p]})
		return d1
		

###############################################################################

if download_google_sheet:

	# Get name of file to back up. 
	urlname = url_google_drive
	url = urllib.urlopen(urlname)
	w = url.read()	
	sheet_hash = url_google_sheet.split('/')[-1]
	l = w.split(sheet_hash)
	assert len(l) == 2
	l = l[1].split('google-apps.spreadsheet')
	l = l[0].split('\\x22')
	l = [s for s in l if s.startswith('output_variables') and 'dreq' in s]
	assert len(l) == 1
	l_filename = l

	# Add date & time of backup to the filename.
	time_fmt = '%d%b%Y_%Hh%Mm%SsUTC'	# use h,m,s characters to indicate hours, min, seconds because using ':' can cause problems when manipulating the filename later
	s_date = datetime.datetime.utcnow().strftime(time_fmt)
	l_filename += ['_BACKUP']
	l_filename += [s_date]
	ext = 'xlsx'
	filename_gs = '_'.join(l_filename) + '.' + ext	# gs = google spreadsheet


	# Export the google spreadsheet as an xlsx file.
	urlname = os.path.join(url_google_sheet, 'export?exportFormat=' + ext)
	filepath = os.path.join(backup_dir, filename_gs)
	if not os.path.isdir(backup_dir): 
		os.makedirs(backup_dir)
		os.chmod(backup_dir, 0755)	
	urllib.urlretrieve(urlname, filepath)
	print 'Wrote backup file: ' + filepath

	# Make the backup file read-only to prevent accidental modification. 
	#os.system('chmod 444 ' + filepath)
	os.chmod(filepath, 0444)


else:
	# Set the filename here (for use below).

#	filename_gs = 'output_variables_piControl_priority123_dreq01.00.27_15Nov2018__BACKUP_18Dec2018_22h38m54sUTC.xlsx'
	filename_gs = 'output_variables_piControl_priority123_dreq01.00.27_15Nov2018__BACKUP_18Dec2018_22h45m22sUTC.xlsx'


if export_sheet_as_json:


	l_filepath = [os.path.join(backup_dir, filename_gs)]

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
			d = {
				'Source file' 		: filename_gs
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





