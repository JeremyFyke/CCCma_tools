#!/usr/bin/env python
import datetime
import os
if 'NCCONV_DIR' in os.environ:
    pycmor_dir = os.path.join( os.environ['NCCONV_DIR'], 'bin/pycmor' )
else:
    pycmor_dir = '../bin/pycmor/'
try:
    version_file = '.dataset_version'
    version_filepath = os.path.join(pycmor_dir, version_file)
    if not os.path.exists(version_filepath):
        # If file indicating the version doesn't exist, create it
        # version string should be of form 'vYYYYMMDD', indicating the approximate date of the version
        version = 'v' + datetime.datetime.now().strftime('%4Y%2m%2d')
        with open(version_filepath,'w') as f:
            f.write('version=\'' + version + '\'')
    # Modify callcp.sh to set version = the version specified in version_file
    with open(version_filepath,'r') as f:
        version = f.read().strip()
    with open('callcp.sh','r') as f:
        w = f.read()
    lw = w.split('\n')
    for k,s in enumerate(lw):
        if s.strip().startswith('version='):
            lw[k] = version
            break
    with open('callcp.sh','w') as f:
        f.write('\n'.join(lw))
except:
    pass

