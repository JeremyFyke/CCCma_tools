#!/usr/bin/env python
'''
Native python reader for ccc-format files
'''
###############################################################################
import os
import struct
from pathlib import Path
import numpy as np
from typing import Union
import logging
###############################################################################

# Each horizontal field in a ccc file has an description record (IBUF) followed by the field itself (DATA).
# IBUF record:
STENCIL = [
    {'label' : 'IBUF start', 'bytes' : 4, 'format' : '>i'}, # size of record in bytes
    {'label' : 'KIND',  'bytes' : 8, 'format' : '8s'}, # type of data (e.g. 'GRID', 'ZONL', ...)
    {'label' : 'TIME',  'bytes' : 8, 'format' : '>q'}, # timestamp
    {'label' : 'NAME',  'bytes' : 8, 'format' : '8s'}, # field name (e.g. 'PCP')
    {'label' : 'LEVEL', 'bytes' : 8, 'format' : '>2i'}, # vertical level
    {'label' : 'ILG',   'bytes' : 8, 'format' : '>2i'}, # no. of longitudes
    {'label' : 'ILAT',  'bytes' : 8, 'format' : '>2i'}, # no. of latitudes
    {'label' : 'KHEM',  'bytes' : 8, 'format' : '>2i'}, # integer indicating whether data is global (0), NH (1), SH (2), or ocean (3)
    {'label' : 'PACK',  'bytes' : 8, 'format' : '>2i'}, # packing density
    {'label' : 'IBUF stop', 'bytes' : 4, 'format' : '>i'}, # size of record in bytes
    # DATA record:
    {'label' : 'DATA start', 'bytes' : 4, 'format' : '>i'}, # size of record in bytes
    {'label' : 'xMin', 'bytes' : 8, 'format' : '>d'}, # minimum value in the field (float)
    {'label' : 'xMax', 'bytes' : 8, 'format' : '>d'}, # maximum value in the field (float)
    {'label' : 'DATA'},  # field (format is set in the loop below based on IBUF PACK)
    {'label' : 'DATA stop', 'bytes' : 4, 'format' : '>i'}, # size of record in bytes
]

IBUF_PARMS = ['KIND', 'TIME', 'NAME', 'LEVEL', 'ILG', 'ILAT', 'KHEM', 'PACK']

def chksme(x):
    '''
    Return unique entries of list x (filter out duplicate entries), preserving list order.
    '''
    return [x[m] for m in filter(lambda m: x[m] not in x[:m], range(len(x)))]

# def check_read_args(filepath: str, records: Union[str, int]) -> None:
#     if not isinstance(filepath, str):
#         raise ValueError(f'invalid filepath: {filepath}')

#     if records not in ['all', -1] and not isinstance(records, int):
#         raise ValueError(f'invalid no. of records to read: {records}')


# def continue_reading_record(f, records: Union[str, int], n: int) -> bool:
#     '''
#     This function simply checks if the read script should continue or stop
#     '''
#     end_of_file_reached = f.tell() >= Path(f.name).stat().st_size
#     read_record_given_records_all = records in ['all', -1] and not end_of_file_reached
#     read_record_given_records_int = isinstance(records, int) and not read_record_given_records_all and not any([n <= records, end_of_file_reached])

#     return read_record_given_records_int or read_record_given_records_all


# def continue_reading(records: Union[str, int], n: int, end_of_file_reached: bool) -> bool:
#     '''
#     This function simply checks if the read script should continue or stop
#     '''
#     if records in ['all', -1]:
#         return not end_of_file_reached
#     else:
#         return ( n <= records ) and ( not end_of_file_reached )

# def decode_and_strip(a):
#     '''
#     Decode the byte string and strip any leading/trailing whitespaces.
#     '''
#     if not isinstance(a, (int,float)): 
#         a = str(a.decode('UTF-8')).strip()
#     return a

