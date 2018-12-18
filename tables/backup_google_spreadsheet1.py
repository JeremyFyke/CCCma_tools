#!/usr/bin/python/
'''
Back up google spreadsheet. Requires that the sheet is viewable to the world.
Can run this at the bash prompt like so:
	python backup_google_spreadsheet1.py

14 Dec 2018
'''

import os
import urllib
import datetime

# URL of the google drive dir containing the spreadsheet to backup. 
# This is used to find the file name, e.g. 'output_variables_not_in_piControl_priority123_dreq01.00.27_13Dec2018'.
url_google_drive = 'https://drive.google.com/drive/u/1/folders/1UPZoy0oSWz3ZQPiH5twI1T5mWAzvpWNs'

# URL of the the spreadsheet to backup.
#url_google_sheet = 'https://docs.google.com/spreadsheets/d/16EBRb-HR_K2-5YxB7I0U7YKSeo4tS-yoSBzVUILu-XM'
url_google_sheet = 'https://docs.google.com/spreadsheets/d/1WAQHs70JMRw1VA8AEiP4QBv74m_k0EDapx29MxWdO84'

# Directory in which to save the backup spreadsheet.
backup_dir = '.' #'/space/hall2/sitestore/eccc/crd/ccrn/users/ncs001/cmor/'



###############################################################################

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
#time_fmt = '%d%b%Y_%Hh%Mm%SsUTC'	# use h,m,s characters to indicate hours, min, seconds because using ':' can cause problems when manipulating the filename later
#s_date = datetime.datetime.utcnow().strftime(time_fmt)
#l_filename += ['_BACKUP']
#l_filename += [s_date]
ext = 'xlsx'
filename = '_'.join(l_filename) + '.' + ext

# Export the google spreadsheet as an xlsx file.
urlname = os.path.join(url_google_sheet, 'export?exportFormat=' + ext)
#print urlname
#print filename
filepath = os.path.join(backup_dir, filename)
if not os.path.isdir(backup_dir): 
	os.makedirs(backup_dir)
	os.chmod(backup_dir, 0755)	
urllib.urlretrieve(urlname, filepath)
print 'Wrote backup file: ' + filepath

# Make the backup file read-only to prevent accidental modification. 
#os.system('chmod 444 ' + filepath)
os.chmod(filepath, 0444)



