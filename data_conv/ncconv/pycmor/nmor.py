""" Module for defining CCCma NEMO grids, reading NEMO netCDF and handing
    over to CMOR for writing in CMIP6/CF compliant output.

    NCS, 12/2018

    TO DO:
      - Implement proper masking of NEMO data (for land points). Currently var=0.0 is masked.
      - Fix defintion of z-grid bounds
      - Figure out where to determine if positive=up or down
      - Implement addition "grid types", including "basin" and "oline" dimensions
"""
import cmor
# import nmor_types
from nmor_types import nmor_var
import xarray as xr
import numpy as np
# import warnings
# import traceback
import json
import cftime
import os
import sys
import table_utils as tu


# This is the mapping from the DR basin names to NEMO's history file basin indices
basin_mapping = { 
        'global_ocean': 1,
        'atlantic_arctic_ocean': 2, # does NEMO include arctic here?
        'indian_pacific_ocean': 5,
        'pacific': 3,  # not used in DR
        'indian': 4  # not used in DR
}

# This is the mapping from source_id to the appropriate CMIP7 grid label for NEMO horizontal staggered grids
map_stagger_to_grid_label = {
    'CanESM5-1': {
        't': 'g127', # ORCA1 T-grid
        'f': 'g127', # ORCA1 T-grid (half-levels data that horizontally are on the t-grid)
        'u': 'g119', # ORCA1 u-grid
        'v': 'g128', # ORCA1 v-grid
    },
    'CanESM6-0-MR': {
        't': 'g147', # eORCA1 T-grid
        'f': 'g147', # eORCA1 T-grid T-grid (half-levels data that horizontally are on the t-grid)
        'u': 'g148', # eORCA1 u-grid
        'v': 'g149', # eORCA1 v-grid
    },
    'CanESM6-0-HR100': {
        't': 'g147', # eORCA1 T-grid
        'f': 'g147', # eORCA1 T-grid T-grid (half-levels data that horizontally are on the t-grid)
        'u': 'g148', # eORCA1 u-grid
        'v': 'g149', # eORCA1 v-grid
    },
    'CanESM6-0-HR050': {
        't': 'g147', # eORCA1 T-grid
        'f': 'g147', # eORCA1 T-grid T-grid (half-levels data that horizontally are on the t-grid)
        'u': 'g148', # eORCA1 u-grid
        'v': 'g149', # eORCA1 v-grid
    },
    'CanESM6-0-HR025': {
        't': 'g147', # eORCA1 T-grid
        'f': 'g147', # eORCA1 T-grid T-grid (half-levels data that horizontally are on the t-grid)
        'u': 'g148', # eORCA1 u-grid
        'v': 'g149', # eORCA1 v-grid
    },
    'CanESM6-0-PAM': {
        't': 'g147', # eORCA1 T-grid
        'f': 'g147', # eORCA1 T-grid T-grid (half-levels data that horizontally are on the t-grid)
        'u': 'g148', # eORCA1 u-grid
        'v': 'g149', # eORCA1 v-grid
    },
}