# def conversion_message(message: str, verbose: bool=False) -> None:
#     if verbose:
#         print(message)


def unpack_ccc_compression(ad: np.ndarray, ibuf: dict, params: dict) -> np.ndarray:
    '''
    This function performs the data expansion from previously compressed ccc data format.
    xMin and xMax are stored as double precition floating-point numbers to recover data as float.
    Pack determines the degree of compression. For pack=1, data is stored as float.
    For pack>1, data is stored as integer for packing, but will expand to array of floats.
    This information is reflected in the logic of the read() function, however, it is exceedingly
    complicated to follow. 
    '''
    # for pack > 1 data is stored as integer for packing, but will expand to array of floats
    xMin, xMax = params['xMin'], params['xMax']
    NBITS = 64 / ibuf['PACK']
    XSCAL = (xMax-xMin)/(2.**(NBITS-1))
    return ad*XSCAL + xMin


def read(filepath, records='all'):
    '''
    Read records from ccc-format binary file.

    TODO: refactor this function to make it more readable and maintainable.
    The degree of hard-coded logic, excessive variable assignemnt,
    and redundant code/logic is very difficult to follow. 

    Rather than using logic to filter the precise de-compression/reading method,
    instructions should be more explicit and functional, meaning that functions 
    should be created that read() calls to perform the necessary operations.
    '''
    verbose = not True
    count_bytes = {'>i' : 4, '>d' : 8}
    lr = [] # list to store records
    n = 0 # count no. of records read
    with open(filepath, 'rb') as f:
        end_of_file_reached = False
        while not end_of_file_reached:
            n += 1
            end_of_file_reached = f.tell() >= os.fstat(f.fileno()).st_size
            if records in ['all', -1]:
                read_record = not end_of_file_reached
            else:
                assert isinstance(records, int), 'invalid no. of records to read: {}'.format(records)
                read_record = ( n <= records ) and ( not end_of_file_reached )
            if not read_record:
                break
            if verbose: 
                print('\n * record {} * '.format(n))

            ibuf, params, rec = {}, {}, {}
            # odd that numeric variables are initialized with None -- confusing as to whether is necessary
            bytes_read, bytes_expected = None, None # for tracking how many bytes have been read from the file
            ad = None

            skip_labels = []
            for k,item in enumerate(STENCIL):
                label = item['label']
                if label in skip_labels:
                    continue
                # nbytes = 0?
                nbytes = None

                if label.endswith('start'):
                    bytes_read = 0
                elif label.endswith('stop'):
                    if bytes_read < bytes_expected:  # redundant if, avoidable nesting
                        # read any remaining bytes, ignoring their content
                        nbytes = bytes_expected - bytes_read
                        bytes = f.read(nbytes)
                        bytes_read += nbytes
                    
                if label == 'DATA':
                    pack = ibuf['PACK'] # not needed, just reference ibuf['PACK'] directly
                    if pack == 1: # could be flattened to assign fmt
                        fmt = '>d'
                    else:
                        # for pack > 1 data is stored as integer for packing, but will expand to array of floats
                        fmt = '>i'
                    count = ibuf['ILG']*ibuf['ILAT']
                    ad = np.fromfile(f, dtype=fmt, count=count)
                    nbytes = count*count_bytes[fmt]
                    if fmt == '>i':
                        ad = unpack_ccc_compression(ad, ibuf, params)
                    if verbose: # this should be a separate "message()" function that is called with the message and verbosity
                        print('data array shape: {}, start: {}, end: {}'.format(ad.shape, ad[:3], ad[-3:]))
                else:
                    fmt = item['format']
                    nbytes = item['bytes']
                    bytes = f.read(nbytes)
                    a = struct.unpack(fmt, bytes)[-1]
                    if not isinstance(a, (int,float)): 
                        a = str(a.decode('UTF-8'))
                        a = a.strip()
                    if label in IBUF_PARMS: # can be flattened for simplicity
                        ibuf[label] = a
                    else:
                        params[label] = a
                    if verbose: # see above
                        print('{} ({}) : {}'.format(label, str(type(a)), a))
                    if label == 'DATA start':
                        if ibuf['PACK'] == 1: # redundant logic, should be flattened
                            # STENCIL is defined to include xMin & xMax for packed data, but in this case they're not needed.
                            skip_labels = ['xMin', 'xMax']
                    del a

                if label.endswith('start'):
                    bytes_expected = params[label]
                elif label.endswith('stop'):
                    skip_labels = [] # ensure this is reset after reading is done
                    if bytes_read != bytes_expected:
                        raise Exception('Mismatch between number of bytes read ({}) and number of bytes expected ({})'.format(bytes_read, bytes_expected))
                else:
                    # bytes_read is the count of bytes read from the file excluding the start,stop indicators
                    bytes_read += nbytes
        
            rec = {'ibuf' : ibuf, 'params' : params, 'data' : ad}
            lr.append(rec)
    if verbose: print('\nno. of records read: {}'.format(len(lr)))
    return lr

            
