"""
Module defining various types used by the NEMO portion of pycmor.
"""

import xarray as xr
import numpy as np
import cftime

class nmor_var( object ):
    """
    Given the path to a netcdf file,  deduce and store the grid information needed to
    completely define the axes/grid metatdata
    Fields:
        has_x       (bool)   : True if the variable has a longitudinal extent
        has_y       (bool)   : True if the variable has a latitudinal extent
        has_z       (bool)   : True if the variable has a depth extent
        has_t       (bool)   : True if the variable has a time extent
        is_bgc      (bool)   : True if it's an ocean bgc variable (found in btrc or diad file)
        cccvar      (str)    : Name of the variable as it comes out of a CCCma model
        depth_var   (str)    : Name of the depth variable
        field_type  (str)    : The general calss of variable (2d, 3d, basin, strait, timeseries, etc)
        filename    (str)    : Filename where the variable is stored
        hor_stagger (char)   : Which of the horizontal staggered grids the variable 'lives' on
        ver_stagger (char)   : Which of the vertical staggered grids the variable 'lives' on
        vardata     (xarray) : xarray dataset or variable (assigned on construction)

    """
    # Set initial values for all of attributes of this class
    has_x = False
    has_y = False
    has_z = False
    has_t = False
    is_bgc = False

    depth_var   = ''
    field_type  = ''
    filename    = ''
    hor_stagger = ''
    ver_stagger = ''

    vardata = None
    ntime = 0

    def __init__(self, vardata, filename, cccvar, cmor_dims):
        """
        As part of the initialization set the filename, load the data, and set all the coordinate info needed
        Inputs:
            vardata  (xr.dataset) : The dataset containing data from a previous call to xr.open_dataset
            filename (str)        : The filename containing this variable
            cccvar   (str)        : The 'CCCma' name for this variable
            cmor_dims (list)      : A list containing all the CMOR-specified dimensions
        """
        self.filename = filename
        self.cccvar   = cccvar
        self.vardata  = vardata
        self.set_variable_coords(cmor_dims)

    def __repr__(self):
        print("has_x: {} has_y: {} has_z: {} has_t: {} is_bgc: {}".format(self.has_x, self.has_y, self.has_z, self.has_t, self.is_bgc))
        print("depth_var: {} field_type: {} filename: {} hor_stagger: {} ver_stagger: {}".format(self.depth_var, self.field_type, self.filename, self.hor_stagger, self.ver_stagger))
        print(self.vardata)

        return "Contents of nnmor_var"


    def set_variable_coords( self, cmor_dims ):
        """
        Determine various properties of a variable given and deduce the type of field that exists
        Input:
           cmor_dims (list) : Contains all the CMOR-specified dimensions 
        Output:
           modifies nmor_var types in-place
        """
        # Determine whether the variable has a vertical dimension by searching to see if a coordinate
        # with 'depth' in the name exists
        for coord in self.vardata.coords:
            if 'depth' in coord or 'z' in coord:
                self.has_z = True
                self.depth_var = coord
                break

        # Check for existence of x and y to determine whether the variable has a longitudinal
        # and/or latitudinal extent
        self.has_x = 'x' in self.vardata.dims
        if self.has_x: # Need to additionally check that the coordinate is more than 1 entry
            if self.vardata.sizes['x'] < 2:
                self.has_x = False
        self.has_y = 'y' in self.vardata.dims
        if self.has_y: # Need to additionally check that the coordinate is more than 1 entry
            if self.vardata.sizes['y'] < 2:
                self.has_y = False

        # Check CMOR-dims to see if this variable should have a time dimension
        self.has_t = any([True for dim in cmor_dims if 'time' in dim])
        if self.has_t and 'time_counter' not in self.vardata.coords:
            raise Exception(f"Time dimension specified in CMOR dims but not found in variable {self.cccvar}")
        if self.has_t: # Store the number of time variables
            self.ntime = len(self.vardata.time_counter.values)
        else: # Remove the time_counter dimension
            if 'time_counter' in self.vardata.coords:
                self.vardata = self.vardata.squeeze('time_counter')

        # Determine what type of variable this is (2d, 3d, x-section, y-section, timeseries, static)
        field_type = None
        if   self.has_x and self.has_y and not self.has_z:
            self.field_type = '2d'
        elif self.has_x and self.has_y and self.has_z:
            self.field_type = '3d'
        elif self.has_y and self.has_z:
            self.field_type = 'y-section'
        elif self.has_x and self.has_z:
            self.field_type = 'x-section'
        elif not self.has_x and not self.has_y and not self.has_z:
            self.field_type = 'timeseries'
        elif 'basin' in cmor_dims:
            self.field_type = 'basin'
        else:
            raise Exception("Ocean variable is not 2d, 3d, y-section, x-section, or timeseries")

        # Determine which grid this variable lives on
        if self.field_type not in ['timeseries', 'basin']:
            if self.has_z :
                self.deduce_horizontal_stagger()
                self.deduce_vertical_stagger()
            else:
                self.deduce_horizontal_stagger()

    def deduce_horizontal_stagger(self):
        """Determine where on the horizontal grid the variable exists

           For a 2d variable, at CCCma all variables in a file exist on the same grid for the ocean
           model. For a 3d variable a second consistency check is done by ensuring that the last letter
           of the 'depth' variable denotes the same grid.

        """
        coords = self.vardata.coords
        stagger = dict.fromkeys( ['filename','depthname','longname'], None )
        ## First see if we can deduce the grid from the filename
        # Define the filenames corresponding to the t, u, and v points
        t_grid_names = ['grid_t', 'grid_w']
        tbgc_grid_names = ['ptrc_t','btrc_t', 'diad_t'] # include both ptrc and btrc for consistency across branches (ptrc are for CanESM5.1/NEMO3.4 and btrc are for CanESM6/NEMO4.2)
        u_grid_names = ['grid_u']
        v_grid_names = ['grid_v']
        f_grid_names = ['grid_f']

        # Check to see if the filename matches any of the known grid conventions
        for file_id in t_grid_names:
            if file_id in self.filename:
                stagger['filename'] = 't'
                break
        for file_id in tbgc_grid_names:
            if file_id in self.filename:
                stagger['filename'] = 't'
                if self.cccvar not in ['cfc11','cfc12','sf6']:
                    self.is_bgc = True
                break
        for file_id in u_grid_names:
            if file_id in self.filename:
                stagger['filename'] = 'u'
                break
        for file_id in v_grid_names:
            if file_id in self.filename:
                stagger['filename'] = 'v'
                break
        for file_id in f_grid_names:
            if file_id in self.filename:
                stagger['filename'] = 'f'
                break
        ## If a 3d variable, try to determine stagger from the name of the depth variable
        depth_names = ['deptht','depthu','depthv','depthw']
        if self.has_z:
            for depth_name in depth_names:
                if depth_name in coords:
                    stagger['depthname'] = depth_name[-1]
                    # depthw seems like it always corresponds to the horizontal t-point
                    if stagger['depthname'] == 'w':
                        stagger['depthname'] = 't'
                    break

        ## Lastly check to see if we can figure out the stagger from the long name of the variable
        longnames = [ self.vardata[var].attrs['long_name'].lower() for var in self.vardata.variables
                                                                   if 'long_name' in self.vardata[var].attrs ]
        u_keywords = ['eastward',  'i-axis', 'u point']
        v_keywords = ['northward', 'j-axis', 'v point']
        for longname in longnames:
            if any( [ key in longname for key in u_keywords ] ):
                stagger['longname'] = 'u'
            if any( [ key in longname for key in v_keywords ] ):
                stagger['longname'] = 'v'

        # Return any of the staggering methods that are not none and then do some sanity checking
        stagger_returns = [ stagger[stagger_name] for stagger_name in stagger if stagger[stagger_name] is not None ]
        if len( stagger_returns ) == 0:
            self.hor_stagger = 't'
            return
        elif len(set(stagger_returns)) > 1:
            print(stagger_returns)
            for i in stagger:
                print(i, stagger[i])
            raise Exception("Horizontal stagger inconsistent between methods")
        else: # All the methods are consistent
            self.hor_stagger = stagger_returns[0]

    def deduce_vertical_stagger(self):
        """
        Determines on which point of the vertical grid the variable lives

           Inputs:
               variable (xarray variable) : Contains all the coordinates of the given file
                                          : Note that this assumes one variable per file
           Outputs:
               vertical_stagger   (str)   : Point on the vertical grid, possible values t, w
        """
        coords = self.vardata.coords
        # Only depthw is defined at the interface
        if 'depthw' in coords:
            self.ver_stagger = 'w'
        else:
            self.ver_stagger = 't'

    def apply_mask(self, nemo_grid, misval):
        """
        Figure out which mask to use. For time-varying fields, store the mask
        and missing value for later per-chunk application (apply_mask_to_chunk)
        instead of eagerly masking the whole time series via .where(), which
        forces two full-series-sized arrays into memory at once.
        """
        self.misval = misval
        self.mask_values = None  # only set below for time-varying 2d/3d fields

        if self.field_type in ['timeseries', 'basin'] or self.cccvar == "basin":
            return self
        elif self.cccvar == "sftof":  # static field, small — fine to mask eagerly
            mask = nemo_grid['tmask'][0,0,...]
            self.vardata[self.cccvar] = self.vardata[self.cccvar].where( mask.values, 0. )
            return self
        elif self.field_type in ['x-section', 'y-section']:
            return np.where( self == 0., misval, self )
        elif self.field_type == '2d':
            if   self.hor_stagger == 't' and not self.is_bgc:
                mask = nemo_grid['tmask'][0,0,...]
            elif self.hor_stagger == 't' and self.is_bgc:
                mask = nemo_grid['tmask_bgc_closea'][0,0,...]
            elif self.hor_stagger == 'u':
                mask = nemo_grid['umask'][0,0,...]
            elif self.hor_stagger == 'v':
                mask = nemo_grid['vmask'][0,0,...]
            elif self.hor_stagger == 'f':
                mask = nemo_grid['fmask'][0,0,...]
        elif self.field_type == '3d':
            nz = len(self.vardata[self.depth_var])
            if   self.hor_stagger == 't' and not self.is_bgc:
                mask = nemo_grid['tmask'][0,:nz,...]
            elif self.hor_stagger == 't' and self.is_bgc: # Adding bgc tmask to mask out Caspian Sea
                mask = nemo_grid['tmask_bgc_closea'][0,:nz,...]
            elif self.hor_stagger == 'u':
                mask = nemo_grid['umask'][0,:nz,...]
            elif self.hor_stagger == 'v':
                mask = nemo_grid['vmask'][0,:nz,...]
            elif self.hor_stagger == 'f':
                mask = nemo_grid['fmask'][0,:nz,...]

        if not self.has_t:
            # Static fields are small enough to mask eagerly, same as before
            mask = mask.squeeze()
            self.vardata[self.cccvar] = self.vardata[self.cccvar].where( mask.values, misval )
        else:
            # Time-varying fields assign mask here, but defer to per-chunk masking in the write loop
            # in nmor.py
            # TODO: keeping `mask_values` mutable like this isn't ideal.
            # However, this seems to be the inteded design behind this nmor_var type
            # class. Noting here that putting all of this into a class is needlessly complex,
            # and should rather be handled by individual functions that are called/orchestrated
            # by a main function.
            self.mask_values = mask.squeeze().values

    def apply_mask_to_chunk(self, chunk):
        """
        Apply the mask from apply_mask() to a single in-memory chunk with shape
        (ntimes_in_chunk, [z,] y, x). No-op if apply_mask() didn't set a
        time-varying mask (timeseries/basin/sftof/static fields).
        """
        chunk = np.asarray(chunk)
        if self.mask_values is None:
            return chunk
        return np.where(self.mask_values, chunk, np.asarray(self.misval, dtype=chunk.dtype))

    # See the docs directory for how these vertices are calculated
    def calc_vertices(self, grid):
        """Returns the longitude and latitude of the corners of each grid cell on the T-, U-, V- or F-grids
    
    
        Auto-detect the type of north fold boundary condition (l_NFold) based on
        remarkable points of the T- and F-grids. Assumes cyclic east-west boundary
        (l_Iperio=.true.) to determine the vertices of the rightmost and leftmost
        columns of the grid. Asssume that "grid" provides data on the inner domain
        only; no-halo points.
    
        See ncconv/docs for a more detailed description and Appendix E on North
        Pole Folding in NEMO 4.2.0 manual
    
        Inputs:
            grid (xarray data) : contains all the model metrics, usually a 'mesh_mask' file 
        """

        # Set the correct name for the lat/lon variable to use
        lat_varname = 'gphi'
        lon_varname = 'glam'

        # coordinate of the grid points
        center_lon = np.array(grid[lon_varname+self.hor_stagger]).squeeze()
        center_lat = np.array(grid[lat_varname+self.hor_stagger]).squeeze()

        nlat, nlon = center_lat.shape
        nvert = 4

        # Determine the north fold type based on remarkable points of the F- and T-grids (inner domain)
        ipivot  = int(nlon / 2)
        latT = np.array(grid[lat_varname+'t']).squeeze()
        lonT = np.array(grid[lon_varname+'t']).squeeze()
        latF = np.array(grid[lat_varname+'f']).squeeze()
        lonF = np.array(grid[lon_varname+'f']).squeeze()

        if np.all((lonF[-1, :ipivot-1] == np.flip(lonF[-1, ipivot:-1])) & (latF[-1, :ipivot-1] == np.flip(latF[-1, ipivot:-1]))):
            north_fold_type = 'F-fold'
        elif np.all((lonT[-1, 1:ipivot] == np.flip(lonT[-1, ipivot+1:])) & (latT[-1, 1:ipivot] == np.flip(latT[-1, ipivot+1:]))):
            north_fold_type = 'T-fold'
        else:
            raise ValueError('North Pole folding type not recognized (any halo points?)')

        # Associate the lon and lat varname with the corner of the grid cells
        if self.hor_stagger == 't':
            lat_varname += 'f'
            lon_varname += 'f'
        elif self.hor_stagger == 'u':
            lat_varname += 'v'
            lon_varname += 'v'
        elif self.hor_stagger == 'v':
            lat_varname += 'u'
            lon_varname += 'u'
        elif self.hor_stagger == 'f':
            lat_varname += 't'
            lon_varname += 't'
        else:
            raise ValueError(f'Undefined horizontal stagger type; should be "t", "f", "u" or "v" but not "{self.hor_stagger}"')

        # coordinate of the vertices
        corner_lat = np.array(grid[lat_varname]).squeeze()
        corner_lon = np.array(grid[lon_varname]).squeeze()

        # Extend the vertex grid to capture all four corners of the grid cells.
        lon_extended = np.full((nlat + 1, nlon + 1), np.nan)
        lat_extended = np.full((nlat + 1, nlon + 1), np.nan)

        if self.hor_stagger == 't':
            # T-points have their vertices on the F-grid
            lon_extended[1:, 1:] = corner_lon
            lat_extended[1:, 1:] = corner_lat

            # Extend south border
            lon_extended[0, :-1] = corner_lon[0, :] - 2 * (corner_lon[0, :] - center_lon[0, :])
            lat_extended[0, :-1] = corner_lat[0, :] - 2 * (corner_lat[0, :] - center_lat[0, :])
            lat_extended[0, lat_extended[0, :] < -90] = -90

            # east-west periodicity
            lon_extended[1:, 0] = lon_extended[1:, -1]
            lat_extended[1:, 0] = lat_extended[1:, -1]

            lon_extended[0, -1] = lon_extended[0, 0]
            lat_extended[0, -1] = lat_extended[0, 0]

        elif self.hor_stagger == 'u':
            # U-points have their vertices on the V-grid
            lon_extended[1:, :-1] = corner_lon
            lat_extended[1:, :-1] = corner_lat

            # Extend south border
            lon_extended[0, 1:] = corner_lon[0, :] - 2 * (corner_lon[0, :] - center_lon[0, :])
            lat_extended[0, 1:] = corner_lat[0, :] - 2 * (corner_lat[0, :] - center_lat[0, :])
            lat_extended[0, lat_extended[0, :] < -90] = -90

            # east-west periodicity
            lon_extended[1:, -1] = lon_extended[1:, 0]
            lat_extended[1:, -1] = lat_extended[1:, 0]

            lon_extended[0, 0] = lon_extended[0, -1]
            lat_extended[0, 0] = lat_extended[0, -1]

        elif self.hor_stagger == 'v':
            # V-points have their vertices on the U-grid
            lon_extended[:-1, 1:] = corner_lon
            lat_extended[:-1, 1:] = corner_lat

            if north_fold_type == 'F-fold':
                # extend top row westward to handle north fold
                corner_lon_halo_left = np.hstack([corner_lon[-1, -1], corner_lon[-1, :]])
                corner_lat_halo_left = np.hstack([corner_lat[-1, -1], corner_lat[-1, :]])

                lon_extended[-1, :] = corner_lon_halo_left[::-1]
                lat_extended[-1, :] = corner_lat_halo_left[::-1]
            elif north_fold_type == 'T-fold':
                lon_extended[-1, :] = np.hstack([corner_lon[-2, 0], corner_lon[-2, ::-1]])
                lat_extended[-1, :] = np.hstack([corner_lat[-2, 0], corner_lat[-2, ::-1]])

            # east-west periodicity
            lon_extended[:-1, 0] = lon_extended[:-1, -1]
            lat_extended[:-1, 0] = lat_extended[:-1, -1]

        elif self.hor_stagger == 'f':
            # F-points have their vertices on the T-grid
            lon_extended[:-1, :-1] = corner_lon
            lat_extended[:-1, :-1] = corner_lat

            if north_fold_type == 'F-fold':
                lon_extended[-1, :] = np.hstack([corner_lon[-1, ::-1], corner_lon[-1, 0]])
                lat_extended[-1, :] = np.hstack([corner_lat[-1, ::-1], corner_lat[-1, 0]])
            elif north_fold_type == 'T-fold':
                # extend top row eastward to handle north fold
                corner_lon_halo_right = np.hstack([corner_lon[-2, :], corner_lon[-2, 0]])
                corner_lat_halo_right = np.hstack([corner_lat[-2, :], corner_lat[-2, 0]])

                lon_extended[-1, :] = corner_lon_halo_right[::-1]
                lat_extended[-1, :] = corner_lat_halo_right[::-1]

            # east-west periodicity
            lon_extended[:-1, -1] = lon_extended[:-1, 0]
            lat_extended[:-1, -1] = lat_extended[:-1, 0]

        # Reshape extended 2D coordinate arrays into (nlat,nlon,4)
        vertices_lat = np.full((nlat, nlon, nvert), np.nan)
        vertices_lon = np.full((nlat, nlon, nvert), np.nan)

        vertices_lon[:,:,0] = lon_extended[:-1, :-1]
        vertices_lat[:,:,0] = lat_extended[:-1, :-1]

        vertices_lon[:,:,1] = lon_extended[:-1, 1:]
        vertices_lat[:,:,1] = lat_extended[:-1, 1:]

        vertices_lon[:,:,2] = lon_extended[1:, 1:]
        vertices_lat[:,:,2] = lat_extended[1:, 1:]

        vertices_lon[:,:,3] = lon_extended[1:, :-1]
        vertices_lat[:,:,3] = lat_extended[1:, :-1]

        # Ensure that the arrays are full (no NaNs)
        if np.any(np.isnan(vertices_lat)) or np.any(np.isnan(vertices_lon)):
            raise ValueError('Vertices contain NaNs; this should not happen')

        return vertices_lat, vertices_lon


    def calc_lat_bnds( self ):
        """
        Calculate the latitude bounds given a vector of latitudes. The south bound is calculated as halfway between
        the current latitude and the south cell. The north bound is halfway between the current latitude and the north
        cell.
        """

        lat = self.vardata.nav_lat
        assert len(lat.shape) == 1, "nav_lat should only be one dimension if the field is not 2d"
        nlat = len(lat)
        cell_bnds = np.zeros((nlat,2))
        # Do interior cells first
        for i in range(1,nlat-1):
            cell_bnds[i,0] = 0.5*(lat[i-1]+lat[i])
            cell_bnds[i,1] = 0.5*(lat[i+1]+lat[i])
        # Now do the southern boundary
        dy = 0.5*(lat[0]+lat[1])-lat[0]
        cell_bnds[0,0] = lat[0] - dy
        cell_bnds[0,1] = 0.5*(lat[0]+lat[1])
        # Now do the northern boundary
        dy = lat[-1] - 0.5*(lat[-1]+lat[-2])
        cell_bnds[-1,0] = lat[-1] + dy
        cell_bnds[-1,1] = 0.5*(lat[-1]+lat[-2])

        return cell_bnds

    def shift_time_origin( self, new_units, new_calendar ):
        """
        Sets a new time variable within this nmor_var type that that corresponds to a given time origin and calendar
        Inputs:
            new_units (str) : The units of the reference calendar e.g. 'days since 1850-1-1 00:00:00'
            new_calendar  (str) : The type of calendar used (e.g. '365_day')
            Note: Both of these arguments need to be parseable by cftime
        Outputs:
            self.shifted_time        (ntime array)     !< The actual timestamps in the units and calendar
                                                       !! defined by the inputs
            self.shifted_time_bounds (ntime x 2 array) !< The timebounds in the units and calendar defined
                                                       !! by the inputs
        """
        original_units    = self.vardata['time_counter'].units
        original_calendar = self.vardata['time_counter'].calendar

        # First convert to a cftime datetime object, then convert back into an actual number
        self.shifted_time = cftime.date2num(
                cftime.num2date(self.vardata['time_counter'], original_units, original_calendar),
                new_units, new_calendar)
        # Do the same for the time bounds
        if 'time_counter_bounds' in self.vardata.keys():
            time_bounds = self.vardata['time_counter_bounds']
        elif 'time_counter_bnds' in self.vardata.keys():
            time_bounds = self.vardata['time_counter_bnds']
        else:
            raise KeyError('Time counter bounds ("time_counter_bounds" or "time_counter_bnds") not found in {}'.format(self.vardata))


        # Do the same kind of conversion as self.shifted_time but for the time bounds
        self.shifted_time_bnds = cftime.date2num(
                cftime.num2date(time_bounds, original_units, original_calendar),
                new_units, new_calendar)
