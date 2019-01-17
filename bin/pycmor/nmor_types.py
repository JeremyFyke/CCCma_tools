"""
Module defining various types used by the NEMO portion of pycmor.
"""

import xarray as xr
import numpy as np

class nmor_var:
    """
    Given the path to a netcdf file,  deduce and store the grid information needed to
    completely define the axes/grid metatdata
    Fields:
        has_x       (bool)   : True if the variable has a longitudinal extent
        has_y       (bool)   : True if the variable has a latitudinal extent
        has_z       (bool)   : True if the variable has a depth extent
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

    depth_var   = ''
    field_type  = ''
    filename    = ''
    hor_stagger = ''
    ver_stagger = ''

    vardata = None

    def set_variable_coords( self ):
        """
        Determine various properties of a variable given and deduce the type of field that exists
        Input:
            dataset (xarray variable): Contains the data and coordinate values of the given variable
        Output:
            coord_info (dictionary) with fields:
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
        has_x = 'x' in self.dims
        if has_x: # Need to additionally check that the coordinate is more than 1 entry
            if self.dims['x'] < 2:
                self.has_x = False
        has_y = 'y' in self.dims
        if has_y: # Need to additionally check that the coordinate is more than 1 entry
            if self.dims['y'] < 2:
                self.has_y = False

        # Determine what type of variable this is (2d, 3d, x-section, y-section, timeseries)
        field_type = None
        if   has_x and has_y and not has_z:
            self.field_type = '2d'
        elif has_x and has_y and has_z:
            self.field_type = '3d'
        elif has_y and has_z:
            self.field_type = 'y-section'
        elif has_x and has_z:
            self.field_type = 'x-section'
        elif not has_x and not has_y and not has_z:
            self.field_type = 'timeseries'
        else:
            raise_error("Unknown field type")

        # Determine which grid this variable lives on
        if field_type != 'timeseries':
            if has_z :
                self.hor_stagger = deduce_horizontal_stagger(self, cccts, has_z)
                self.ver_stagger = deduce_vertical_stagger(self, cccts)
            else:
                self.hor_stagger = deduce_horizontal_stagger(self, cccts, has_z)

    def deduce_horizontal_stagger(self, filename):
        """Determine where on the horizontal grid the variable exists

           For a 2d variable, at CCCma all variables in a file exist on the same grid for the ocean
           model. For a 3d variable a second consistency check is done by ensuring that the last letter
           of the 'depth' variable denotes the same grid.

           Inputs:
               filename (str)            : The name of the 'diag' file that contains the variable

        """
        coords = vardata.coords
        stagger = dict.fromkeys( ['filename','depthname','longname'], None )
        ## First see if we can deduce the grid from the filename
        # Define the filenames corresponding to the t, u, and v points
        t_grid_names = ['grid_t', 'grid_w', 'ptrc_t', 'diad_t']
        u_grid_names = ['grid_u']
        v_grid_names = ['grid_v']
        f_grid_names = ['grid_f']

        # Check to see if the filename matches any of the known grid conventions
        for file_id in t_grid_names:
            if file_id in filename:
                stagger['filename'] = 't'
                break
        for file_id in u_grid_names:
            if file_id in filename:
                stagger['filename'] = 'u'
                break
        for file_id in v_grid_names:
            if file_id in filename:
                stagger['filename'] = 'v'
                break
        for file_id in f_grid_names:
            if file_id in filename:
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
        longnames = [ vardata[var].attrs['long_name'].lower() for var in vardata.variables 
                                                              if 'long_name' in vardata[var].attrs ]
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
            raise_error("Horizontal stagger not determined, default to t", 'WARNING')
            horizontal_stagger = 't'
        elif len(set(stagger_returns)) > 1:
            print stagger_returns
            for i in stagger:
                print i, stagger[i]
            raise_error("Horizontal stagger inconsistent between methods")
        else: # All the methods are consistent
            self.hor_stagger = stagger_returns[0]

    def deduce_vertical_stagger(self, filename):
        """
        Determines on which point of the vertical grid the variable lives

           Inputs:
               variable (xarray variable) : Contains all the coordinates of the given file
                                          : Note that this assumes one variable per file
           Outputs:
               vertical_stagger   (str)   : Point on the vertical grid, possible values t, w 
        """
        coords = variable.coords
        # Only depthw is defined at the interface
        if 'depthw' in coords:
            self.vertical_stagger = 'w'
        else:
            self.vertical_stagger = 't'

    def apply_mask(self, nemo_grid, misval = -1.e20):
        """
        Figure out which mask to use and set masked places to misval
        Inputs:
            self                (nmor_self)    : nmor selfiable that has already been loaded
            nemo_grid          (xarray data) : Contains nemo grid from mesh_mask file
            misval             (real)        : Missing value to use for masked fields
        Outputs:
            self_masked         (real)        : Array with masked value set to misval
        """
        if   self[field_type] == 'timeseries':
            return self
        elif self[field_type] in ['x-section', 'y-section']:
            # We don't have a good way to deal with this other than assuming that 0. is a missing value
            return np.where( self == 0., misval, self )
        elif self[field_type] == '2d':
            if   self[hor_stagger] == 't':
                mask = nemo_grid['tmask'][0,0,...]
            elif self[hor_stagger] == 'u':
                mask = nemo_grid['umask'][0,0,...]
            elif self[hor_stagger] == 'v':
                mask = nemo_grid['vmask'][0,0,...]
        elif self[field_type] == '3d':
            if   self[hor_stagger] == 't':
                mask = nemo_grid['tmask'][0,...]
            elif self[hor_stagger] == 'u':
                mask = nemo_grid['umask'][0,...]
            elif self[hor_stagger] == 'v':
                mask = nemo_grid['vmask'][0,...]

        self.vardata[self.cccvar] = self.vardata[self.cccvar].where( mask )

    def __init__(self, filename, cccvar):
        """
        As part of the initialization set the filename, load the data, and set all the coordinate info needed

        """
        self.filename = filename
        self.cccvar   = cccvar
        self.vardata  = xarray.open_dataset(filename, decode_times = False)
        self.set_variable_coords()
