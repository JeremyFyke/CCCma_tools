
#!/usr/bin/env python
'''
Native python reader for ccc-format files
'''
###############################################################################
import os
import struct
import numpy as np
from dataclasses import dataclass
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
    return (ad*XSCAL + xMin).astype(np.float32)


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
            for item in STENCIL:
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
            yield rec


def load(filepath):
    # Pass 1: discover shape from headers only
    name     = None
    nlat = nlon = None
    levels, times, hems = [], [], []

    for rec in read(filepath):
        ibuf = rec['ibuf']
        if name is None:
            name  = ibuf['NAME']
            nlat  = ibuf['ILAT']
            nlon  = ibuf['ILG']
        if ibuf['LEVEL'] not in levels:
            levels.append(ibuf['LEVEL'])
        if ibuf['TIME'] not in times:
            times.append(ibuf['TIME'])
        if ibuf['KHEM'] not in hems:
            hems.append(ibuf['KHEM'])
        del rec['data']  # discard data in pass 1

    #stack the KHEM dimension into levels dimension
    nlevels = len(levels)*len(hems)

    # Allocate once
    ad       = np.empty((nlat, nlon, nlevels, len(times)), dtype=np.float32)
    ibuf_map = {}

    # Pass 2: fill
    for rec in read(filepath):
        ibuf = rec['ibuf']
        level_index = {v: i for i, v in enumerate(levels)}
        time_index  = {v: i for i, v in enumerate(times)}
        hem_index   = {v: i for i, v in enumerate(hems)}
        m = level_index[ibuf['LEVEL']]
        t = time_index[ibuf['TIME']]
        k = hem_index[ibuf['KHEM']]
        rec['data'].shape = (nlat, nlon)
        ad[:, :, len(levels)*k + m, t] = rec['data']
        ibuf_map[(len(levels)*k + m, t)] = ibuf
        del rec['data']

    #stack khem dimension into levels dim
    levels_tmp = []
    for ihem in hems:
        levels_tmp += levels
    return [cccvar(
        varname   = name,
        data      = ad,
        dims      = ['latitude', 'longitude', 'level', 'time'],
        ibuf      = ibuf_map,
        timesteps = np.array(times),
        levels    = np.array(levels_tmp),
    )]

@dataclass
class cccvar:
    '''
    Represents a single variable from a ccc-format file.
    Mimics the interface of the legacy cccma_py reader.
    '''
    varname  : str
    data     : np.ndarray
    dims     : list
    ibuf     : dict
    timesteps: np.ndarray
    levels   : np.ndarray

    def load_field(self, time, level):
        # Ordered (time, level) to match cccma_py load_field() convention.
        return self.data[:, :, level, time]

    def load_ibuf(self, t, m):
        return self.ibuf[(m, t)]