def nemo_to_cmor(cmortable, cmorvar, vardata, cccts, cccvar, nemo_grid, rowvar,
                 positive='down', user_f='cccma_user_input.json', cmor_logfile=None,
                 cmortables_dir='cmip6-cmor-tables/Tables', project=None,deflate=1):
    """Read a CCCma timeseries, define grids, and pass to CMOR

       Inputs:
          cmortable  (str)          : The CMOR table being used (e.g. 'CMIP6_Omon.json')
          cmorvar    (str)          : The CMOR variable name (e.g. 'thetao')
          vardata    (xr.dataset)   : Dataset containing all the data in cccts
          units      (str)          : Units of the data provided in cccts/cccvar (e.g. 'K').
          cccts      (str)          : filename (or fullpath) of the nemo netcdf timeseries
                                    : Note that this is only used to determine the grid stagger
          cccvar     (str)          : The CCCma variable name, as found in the cccts file.
          rowvar     (dict)         : Contains all the columns from the spreadsheet about this variable
          nemo_grid  (xr.dataset)   : Specifies the grid ("mesh_mask") file to use
          cmor_dims  (list)         : List all the CMOR specified dimensions
          positive   (str)          : 'up' or 'down' for fluxes
          user_f     (str)          : filename (or fullpath) of the user json file to be used by cmor
          project (str)             : Name of project that has defined the CMOR tables, e.g. "CMIP6".
          deflate (int)             : Deflate level for output file. (default 1; not recommended to do more than 2)

      Outputs:
          CMOR output is written to stdout/stderr
          If successful, returns True and the resulting CMORized file will appear in the CMIP6 directory.
    """
    misval = 1.e20 # Set the missing value to use for masked variable. This is defined by CMOR

    # Create convenience variables from spreadsheet information
    ccchistory = str(rowvar['CCCma optional deck'])
    ccccomment = str(rowvar['CCCma comment'])
    # The check below is necessary because some cmor tables give dimensions as a single string, some as a list
    # We should consider converting one to the other
    if not isinstance(rowvar['dimensions'], list):  
        cmor_dims = rowvar['dimensions'].split(' ') # dimensions is given as a string, convert to list
    else:
        cmor_dims = rowvar['dimensions']
    units = str(rowvar['units'])

    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Open NEMO file and parse grid dimensions
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Load the variable into the 'nmor_var' class which contains the xarray dataset and additional
    # grid information
    dr = nmor_var(vardata, cccts, cccvar, cmor_dims)

    dr.vardata = strip_extra_row_cols(dr.vardata, dr.has_x, dr.has_y, dr.has_z, zvar = dr.depth_var, 
                                     xidx = [], yidx = [], zidx = [-1])
    # dr.vardata = strip_extra_row_cols(dr.vardata, dr.has_x, dr.has_y, dr.has_z, zvar = dr.depth_var, 
    #                                   xidx = [0,-1], yidx = [-1], zidx = [-1])
        
    # apply the ocean mask (basins and sftof will be skipped)
    dr.apply_mask(nemo_grid, misval)

    #we need some special considerations for vars with grid undetermined, but set in cccma-tables
    #this can also be used to override the automatically determined grid, if necessary
    if rowvar['CCCma target horizontal grid']:
        if 'ocean_native_' in rowvar['CCCma target horizontal grid']:
            dr.hor_stagger = rowvar['CCCma target horizontal grid'].replace("{}".format('ocean_native_'),"")
            print(f"Overriding automatically determined ocean grid with '{dr.hor_stagger}' as defined by 'CCCma target horizontal grid'.")

    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Load & setup CMOR tables
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++

    # CMOR tables location and setup
    d = {
        'inpath'                : cmortables_dir,
        'netcdf_file_action'    : cmor.CMOR_REPLACE_4,
    }
    # if log file defined and has a unicode string name set into cmor
    if cmor_logfile:
        if isinstance(cmor_logfile, str):
            d.update({'logfile' : cmor_logfile})
        else:
            print("cmor log filename must be a unicoded string...")
            print("\tsending cmor output to stdout")

    cmor.setup(**d)

    # Load user json file
    with open(user_f,'r') as f:
        user_tab = json.load(f)

    # Get grid label from EMD, if applicable (introduced for CMIP7)
    source_id = user_tab['source_id']

    # check for runid in source_id and remove it to find correct grid info
    if source_id.endswith(user_tab['CCCma_runid']):
        tmp_source_id = source_id.replace("-{}".format(user_tab['CCCma_runid']),"")
    else:
        tmp_source_id = source_id

    grid_labels = tu.get_emd_grid_label(tmp_source_id, 'ocean', project)
    if grid_labels:
        # Update user table with the grid label.
        # Dict grid_labels specifies the eligible grib labels for this source_id.
        if len(grid_labels) == 1:
            # Only one choice of grid label for this model
            grid_label = next(iter(grid_labels.keys()))
            user_tab['grid_label'] = grid_label
        else:
            # Assign grid label based on which horizontal staggered grid the field is on.
            stagger = dr.hor_stagger
            if tmp_source_id not in map_stagger_to_grid_label:
                raise ValueError(f'Must specify ocean grid labels for source_id={tmp_source_id}')
            grid_label = map_stagger_to_grid_label[tmp_source_id][stagger]
            if grid_label not in grid_labels:
                raise ValueError(f'grid_label={grid_label} not defined in EMD for source_id={tmp_source_id}')
            user_tab['grid_label'] = grid_label
        with open(user_f, 'w') as f:
            json.dump(user_tab, f, indent=4, sort_keys=True) # indenting and sorting make the json file readable by humans
            print(f'Updated {user_f} with grid_label={grid_label}')

    # Pass user json file info to cmor
    cmor.dataset_json(user_f)

    # Also load the coordinates table for some special dimensions
    with open(d['inpath']+'/{}_coordinate.json'.format(project),'r') as f:
        coord_tab = json.load(f)

    tables = {}
    # Load all needed tables and assign shorthand ids
    tables['grids']      = cmor.load_table("{}_grids.json".format(project))
    tables['cmortable']  = cmor.load_table(cmortable)

    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Define grid & variable using CMOR table properties
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # horizontal axes
    # For the NEMO tripolar grid we need to define the index axes first, and
    # then define the actual grid with 2D lon/lat using cmor.grid.

    # Define the list containing all the cmor axes ids. This will be appended to before "CMOR writing"
    axes = []
    cmor.set_table(tables['cmortable']) # the actual CMOR table being used, e.g. Omon

    if dr.has_x and dr.has_y:
        # Take the lon/lat grid from the nemo_cdf file instead of the timeseries file
        latvar = 'gphi'+dr.hor_stagger
        lonvar = 'glam'+dr.hor_stagger


        cmor.set_table(tables['grids'])
        # Ensure that longitude goes from 0-360
        lon_coords = np.mod(nemo_grid[lonvar].squeeze().values,360.)
        x = dr.vardata.x.values
        ilon = cmor.axis(table_entry= 'i_index',
                         units= '1', coord_vals=x)
        lat_coords = nemo_grid[latvar].squeeze().values
        y = dr.vardata.y.values
        ilat = cmor.axis(table_entry= 'j_index',
                         units= '1', coord_vals=y)
        # Data contains x & y dimensions and grid needs to be defined
        lat_vertices, lon_vertices = dr.calc_vertices(nemo_grid)
        lon_vertices = np.mod(lon_vertices,360)
        grid_id = cmor.grid([ilat, ilon], lat_coords, lon_coords, lat_vertices, lon_vertices)
        cmor.set_table(tables['cmortable'])
    elif dr.has_x: #1D
        # Take the lon grid from the nemo_grid file instead of the timeseries file
        first_lon_bnds=2*nemo_grid['glamt'].copy().squeeze()-nemo_grid['glamf'].copy().squeeze()
        first_lon_bnds=np.mean(first_lon_bnds[0,:]) # neee a squeeze before using 0th indices (if time dimension used)
        y_axis = nemo_grid['glamf'].get_axis_num('y')
        lon_bnds = np.append(first_lon_bnds,np.mean(nemo_grid['glamf'].copy(),axis=y_axis))
        y_axis = nemo_grid['glamt'].get_axis_num('y')
        lon_id = cmor.axis(table_entry='longitude',units='degrees_east', coord_vals=np.mean(nemo_grid['glamt'].values,axis=y_axis).squeeze(),
                           cell_bounds = lon_bnds)
    elif dr.has_y: #1D
        # Take the lat grid from the nemo_grid file instead of the timeseries file
        #lat_bnds = dr.calc_lat_bnds()
        first_lat_bnds=2*nemo_grid['gphit'].copy().squeeze()-nemo_grid['gphif'].copy().squeeze()
        first_lat_bnds=np.mean(first_lat_bnds[0,:]) # neee a squeeze before using 0th indices (if time dimension used)
        x_axis = nemo_grid['gphif'].get_axis_num('x')
        lat_bnds = np.append(first_lat_bnds,np.mean(nemo_grid['gphif'].copy(),axis=x_axis).squeeze())
        x_axis = nemo_grid['gphit'].get_axis_num('x')
        lat_cens = np.mean(nemo_grid['gphit'].values,axis=x_axis).squeeze()
        latgr_id = cmor.axis(table_entry='gridlatitude',units='degrees_north', coord_vals=np.mean(nemo_grid['gphit'].values,axis=x_axis).squeeze(),
                           cell_bounds = lat_bnds)

    # Time axis
    if dr.has_t:
        # Determine the name of the time dimension requested by CMOR, note that str is needed because
        # xarray stores the dimensions as unicode and not as a python string
        cmor_time_dim = str([dim for dim in cmor_dims if 'time' in dim][0])
        itime = cmor.axis(table_entry = cmor_time_dim, units=user_tab['#time_axis_origin'])
        axes.append(itime)

    if dr.has_z:
        # Note here that the bottom level of all files is identically 0.
        depth_coords = dr.vardata[dr.depth_var].values # depths
        # use gdep?_0 only if this is 1D (NEMO 3.4 => 1D ; NEMO4 => 3D )
        if nemo_grid['gdepw_0'].data.ndim==2:
            depth_suffix='_0'
        else:
            depth_suffix='_1d'

        # For a t-grid, the cell bounds are top and bottom interface (w-points)
        if   dr.ver_stagger == 'w':
            cell_bounds = np.append(0.,nemo_grid['gdept'+depth_suffix][0,:-1].copy())
        elif dr.ver_stagger == 't':
            cell_bounds = np.append(0.,nemo_grid['gdepw'+depth_suffix][0,1:].copy())
        idep = cmor.axis(table_entry='depth_coord',
                         units='m', coord_vals=depth_coords,
                         cell_bounds=cell_bounds)
    if 'iceband' in cmor_dims:
        # ice variables with iceband are treated as "2d" fields, but with a 3rd dimension that is not "depth". 
        # The iceband dimension is added here after "time" and before "grid_id".
        jpl = int(nemo_grid.attrs['jpl'])
        hi_max=nemo_grid['hi_max'].values.squeeze()
        hi_mean=nemo_grid['hi_mean'].values.squeeze()
        cell_bounds = np.append(0.,hi_max[:jpl].copy())
        axes.append(cmor.axis(table_entry='iceband', coord_vals = hi_mean[:jpl], units = "m",
                         cell_bounds=cell_bounds))

    if 'oplayer4' in cmor_dims:
        #Hardcoding oplayer4 for now for simplicity. 
        #Consider if other types of ocean axes can be treated the same way and generalize if so
        #First, get the layer values and bounds from the coordinates table:
        layer_vals = [ float(val) for val in coord_tab['axis_entry']['oplayer4']['requested'] ]
        layer_bnds = [ float(val) for val in coord_tab['axis_entry']['oplayer4']['requested_bounds'] ]
        #The requested bounds has to twice the length or length + 1 of requested values
        if len(layer_bnds) == 2*len(layer_vals):
            #Reshape layer_bnds as a 2-D list
            bnds_tmp = []
            for i in range(len(layer_vals)):
                bnds_tmp.append( [layer_bnds[2*i], layer_bnds[2*i+1]] )
            layer_bnds = bnds_tmp
        elif len(layer_bnds) == len(layer_vals) + 1:
            #1-D list is fine in this case
            pass
        else:
            raise Exception('"requested_bounds" for "oplayer4" do not have the correct size for "requested" values. "requested_bounds" must either be: 1) twice the length of "requested", or 2) 1 entry longer than "requested" (if data is contiguous)')
        #check that the values of the incoming data match the coordinate table definition
        incoming_dtype = dr.vardata[cccvar]['oplayer4'].values.dtype  #make sure that we match the data type for the comparison
        comp_to_coord_table = dr.vardata[cccvar]['oplayer4'].values == np.array(layer_vals, dtype=incoming_dtype)
        if not comp_to_coord_table.all():
            raise Exception(f'Values for oplayer4 axis ({dr.vardata[cccvar]["oplayer4"].values}) do not match requested values of ({layer_vals})')
        #Finally, get the units:
        layer_units = coord_tab['axis_entry']['oplayer4']['units'] 
        axes.append(cmor.axis(table_entry='oplayer4', coord_vals = layer_vals, units = layer_units,
                                cell_bounds=layer_bnds))

    if   dr.field_type == '3d':
        axes.extend((idep, grid_id))
    elif dr.field_type == '2d':
        axes.append(grid_id)

    # Deal with some special cases
    if 'basin' in cmor_dims:
        basin_names = [ str(name) for name in coord_tab['axis_entry']['basin']['requested'] ]
        # if {}_coordinates.json file does not have basin:requested defined, raise an error
        if not basin_names:
            raise Exception(f'{project}_coordinate.json must have "requested" values defined for axis "basin"')
        basin_id = cmor.axis(table_entry='basin', coord_vals = basin_names, units ="")
        axes.append(basin_id)
        if dr.has_z:
            axes.append(idep)
        axes.append(latgr_id)
        # we need to redefine the dr object, without the undesired basins
        basins_to_remove = []
        for basin_mapping_name in basin_mapping.keys():
            if not basin_mapping_name in basin_names:
                basins_to_remove.append(basin_mapping[basin_mapping_name])
        dr.vardata = dr.vardata.drop_sel(basin=basins_to_remove)
    if 'oline' in cmor_dims:
        line_names = [ str(name) for name in coord_tab['axis_entry']['oline']['requested'] ]
        # check that requested line length matches the dataset
        if not len(line_names) == len(dr.vardata.line):
            raise Exception(f'Requested number of "oline" entries ({len(line_names)} entries) does not match the "line" dimension for {cccvar} ({len(dr.vardata.line)} entries)')
        axes.append(cmor.axis(table_entry='oline', coord_vals = line_names, units = ""))
    if 'siline' in cmor_dims:
        line_names = [ str(name) for name in coord_tab['axis_entry']['siline']['requested'] ]
        # check that requested line length matches the dataset
        if not len(line_names) == len(dr.vardata.line_ice):
            raise Exception(f'Requested number of "siline" entries ({len(line_names)} entries) does not match the "line" dimension for {cccvar} ({len(dr.vardata.line)} entries)')
        axes.append(cmor.axis(table_entry='siline', coord_vals = line_names, units = ""))
        
    if ccccomment == "None": ccccomment = None # needed incase a null comment was cast to a string
    if ccchistory == "None": ccchistory = None

    varid = cmor.variable(cmorvar, units, axes, positive=positive,
                          original_name=cccvar, history=ccchistory,
                          comment=ccccomment, missing_value=misval)

    if project in ['CMIP7']:
        # Apply attributes that are specific to a requested DR variable, as identified by its CMIP7 compound name.
        # (The CMIP7 CMOR tables specify attributes that are specific to branded variables, which differs from a
        # requested DR variable by not included frequency or region.)
        
        # Construct CMIP7 compound name of variable
        with open(os.path.join(cmortables_dir, cmortable), 'r') as f:
            d = json.load(f)
        var_info = d['variable_entry'][cmorvar]
        del d
        realm = var_info['modeling_realm']
        if cmorvar.count('_') != 1:
            raise ValueError(f'Unexpected {project} branded variable name: {cmorvar}')
        root_name, branding_suffix = cmorvar.split('_')
        frequency = user_tab['frequency']
        region = user_tab['region']
        cmip7_compound_name = f'{realm}.{root_name}.{branding_suffix}.{frequency}.{region}'

        print(f'Applying variable-specific attributes for {project} variable {cmip7_compound_name}')

        # Apply cell measures
        with open(os.path.join(cmortables_dir, f'{project}_cell_measures.json'), 'r') as f:
            cell_measures = json.load(f)['cell_measures']
        if cmip7_compound_name in cell_measures:
            var_cell_measures = cell_measures[cmip7_compound_name]
            cmor.set_variable_attribute(varid, 'cell_measures', 'c', var_cell_measures)

        # Apply long_name override if there is one
        with open(os.path.join(cmortables_dir, f'{project}_long_name_overrides.json'), 'r') as f:
            overrides = json.load(f)['long_name_overrides']
        if cmip7_compound_name in overrides:
            var_long_name = overrides[cmip7_compound_name]
            cmor.set_variable_attribute(varid, 'long_name', 'c', var_long_name)
    
    # Capped at 2 for CMORization (cannot exceed 2 per CMIP guidelines)
    if deflate > 0: cmor.set_deflate(varid, True, True, min([deflate,2]))

    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Do the CMOR writing
    #+++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Arguments are slightly different if we are writing a static 'fixed' field or a time-varying one
    if dr.has_t:
        # Shift the time bounds to the correct time origin and calendar
        dr.shift_time_origin( user_tab['#time_axis_origin'], user_tab['calendar'] )
        time_bounds = check_time_bounds(cmortable, dr.shifted_time, dr.shifted_time_bnds,
                                        user_tab['#time_axis_origin'], user_tab['calendar'])
        for i in range(dr.ntime):
            vardat = dr.vardata[cccvar][i,...].values
            blist=[time_bounds[i,0], time_bounds[i,1]]
            cmor.write(varid, vardat, ntimes_passed=1, time_vals=dr.shifted_time[i], time_bnds=blist)
    else:
        cmor.write(varid, dr.vardata[cccvar].values)

    # close CMOR and dataset
    cmor.close()
    return True

