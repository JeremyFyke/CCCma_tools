#!/usr/bin/python/
'''
Script to save a spreadsheet as csv files. 
It's assumed that the spreadsheet contains multiple sheets. Each sheet is saved as a single csv file. 
Purpose is to convert the info in our netcdf data conversion spreadsheet (xlsx file) to a text format that Larry's conversion scripts can take as input.
Each sheet in the spreadsheet represents the output requested for a given MIP table.  

This is a standalone python script that can be run at the shell prompt like so:
	python export_xlsx_as_csv.py
or in ipython:
	execfile('export_xlsx_as_csv.py')
or probably in whatever other way is your favourite way to run a python script.

The only depenencies are the python modules below (indicated by "import" statements). 
It doesn't require access to the CMIP6 dreqPy software (the data request python software), but there are options to use dreqPy to validate the info:
	verify_MIP_table_names		= True
	verify_CMOR_variable_names	= True
If either of these are True then the script will try to load the dreqPy software. 
In that case a path to the dreqPy software will be required (dreqPath, set below).
If running this script in ipython, it is safest to load dreqPy in a new session so as to ensure you're loading the version that you want.


30 Oct 2018, James Anstey (james.anstey@canada.ca)
'''

import sys
import os
import time
import datetime
import openpyxl as xp
import csv

# Directory containing input spreadsheet:
#dirpath_ip = '/HOME/rja/code/cmip6/cccma/xls/tmp/'
dirpath_ip = '/HOME/rja/code/cmip6/cccma/xls/tmp/ad-hoc_backups_of_google_sheet/'

# Filename for input spreadsheet:
#filename_ip = 'output_variables_piControl_priority1_dreq01.00.28_26Oct2018.xlsx'
#filename_ip = 'output_variables_piControl_priority123_dreq01.00.27_15Nov2018__BACKUP_07Dec2018_10amPST.xlsx'
filename_ip = 'output_variables_piControl_priority123_dreq01.00.27_15Nov2018__BACKUP_12Dec2018_12pmPST.xlsx'

# Directory where output files will appear:
dir_op = os.path.splitext(filename_ip)[0]
dirpath_op = os.path.join(dirpath_ip, 'csv_export', dir_op)

# Format (file extension) for the output files:
ext_op = 'csv'


# Delimiter character to use in the csv file.
delim = ','
#delim = '|'
#delim = '\t'

verify_MIP_table_names		= True
verify_CMOR_variable_names	= True

write_op = True				# for testing, might want to turn off writing of output files
prevent_overwrite = not True	# True ==> don't ever overwrite existing output files 





#time_fmt = '%d%b%Y'
#time_fmt = '%Y-%m-%d, %H:%M:%S UTC'
time_fmt = '%d%b%Y_%H:%MUTC'
s_date = datetime.datetime.utcnow().strftime(time_fmt)
#print s_date
#stop




###############################################################################
def chksme(x):
	'''
	Return unique entries of input list (i.e. filter out any duplicates).
	'''
	return [x[m] for m in filter(lambda m: x[m] not in x[:m], range(len(x)))]

