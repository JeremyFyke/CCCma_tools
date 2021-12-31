"""A module to create submission scripts for different schedulers based on input directives"""
import sys
import os
import json
import subprocess
from operator import itemgetter
from functools import reduce

fields = [
    ['Job_Name'],
    ['Job_Owner'],
    ['job_state'], 
    ['queue'],
    ['Resource_List', 'nodect'],
    ['Resource_List', 'walltime']
]

qstring = subprocess.check_output('qstat -f -Fjson', shell=True)
qjson = json.loads(qstring)

def pbs_q_query(user=None):
    """
    Not functional
    """
    qstring = subprocess.check_output('qstat -f -Fjson', shell=True)
    qjson = json.loads(qstring)

    for job, job_info in qjson['Jobs'].items():
        pstr=""
        vals = [job]
        for f in fields:
            vals.append(str(reduce(dict.get, f, job_info)).split('@')[0][:65] )

        # Only for running jobs do used times exist    
        if vals[3] == 'R':
            f = ['resources_used', 'walltime']
            vals.append(str(reduce(dict.get, f, job_info)).split('@')[0][:65] )
        else:
            vals.append('00:00')
            
        if user:
            if (job_info['Job_Owner'].split('@')[0] != user):
                #print(job_info['Job_Owner'].split('@')[0], user, job_info['Job_Owner'].split('@')[0]==user)
                continue
        print('{:15s} {:65s} {:8s} {:1s} {:15s} {:4s} {:10s} {:10s}'.format(*vals))