def strip_extra_row_cols( data, has_x, has_y, has_z, xvar = 'x', yvar = 'y', zvar = 'z', xidx = [0,361],
                          yidx = [291], zidx = [45] ):
    """
    Given an xarray object, strip out the leftmost and rightmost columns and bottom row of the data for
    2d and 3d files

    Inputs:
        data  (xarray dataset) : xarray dataset or variables
        has_x (bool)           : True if extra longitudes should be removed
        has_y (bool)           : True if extra latitude should be
        has_z (bool)           : True if extra depths should be removed
    Inputs (optional):
        NOTE: All values are set to default values for CanESM5 using the ORCA1 grid
        xvar  (str)            : Name of the zonal dimension variable
        yvar  (str)            : Name of the meridional dimension variable
        zvar  (str)            : Name of the vertical dimension variable
        xidx  (list)           : Indices to remove in the x-variable
        yidx  (list)           : Indices to remove in the y-variable
        zidx  (list)           : Indices to remove in the z-variable
    """

    # Create the dictionary of indexers to retain
    retain_idx = {}
    if has_x:
        if -1 in xidx: xidx[xidx.index(-1)] = len(data[xvar]) - 1
        retain_idx[xvar] = [ x for x in range(0,len(data[xvar])) if x not in xidx ]
    if has_y:
        if -1 in yidx: yidx[yidx.index(-1)] = len(data[yvar]) - 1
        retain_idx[yvar] = [ y for y in range(0,len(data[yvar])) if y not in yidx ]
    if has_z:
        if -1 in zidx: zidx[zidx.index(-1)] = len(data[zvar]) - 1
        retain_idx[zvar] = [ z for z in range(0,len(data[zvar])) if z not in zidx ]


    return data.isel(**retain_idx).copy()