def variables(records, arrays=True):
    '''
    From an list of records produced by read(), group records into variables and return the list of variables.
    '''
    lv = []
    v = {'name' : None}
    for rec in records:
        ibuf = rec['ibuf']
        assert ibuf['NAME'] is not None
        if ibuf['NAME'] != v['name']:
            # if name doesn't match previous record's name, start new variable
            v = {'name' : ibuf['NAME'], 'records' : [],
                 'nlat' : ibuf['ILAT'], 'nlon' : ibuf['ILG'], 'level,time' : []}
            lv.append(v)
        v['records'].append(rec)
        v['level,time'].append( (ibuf['LEVEL'], ibuf['TIME']) )
        assert ibuf['ILAT'] == v['nlat']
        assert ibuf['ILG']  == v['nlon']

    if arrays:
        for v in lv:
            # replace list of records with a single array
            nlat, nlon = v['nlat'], v['nlon']
            v['levels'] = chksme([t[0] for t in v['level,time']])
            v['times'] = chksme([t[1] for t in v['level,time']])
            nlev, ntim = len(v['levels']), len(v['times'])
            nrec = len(v['records'])
            assert nlev*ntim == nrec
            assert len(v['level,time']) == nrec
            shp = (nlat, nlon, nlev, ntim)
            v['dims'] = ['latitude', 'longitude', 'level', 'time']
            ad = np.zeros(shp)
            ad.fill(np.nan)
            v['ibuf'] = {}
            for k, rec in enumerate(v['records']):
                lev, tim = v['level,time'][k]
                assert rec['ibuf']['TIME'] == tim
                assert rec['ibuf']['LEVEL'] == lev
                assert rec['data'].shape == (nlat*nlon,)
                rec['data'].shape = (nlat,nlon)
                (m,t) = v['levels'].index(lev), v['times'].index(tim)
                ad[:,:,m,t] = rec['data']
                v['ibuf'][(m,t)] = rec['ibuf']
            assert not np.any(np.isnan(ad))
            for s in ['records', 'level,time']:
                v.pop(s)
            v['data'] = ad
            for s in ['levels', 'times']:
                v[s] = np.array(v[s])

    return lv

class cccvar():
    '''
    Mimic how cccma_py returns variables.
    cccma_py was the binary used to load ccc files in pycmor for py2 (CMIP6-era).
    '''
    def __init__(self,v):
        self.data = v['data']
        self.dims = v['dims']
        self.ibuf = v['ibuf']
        self.timesteps = v['times']
        self.levels = v['levels']
        self.varname = v['name']
    def load_field(self, time, level):
        # They are ordered (time,level) in the function call because that's the
        # way the cccma_py load_field() function does it. 
        return self.data[:, :, level, time]
    def load_ibuf(self,t,m):
        return self.ibuf[(m,t)]