###############################################################################
load_dreq = verify_MIP_table_names or verify_CMOR_variable_names
l_miptable = None
l_CMORvar = None
if load_dreq:
	dreqPy_version = 'latest'	
	#dreqPath = '../latest/dreqPy/'
	dreqPy_version = '01.00.27'
	dreqPath = os.path.join('..', dreqPy_version, 'dreqPy')
	
	# Check version compatibility between spreadsheet and the version of dreqPy that we'll load here.
	# Ad-hoc method: look for the version id string in the spreadsheet filename.
	# At some point could add a better check on this... (7 Dec 2018)
	assert dreqPy_version in filename_ip, 'Ensure that dreqPy version matches the version used to create the spreadsheet.'

	if dreqPath not in sys.path:
		# The way python finds a given module is to look through the available paths in sys.path.
		# It uses the first module with the correct name that is found.
		# Put the dreqPy dir (holding the desired version of MJ's software) first in the path. 
		# This will ensure MJ's modules take precedence over any others (that might have the same name but reside in other dirs in sys.path). 
		sys.path = [dreqPath] + sys.path
		
	check_py_files = True
	if check_py_files:
		# Make sure no .py files with same name in current dir and dreqPath dir.
		# We want all the dreqPy modules to reside in their own dir, so as not to confuse versions.
		# This check ensures that I haven't accidentally put a module with the same name into the current path.
		l0 = os.listdir('.')
		l1 = os.listdir(dreqPath)
		ext = '.py'
		for s in l0:
			if s[-len(ext):] != ext: continue
			#if s in l1: print 'file ' + s + ' found in both dirs'
			assert s not in l1

	lazy = True
	'''
	lazy=True ==> only reload the dreq content if the needed object isn't defined
	Reloading the dreq content slows things down, so better to skip it if there's no need.
	If changing anything in the dreq while modifying this code (e.g. in scope.py), e.g. for testing, then make sure lazy=False so that reloading occurs.
	Note this is different than whether or not a python module (e.g. scope.py) is reloaded!
	Reloading a python module means that changes in the python code in that module take effect.
	Reloading the dreq content (lazy=False) means that the dreq content is regenerated from the underlying xml files.
	'''
	t0 = time.time()
	loaded_it = False
	import scope
	reload(scope)
	import scope
	if lazy:
		try:	
			sc
		except: 
			print 'Importing dreq content (this can take a few seconds)...'
			sc = scope.dreqQuery()
			loaded_it = True
	else:
		sc = scope.dreqQuery()
		loaded_it = True
	dq = sc.dq	
	t1 = time.time()
	if loaded_it:
		print 'Time to load dreq content: ' + str(t1 - t0) + ' s'
	else:
		print 'Using already-loaded dreq content.' #+ ' (' + str(t1 - t0) + ' s)'
	# Caution: if you update the dreq software, all dreq modules need to be reloaded! 
	# Otherwise the previous version will be retained in python's memory. 
	# Easiest way is to just restart ipython, if using ipython to run this.
	# If running this like a shell script (i.e. using a new python instance each time you run it) then this isn't an issue.
	from packageConfig import __version__, __versionComment__
	print
	print 'Using dreqPy version: %s' % __version__ 
	print
	dreqPy_version = __version__
	
	if verify_MIP_table_names:
		l = [itm.label for itm in dq.coll['miptable'].items]
		l_miptable = sorted(chksme(l), key=str.lower)
	
	if verify_CMOR_variable_names:
		l = [itm.label for itm in dq.coll['CMORvar'].items]
		l_CMORvar = sorted(chksme(l), key=str.lower)
	
###############################################################################


filepath = os.path.join(dirpath_ip, filename_ip)

wb = xp.load_workbook(filepath, read_only=True, data_only=True)
print 'Loaded workbook:   ' + filepath
filepath_ip = filepath

l_sh = [ws.title for ws in wb.worksheets]	# list of sheets in the spreadsheet

#l_sh = l_sh[:1]