def patch_nemo_grid(grid, domain):
    """
    Patch fields in grid object using domain object, where grid is an xarray.Dataset from
    the mesh_mask.nc file and domain is an xarray.Dataset from the domain_cfg.nc or 
    coordinates.nc file. This is necessary because in some NEMO runs, the land tiles are
    eliminated from the mesh_mask.nc file, but mesh_mask also contains important info not
    contained in domain_cfg.nc
    """

    grid_names = [ 't', 'f', 'u', 'v' ]
    fields_to_update = [ 'glam', 'gphi' ]

    for field in fields_to_update:
        for grid_name in grid_names:
            field_name = field + grid_name
            grid.update({ field_name: domain[field_name].squeeze() })

def check_time_bounds( tabname, time, time_bnds, units, calendar ):
    """
    Check that the time_counter is within the time_counter_bnds. If it is not, then for every 'time' cell measure
    OTHER than 'point' set the new time interval bound based on the frequency of the table (e.g. 'day', 'mon', 'yr')
    Inputs:
        tabname       (str)         : Name of the table (e.g. Omon)
        time          (real)        : Timestamps corresponding to the input file
        time_bnds     (1 x 2 array) : Timebounds of the given timestamp
        units         (str)         : The units of the reference calendar e.g. 'days since 1850-1-1 00:00:00'
        calendar      (str)         : The type of calendar used (e.g. '365_day')
    Output:
        time_bnds (ntime x2 array)    : Either the original time_bnds or the new valid ones
    """

    # Loop through and see if all of the time bounds are correct
    rework_time_bound = np.zeros(time.shape, dtype = bool)
    rework_time_bound[:] = True
    for t in range(len(time)):
        # Check to see if the timestamp is within the time bound
        if (time[t] >= time_bnds[t,0] and time[t] <= time_bnds[t,1]):
            rework_time_bound[t] = False
        else: # This will need to be reworked
            rework_time_bound[t] = True

    # If any of the timestamps are not within its time bound, then we need to figure out the
    # correct interval
    if any(rework_time_bound):
        print("WARNING: Time bounds invalid. Resetting to middle of the time period")
        valid_frequencies = ['day', 'mon', 'yr']
        freq = [ f for f in valid_frequencies if f in tabname ]
        if not freq:
            raise Exception('Reworking time bounds only works for day, mon, yr frequencies NOT the requested {}'.format(tab))

        # Now that we know what time period this variable should cover, we can set the time bounds in the following way:
        # Day: Hour 00 of current day and Hour 00 of next day
        # Month: Day 1 of current month and day 1 of next month (00 hour)
        # Year: Day 1 of current year and day 1 of next year (00 hour)
        for t in range(len(time)):
            year, month, day = cftime.num2date(time[t], units, calendar).timetuple()[0:3]
            if freq[0] == 'day':
                time_bnds[t,0] = cftime.date2num(cftime.datetime(year,month,day),units,calendar)
                time_bnds[t,1] = cftime.date2num(cftime.datetime(year,month,day+1),units,calendar)
            if freq[0] == 'mon':
                time_bnds[t,0] = cftime.date2num(cftime.datetime(year,month,1),units,calendar)
                time_bnds[t,1] = cftime.date2num(cftime.datetime(year,month+1,1),units,calendar)
            if freq[0] == 'yr':
                time_bnds[t,0] = cftime.date2num(cftime.datetime(year,1,1),units,calendar)
                time_bnds[t,1] = cftime.date2num(cftime.datetime(year+1,1,1),units,calendar)

    return time_bnds

if __name__ == '__main__':
    nemo_to_cmor('CMIP6_Omon.json', 'thetao', 'K', 'sc_rc2-hist_1980_2014_1m_grid_t_votemper.nc.001', 'votemper')
    #nemo_to_cmor('CMIP6_Oday.json', 'tos', 'degC', 'sc_rc2-hist_1980_2014_1d_grid_t_tos.nc.001', 'tos')