for sh in l_sh:
	ws = wb[sh]

	if verify_MIP_table_names:
		assert l_miptable is not None
		assert sh in l_miptable

	# Get content of all rows in the current sheet
	row = [ [c.value for c in col] for col in ws.rows]

	# Enforce same number of columns in each row by padding with empty columns (None value) if necessary 
	ncol = max([len(col) for col in row])
	for col in row:
		col += [None for k in range(len(col),ncol)]

	col0 = row[0] # get column headers, which we assume are the first row in the spreadsheet
	p_CMORvar = 'CMOR Name' # header for column containing the CMOR variable names (these are the short variable names, e.g. "tas", "ua", ...) 
	assert col0[0] in [p_CMORvar] # verify these are the column headers by checking that the first column is the CMOR variable names
	ncol = len(col0)

	# Filter out any rows that we don't want to include in the output file. 
	# Filtering is based on text that begins the first column entry.
	row2 = [col0]
	l_filter = ['MIP case', 'no. of variables', 'Colour', 'priority for']
	for col in row:
		if col == col0: continue # column headers can occur more than once
		if col[0] is None: continue
		if any([col[0].startswith(s) for s in l_filter]): continue
		row2 += [col]
	row = row2
	del row2
	
	if verify_CMOR_variable_names:
		assert l_CMORvar is not None
		assert p_CMORvar not in l_CMORvar # make sure column name isn't a variable name
		for s in l_filter: assert s not in l_CMORvar # none of the strings we previously filtered on should be a CMOR variable name
		m_CMORvar = col0.index(p_CMORvar) # index of column that contains the CMOR variable name
		s_dreq = 'DREQ:'
		assert s_dreq not in l_CMORvar
		for col in row:
			if col == col0: continue # column headers
			s = col[m_CMORvar]
			if s not in l_CMORvar:
				if s.startswith(s_dreq):
					s = s.strip(s_dreq).strip().split(',')[0]
					col[m_CMORvar] = s
			assert s in l_CMORvar, 'In sheet ' + sh + ', unknown CMOR variable name: ' + s
	

	
	# Remove undesirables.
	d_replace = {
	
		''		: ['\n', '\t']

	#,	'CMOR Shame' : ['CMOR Name']
	#,	'$$$$'	: ['$', '&&', '##']		# testing for occurrence of these chars
	
	}
	for k,col in enumerate(row):
		for m,s in enumerate(col):
			if s is None: continue
			if not isinstance(s, (str, unicode)): continue
			for s_new in d_replace:
				l = d_replace[s_new]
				for s_old in l:
					if s_old in s: 
						print s, s_old, s_new
						assert False
						s = s.replace(s_old, s_new)
			col[m] = s


	if delim not in [',']:
		# Ensure delimiter character isn't used in the table contents.
		# Should be the last thing done before saving the results (in case any of the other
		# stuff, above, has modified the table contents). 
		# If delimiter is a comma then don't need to worry about it because the python csv module
		# takes care of this by quotation marks around the content. 
		for k,col in enumerate(row):
			for m,s in enumerate(col):
				if s is None: continue
				if not isinstance(s, (str, unicode)): s = str(s)
				if delim in s:
					print sh, k, m, s
					assert False
	
	
	# Save the results.
	save_it = write_op	
	filename = 'CMIP6_' + sh + '.' + ext_op
	dirpath = dirpath_op	
	if prevent_overwrite:
		if not os.path.isdir(dirpath): pass # if path doesn't exist already, then output file doesn't either
		elif filename in os.listdir(dirpath): # True if output file already exists
			save_it = False
			print '* Not saving output file for sheet ' + sh + ' because it already exists. *'
	filepath = os.path.join(dirpath, filename)
	if save_it:
		if not os.path.isdir(dirpath): 
			os.makedirs(dirpath)
			os.system('chmod 755 ' + dirpath)
		l_dir = os.listdir(dirpath)
		if filename in l_dir:
			os.system('chmod 644 ' + filepath) # set write permission to user so that file can be overwritten if needed
		with open(filepath, 'w') as f:	
			f_csv = csv.writer(f, delimiter=delim)
			for col in row:
				f_csv.writerow(col)
		os.system('chmod 444 ' + filepath)
		print 'Wrote output file: ' + filepath
	else:
		print 'Would have saved output file: ' + filepath	
	

# Also copy the input spreadsheet to the output dir, just to preserve a copy of it there.
save_it = write_op	
dirpath = dirpath_op	
if prevent_overwrite:
	if not os.path.isdir(dirpath): pass # if path doesn't exist already, then output file doesn't either
	elif filename in os.listdir(dirpath): # True if output file already exists
		save_it = False
		print '* Not saving output file for sheet ' + sh + ' because it already exists. *'
if save_it:
	if not os.path.isdir(dirpath): os.makedirs(dirpath)		
	cmd = 'rsync -tpu ' + filepath_ip + ' ' + dirpath
	os.system(cmd)
	os.system('chmod 444 ' + os.path.join(dirpath, filename_ip))





