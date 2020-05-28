module grid_info

  private

  public :: nlon, nlat, nlev, lon, lat, lev, lon_bnds, lat_bnds, lev_bnds
  public :: alev, alev_bnds, blev, blev_bnds
  public :: define_grid
  public :: ndims
  public :: usr_lon, usr_lat
  public :: usr_lon_bnds, usr_lat_bnds

  !--- Coordinate arrays
  real(kind=8), allocatable :: lon(:), lat(:), lev(:)
  real(kind=8), allocatable :: usr_lon(:), usr_lat(:)
  real(kind=8), allocatable :: usr_lon_bnds(:), usr_lat_bnds(:)
  real(kind=8), allocatable :: lon_bnds(:), lat_bnds(:), lev_bnds(:)
  real(kind=8), allocatable :: alev(:), alev_bnds(:)
  real(kind=8), allocatable :: blev(:), blev_bnds(:)
  integer :: nlon=-1, nlat=-1, nlev=-1, ndims=-1

  logical :: use_X=.false., use_Y=.false., use_Z=.false.

  !--- Default set of pressure levels (hPa)
  integer, parameter :: nplev_def = 37
  real(kind=8), dimension(nplev_def), parameter :: plev_def = &
    (/  1,    2,    3,    5,    7,  10,   20,   30,   50,   70,  &
      100,  125,  150,  175,  200, 225,  250,  300,  350,  400,  &
      450,  500,  550,  600,  650, 700,  750,  775,  800,  825,  &
      850,  875,  900,  925,  950, 975, 1000 /)

  contains

  subroutine define_grid(var)
    !--- Define horizontal and vertical output grid

    use nccrip_params, only : verbose
    use nccrip_params, only : use_cmor
    use nccrip_params, only : with_degenerate_dims
    use nccrip_params, only : grid_type
    use nccrip_params, only : remove_cyclic_lon
    use nccrip_params, only : usr_lev, usr_nlev
    use nccrip_params, only : usr_plev, usr_nplev
    use crec_subs, only : crec_t, cvar_t, print_cvar_t
    use ccc_subs, only : atm_coords, model_levels, ocn_coords
    use ccc_subs, only : get_ocn_grid_size
    use strings, only : tolower

    implicit none

    type (cvar_t) :: var

    !--- local
    integer :: nx, ny, nz, ix, iy, iz, vbmax
    real(kind=8) :: dx, dy, dz
    real(kind=8), allocatable :: lon_desc(:), lon_bnds_desc(:)

    logical :: is2d, is3d, found
    integer :: nlon_desc, nlat_desc
    real(kind=8), allocatable :: mlev(:), mlev_bnds(:)
    real, allocatable :: plev_real(:)
    integer, allocatable :: xlev(:)
    character(len=8) :: str8
    character(len=32) :: strng
    type (crec_t), pointer :: current, next

    !--- vbmax sets a value for verbose, above which this subroutine will
    !--- write diagnostic messages to stdout
    vbmax=5

    if ( .not.associated(var%rec) ) then
      write(6,'(a)')'define_grid: No associated internal record for this variable.'
      call print_cvar_t(var)
      call abort
    endif

    if ( .not.associated(var%lev) ) then
      write(6,'(3a)')'define_grid: Level array for the variable --> ', &
        var%rec%name,' <-- is not defined.'
      call print_cvar_t(var)
      call abort
    endif

    if (verbose.gt.vbmax) then
      write(6,'(a)')' '
      write(6,'(a)')'################################'
      write(6,'(a)')'grid_info: Incomming variable'
      call print_cvar_t(var)
    endif

    if (var%rec%kind.eq."ZONL") then
      nx = var%rec%ibuf(6)
      ny = var%rec%ibuf(5)
    else
      nx = var%rec%ibuf(5)
      ny = var%rec%ibuf(6)
    endif
    nz = var%nlev

    !--- The number of dimension will be the number of spatial coordinates that
    !--- contain more than 1 element unless degenerate dimensions are to be
    !--- written to the output netcdf file
    if ( with_degenerate_dims ) then
      ndims = count( (/ nx, ny, nz /) .gt. 0 )
      use_X = nx.gt.0
      use_Y = ny.gt.0
      use_Z = nz.gt.0
    else
      ndims = count( (/ nx, ny, nz  /) .gt. 1 )
      use_X = nx.gt.1
      use_Y = ny.gt.1
      use_Z = nz.gt.1
    endif

    !--- Associate this info with the current variable
    var%ndims = ndims
    var%use_X = use_X
    var%use_Y = use_Y
    var%use_Z = use_Z

    if (verbose.gt.vbmax) then
      write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'define_grid: ',var%rec%ibuf(1:8)
      write(6,'(a,3i6)')'define_grid: nx,ny,nz ',nx,ny,nz
      write(6,'(a,i3)')'define_grid: ndims = ',ndims
    endif

    if (nx.eq.1 .and. ny.eq.1 .and. nz.eq.1) then
      !--- Special case for a scalar
      nlon=nx
      nlat=ny
      nlev=nz
      if ( allocated(lon) ) deallocate(lon)
      if ( allocated(lat) ) deallocate(lat)
      if ( allocated(lev) ) deallocate(lev)
      if ( allocated(lon_bnds) ) deallocate(lon_bnds)
      if ( allocated(lat_bnds) ) deallocate(lat_bnds)
      if ( allocated(lev_bnds) ) deallocate(lev_bnds)
      allocate( lon(nlon), lat(nlat), lev(nlev) )
      allocate( lon_bnds(nlon+1), lat_bnds(nlat+1), lev_bnds(nlev+1) )

      lon(1) = 0.d0
      lat(1) = 0.d0
      lev(1) = 0.d0
      lon_bnds(1:2) = (/ -1.d0, 1.d0 /)
      lat_bnds(1:2) = (/ -1.d0, 1.d0 /)
      lev_bnds(1:2) = (/ -1.d0, 1.d0 /)

!xxx      ndims = 1
!xxx      use_X = .true.
!xxx      if (use_cmor) use_X = .false.
      ndims = 0
      use_X = .false.
      use_Y = .false.
      use_Z = .false.

      !--- Associate this info with the current variable
      var%ndims = ndims
      var%use_X = use_X
      var%use_Y = use_Y
      var%use_Z = use_Z

      if (verbose.gt.vbmax) then
        write(6,'(3(a,i3))')'define_grid: nlon=',nlon,'  nlat=',nlat,'  nlev=',nlev
        write(6,'(a,i2,3(a,l1))') 'define_grid: ndims=',var%ndims, &
          '  use_X= ',var%use_X,'  use_Y= ',var%use_Y,'  use_Z= ',var%use_Z
      endif

      return
    endif

    if ( var%rec%kind .eq. "DATA" ) then
      !--- DATA records are 1 dimensional of length nx

      !--- If there are multiple records then the DATA length for each record
      !--- can vary, use the max of these lengths for nx
      nx = var%rec%ibuf(5)
      ny = var%rec%ibuf(6)
      current => var%rec
      do while ( associated(current) )
        if ( .not.associated(current%ibuf) ) then
          write(6,'(3a)')'define_grid: The internal ibuf label for --> ', &
            current%name,' <-- is not defined.'
          call abort
        endif
        if ( current%ibuf(5) .gt. nx ) nx = current%ibuf(5)
        current => current%next
      enddo

      ndims = count( (/ nx, ny, nz /) .gt. 1 )
      use_X = nx.gt.1
      use_Y = ny.gt.1
      use_Z = nz.gt.1

      !--- Associate this info with the current variable
      var%ndims = ndims
      var%use_X = use_X
      var%use_Y = use_Y
      var%use_Z = use_Z

      nlon=nx
      nlat=ny
      nlev=nz
      if ( allocated(lon) ) deallocate(lon)
      if ( allocated(lat) ) deallocate(lat)
      if ( allocated(lev) ) deallocate(lev)
      if ( allocated(lon_bnds) ) deallocate(lon_bnds)
      if ( allocated(lat_bnds) ) deallocate(lat_bnds)
      if ( allocated(lev_bnds) ) deallocate(lev_bnds)
      allocate( lon(nlon), lat(nlat), lev(nlev) )
      allocate( lon_bnds(nlon+1), lat_bnds(nlat+1), lev_bnds(nlev+1) )

      !--- Use index values for the X and Z dimensions
      lon(1:nx) = (/ (ix, ix=1,nx) /)
      lat(:) = 0.d0
      lev(1:nz) = (/ (iz, iz=1,nz) /)

      lon_bnds(1) = 0.5d0
      lon_bnds(2:nx+1) = lon(1:nx) + 0.5d0
      lat_bnds(1:2) = (/ -1.d0, 1.d0 /)
      lev_bnds(1) = 0.5d0
      lev_bnds(2:nz+1) = lev(1:nz) + 0.5d0

      if (verbose.gt.vbmax) then
        write(6,'(3(a,i3))')'define_grid: nlon=',nlon,'  nlat=',nlat,'  nlev=',nlev
        write(6,'(a,i2,3(a,l1))') 'define_grid: ndims=',var%ndims, &
          '  use_X= ',var%use_X,'  use_Y= ',var%use_Y,'  use_Z= ',var%use_Z
      endif

      return
    endif

!xxx    if ( var%rec%kind .eq. "TIME" ) then
!xxx      !--- TIME records will have no spatial dimensions
!xxx
!xxx      nlon=1
!xxx      nlat=1
!xxx      nlev=1
!xxx      if ( allocated(lon) ) deallocate(lon)
!xxx      if ( allocated(lat) ) deallocate(lat)
!xxx      if ( allocated(lev) ) deallocate(lev)
!xxx      if ( allocated(lon_bnds) ) deallocate(lon_bnds)
!xxx      if ( allocated(lat_bnds) ) deallocate(lat_bnds)
!xxx      if ( allocated(lev_bnds) ) deallocate(lev_bnds)
!xxx      allocate( lon(nlon), lat(nlat), lev(nlev) )
!xxx      allocate( lon_bnds(nlon+1), lat_bnds(nlat+1), lev_bnds(nlev+1) )
!xxx
!xxx      lon(1) = 0.d0
!xxx      lat(1) = 0.d0
!xxx      lev(1) = 0.d0
!xxx      lon_bnds(1:2) = (/ -1.d0, 1.d0 /)
!xxx      lat_bnds(1:2) = (/ -1.d0, 1.d0 /)
!xxx      lev_bnds(1:2) = (/ -1.d0, 1.d0 /)
!xxx
!xxx      ndims = 0
!xxx      use_X = .false.
!xxx      use_Y = .false.
!xxx      use_Z = .false.
!xxx
!xxx      !--- Associate this info with the current variable
!xxx      var%ndims = ndims
!xxx      var%use_X = use_X
!xxx      var%use_Y = use_Y
!xxx      var%use_Z = use_Z
!xxx
!xxx      if (verbose.gt.vbmax) then
!xxx        write(6,'(3(a,i3))')'define_grid: nlon=',nlon,'  nlat=',nlat,'  nlev=',nlev
!xxx        write(6,'(a,i2,3(a,l1))') 'define_grid: ndims=',var%ndims, &
!xxx          '  use_X= ',var%use_X,'  use_Y= ',var%use_Y,'  use_Z= ',var%use_Z
!xxx      endif
!xxx
!xxx      return
!xxx    endif

!xxx    if (ndims.eq.1) then
!xxx      !--- Only one of nx, ny, nz is greater than 1
!xxx
!xxx      !--- Always reallocate space for lon, lat, lev, lon_bnds, lat_bnds, lev_bnds
!xxx      nlon=nx
!xxx      nlat=ny
!xxx      nlev=nz
!xxx      if ( allocated(lon) ) deallocate(lon)
!xxx      if ( allocated(lat) ) deallocate(lat)
!xxx      if ( allocated(lev) ) deallocate(lev)
!xxx      if ( allocated(lon_bnds) ) deallocate(lon_bnds)
!xxx      if ( allocated(lat_bnds) ) deallocate(lat_bnds)
!xxx      if ( allocated(lev_bnds) ) deallocate(lev_bnds)
!xxx      allocate( lon(nlon), lat(nlat), lev(nlev) )
!xxx      allocate( lon_bnds(nlon+1), lat_bnds(nlat+1), lev_bnds(nlev+1) )
!xxx
!xxx      !--- Assign index values to each coordinate array
!xxx      !--- Note that this will work for n[x|y|z] >= 1
!xxx
!xxx      lon(1:nlon) = (/ (ix, ix=1,nlon) /)
!xxx      lat(1:nlat) = (/ (iy, iy=1,nlat) /)
!xxx      lev(1:nlev) = (/ (iz, iz=1,nlev) /)
!xxx
!xxx      lon_bnds(1) = 0.5d0
!xxx      lon_bnds(2:nlon+1) = lon(1:nlon) + 0.5d0
!xxx      lat_bnds(1) = 0.5d0
!xxx      lat_bnds(2:nlat+1) = lat(1:nlat) + 0.5d0
!xxx      lev_bnds(1) = 0.5d0
!xxx      lev_bnds(2:nlev+1) = lev(1:nlev) + 0.5d0
!xxx
!xxx      if (verbose.gt.vbmax) then
!xxx        write(6,*)'lon: ',nlon
!xxx        write(6,'(50f5.1)')lon(1:nlon)
!xxx        write(6,*)'lon_bnds: ',nlon+1
!xxx        write(6,'(50f5.1)')lon_bnds(1:nlon+1)
!xxx        write(6,*)'lat: ',nlat
!xxx        write(6,'(50f5.1)')lat(1:nlat)
!xxx        write(6,*)'lat_bnds: ',nlat+1
!xxx        write(6,'(50f5.1)')lat_bnds(1:nlat+1)
!xxx        write(6,*)'lev: ',nlev
!xxx        write(6,'(50f5.1)')lev(1:nlev)
!xxx        write(6,*)'lev_bnds: ',nlev+1
!xxx        write(6,'(50f5.1)')lev_bnds(1:nlev+1)
!xxx      endif
!xxx
!xxx      if (verbose.gt.vbmax) then
!xxx        write(6,'(3(a,i3))')'define_grid: nlon=',nlon,'  nlat=',nlat,'  nlev=',nlev
!xxx        write(6,'(a,i2,3(a,l1))') 'define_grid: ndims=',var%ndims, &
!xxx          '  use_X= ',var%use_X,'  use_Y= ',var%use_Y,'  use_Z= ',var%use_Z
!xxx      endif
!xxx
!xxx      return
!xxx    endif

    !--- Adjust the X dimension length when removing the cyclic longitude
    if (use_X .and. remove_cyclic_lon) nx = nx - 1

    !--- Store the variable specific value of grid_type in hgid
    !--- The variable specific value (hgid) may be reset below
    var%hgid = grid_type

    if ( var%rec%kind .eq. "ZONL" ) then
      !--- For ZONL records set the number of longitudes to 1
      nx = 1

      !--- Set horizontal grid_type to indicate a particular type of ZONL field
      if (grid_type.eq.1 .or. grid_type.eq.2) then
        !--- The user has indicated that the input horizontal grid is a regular grid
        !--- ZONL with coords: level vs regular latitude
        var%hgid = 6
      else if (grid_type.eq.3 .or. grid_type.eq.4) then
        !--- The user has indicated that the input horizontal grid is an offset regular grid
        !--- ZONL with coords: level vs offset regular latitude
        var%hgid = 7
      else
        !--- The default is ZONL with coords: level vs gaussian latitude
        var%hgid = 5
      endif
    endif

    if ( var%rec%kind .eq. "SPEC" ) then
      nx = 2 * var%rec%ibuf(5)
      var%hgid = 10
    endif

    if ( allocated(usr_lon) .and. allocated(usr_lat) ) then
      var%hgid = 17
    else if ( allocated(usr_lon) ) then
      var%hgid = 16
    else if ( allocated(usr_lat) ) then
      var%hgid = 15
    endif

    !--- Set logical flags indicating 2d or 3d data according to the value of nz
    if (nz.gt.1) then
      is2d=.false.
      is3d=.true.
    else
      is2d=.true.
      is3d=.false.
    endif

    !--- Allocate and assign the array that will contain vertical levels
    nlev=nz
    if ( allocated(lev) ) deallocate(lev)
    if ( allocated(lev_bnds) ) deallocate(lev_bnds)
    allocate( lev(nlev), lev_bnds(nlev+1) )
    if (is2d) then
      lev(1) = 0.d0
      lev_bnds(1) = -1.d0
      lev_bnds(2) =  1.d0
    endif

    if (is3d) then
      if (verbose.gt.vbmax) then
        write(6,'(4a)') &
          'define_grid: ib4_in=',trim(var%ib4_in),'  ib4_out=',trim(var%ib4_out)
      endif
      !--- Determine output vertical coordinate values based on the value of var%ib4_out
      call tolower(var%ib4_out, strng)
      OUTLEV: select case ( trim(adjustl(strng)) )
        !--- Output pressure levels ---
        case ("plev") OUTLEV
          !--- Process according to the value of var%ib4_in
          call tolower(var%ib4_in, strng)
          select case ( trim(adjustl(strng)) )
            case ("plev")
              !--- The input data is also on pressure levels

              !--- Use var%lev_out to store coded pressure levels
              if ( associated( var%lev_out ) ) then
                deallocate( var%lev_out )
                nullify( var%lev_out )
                var%nlev_out = 0
              endif

              if ( allocated(plev_real) ) deallocate(plev_real)

              !--- Ensure that var%plev, var%nplev and nlev are defined,
              !--- assigning values according to pertinent user input
              if ( associated( var%plev ) .and. var%nplev.gt.0 ) then
                !--- Use the already defined variable specific set of levels
                nlev = var%nplev
              else
                !--- Assign the variable specific pressure levels here
                if ( allocated(usr_plev) ) then
                  !--- Use a user defined set of pressure levels
                  if (usr_nplev.le.0) then
                    write(6,'(a,i6)')'define_grid: usr_nplev is out of range. ',usr_nplev
                    write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'ibuf: ',var%rec%ibuf(1:8)
                    call abort
                  endif
                  nlev      = usr_nplev
                  var%nplev = usr_nplev
                  allocate( var%plev(var%nplev) )
                  var%plev(1:nlev) = usr_plev(1:nlev)
                else if ( allocated(usr_lev) ) then
                  !--- Use a user defined set of pressure levels
                  if (usr_nlev.le.0) then
                    write(6,'(a,i6)')'define_grid: usr_nlev is out of range. ',usr_nlev
                    write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'ibuf: ',var%rec%ibuf(1:8)
                    call abort
                  endif
                  nlev      = usr_nlev
                  var%nplev = usr_nlev
                  allocate( var%plev(var%nplev) )
                  !--- Convert usr_lev coded pressure levels to real*8 pressure (in hPa)
                  !--- Convert here rather than with lvdcode so that plev
                  !--- can be assigned without loss of precision
                  call lev2plev_8(usr_lev, nlev, var%plev)
                else
                  !--- Use the input ibuf(4) values to determine pressure levels
                  nlev      = var%nlev
                  var%nplev = var%nlev
                  allocate( var%plev(var%nplev) )
                  !--- Convert input coded pressure levels to real*8 pressure (in hPa)
                  !--- Convert here rather than with lvdcode so that plev
                  !--- can be assigned without loss of precision
                  call lev2plev_8(var%lev, nlev, var%plev)
                endif
              endif

              var%nlev_out = nlev
              allocate( plev_real(nlev) )
              allocate( var%lev_out(nlev) )

              !--- lvcode requires input pressure levels as a real array in units hPa/1000
              !--- var%plev, which contains these pressure levels in hPa is real*8
              !--- Copy var%plev to a real array and convert to hPa/1000 for use with lvcode
              plev_real(1:nlev) = var%plev(1:nlev)/1000.d0
              if ( associated(var%lev) ) then
                if ( any(var%lev .ge. 99101) ) then
                  !--- If any of the input ibuf4 values for this variable are > 99100 then use
                  !--- the modified encoding scheme with higher precision between 10 and 100 hPa
                  call lvcode_ep(var%lev_out, plev_real, nlev)
                else
                  !--- Use the normal level encoding scheme
                  call lvcode(var%lev_out, plev_real, nlev)
                endif
              else
                !--- Use the normal level encoding scheme
                call lvcode(var%lev_out, plev_real, nlev)
              endif
              deallocate( plev_real )

              !--- Verify that the coded pressure levels in var%lev_out are a subset
              !--- of the input coded pressure levels in var%lev
              !--- This may not be the case if a user has supplied output pressure levels
              do iz=1,var%nlev_out
                found = .false.
                do ix=1,var%nlev
                  if (var%lev_out(iz) .eq. var%lev(ix)) then
                    found = .true.
                    exit
                  endif
                enddo
                if (.not.found) then
                  write(6,'(a,i6,a)')'define_grid: Output pressure level --> ', &
                    var%lev_out(iz),' <-- is not an input pressure level.'
                  write(6,'(4a)')'  This is not allowed when ib4_in=', &
                    trim(var%ib4_in),' and ib4_out=',trim(var%ib4_out)
                  write(6,'(a)')'  Input coded pressure levels:'
                  write(6,'(25i6)')var%lev(1:var%nlev)
                  write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'ibuf: ',var%rec%ibuf(1:8)
                  call abort
                endif
              enddo

              !--- Indicate that this variable will be output on a selected set of levels
              var%select_levs = .true.

              !--- Reallocate lev and lev_bnds for use in define_ncout
              if ( allocated(lev) ) deallocate(lev)
              if ( allocated(lev_bnds) ) deallocate(lev_bnds)
              allocate( lev(nlev), lev_bnds(nlev+1) )

              !--- Convert hPa to Pa
              lev(1:nlev) = var%plev(1:nlev) * 100.d0
              lev_bnds(1) = 0.d0
              lev_bnds(2:nlev+1) = lev(1:nlev)

            case ("mlev")
              !--- Assume the input data is on atm model levels and
              !--- interpolate to pressure levels

              !--- Use var%lev_out to store coded pressure levels
              if ( associated( var%lev_out ) ) then
                deallocate( var%lev_out )
                nullify( var%lev_out )
                var%nlev_out = 0
              endif

              if ( allocated(plev_real) ) deallocate(plev_real)

              if ( associated( var%plev ) .and. var%nplev.gt.0 ) then
                !--- Use the already defined variable specific set of levels
                nlev = var%nplev
              else
                !--- Assign the variable specific pressure levels here
                if ( allocated(usr_plev) ) then
                  !--- Use a user defined set of pressure levels
                  if (usr_nplev.le.0) then
                    write(6,'(a,i6)')'define_grid: usr_nplev is out of range. ',usr_nplev
                    write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'ibuf: ',var%rec%ibuf(1:8)
                    call abort
                  endif
                  nlev      = usr_nplev
                  var%nplev = usr_nplev
                  allocate( var%plev(var%nplev) )
                  var%plev(1:nlev) = usr_plev(1:nlev)
                else if ( allocated(usr_lev) ) then
                  !--- Use a user defined set of coded (ibuf4) levels
                  if (usr_nlev.le.0) then
                    write(6,'(a,i6)')'define_grid: usr_nlev is out of range. ',usr_nlev
                    write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'ibuf: ',var%rec%ibuf(1:8)
                    call abort
                  endif
                  nlev      = usr_nlev
                  var%nplev = usr_nlev
                  allocate( var%plev(var%nplev) )
                  !--- Convert usr_lev coded pressure levels to real*8 pressure (in hPa)
                  !--- Convert here rather than with lvdcode so that plev
                  !--- can be assigned without loss of precision
                  call lev2plev_8(usr_lev, nlev, var%plev)
                else
                  !--- Use the default set of pressure levels
                  nlev      = nplev_def
                  var%nplev = nplev_def
                  allocate( var%plev(var%nplev) )
                  var%plev(1:nlev) = plev_def(1:nlev)
                endif
              endif

              var%nlev_out = nlev
              allocate( plev_real(nlev) )
              allocate( var%lev_out(nlev) )

              !--- lvcode requires input pressure levels as a real array in units hPa/1000
              !--- var%plev, which contains these pressure levels in hPa is real*8
              !--- Copy var%plev to a real array and convert to hPa/1000 for use with lvcode
              plev_real(1:nlev) = var%plev(1:nlev)/1000.d0
              if ( associated(var%lev) ) then
                if ( any(var%lev .ge. 99101) ) then
                  !--- If any of the input ibuf4 values for this variable are > 99100 then use
                  !--- the modified encoding scheme with higher precision between 10 and 100 hPa
                  call lvcode_ep(var%lev_out, plev_real, nlev)
                else
                  !--- Use the normal level encoding scheme
                  call lvcode(var%lev_out, plev_real, nlev)
                endif
              else
                !--- Use the normal level encoding scheme
                call lvcode(var%lev_out, plev_real, nlev)
              endif
              deallocate( plev_real )

              !--- Reallocate lev and lev_bnds for use in define_ncout
              if ( allocated(lev) ) deallocate(lev)
              if ( allocated(lev_bnds) ) deallocate(lev_bnds)
              allocate( lev(nlev), lev_bnds(nlev+1) )

              !--- Convert hPa to Pa
              lev(1:nlev) = var%plev(1:nlev) * 100.d0
              lev_bnds(1) = 0.d0
              lev_bnds(2:nlev+1) = lev(1:nlev)
              
            case default
              !--- Inconsistent ib4_in and ib4_out
              write(6,'(2a)') &
                'grid_info: plev output is not allowed when input is ',trim(var%ib4_in)
              write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'ibuf: ',var%rec%ibuf(1:8)
              call abort
          end select

        !--- Output atm model levels ---
        case ("mlev") OUTLEV
          !--- Process according to the value of var%ib4_in
          call tolower(var%ib4_in, strng)
          select case ( trim(adjustl(strng)) )
            case ("mlev")
              !--- Convert coded model levels to eta values
              if ( allocated(mlev) ) deallocate(mlev)
              if ( allocated(mlev_bnds) ) deallocate(mlev_bnds)
              if ( allocated(alev) ) deallocate(alev)
              if ( allocated(alev_bnds) ) deallocate(alev_bnds)
              if ( allocated(blev) ) deallocate(blev)
              if ( allocated(blev_bnds) ) deallocate(blev_bnds)

              if ( allocated(lev) ) deallocate(lev)
              if ( allocated(lev_bnds) ) deallocate(lev_bnds)

              if ( allocated( xlev ) ) deallocate( xlev )
              if ( allocated( usr_lev ) .and. usr_nlev .gt. 0 ) then
                !--- Use levels supplied by the user
                if ( associated(var%lev_out) ) then
                  deallocate(var%lev_out)
                  nullify(var%lev_out)
                endif
                nlev         = usr_nlev
                var%nlev_out = usr_nlev
                allocate( xlev(nlev) )
                allocate( var%lev_out(var%nlev_out) )
                xlev(1:nlev)        = usr_lev(1:nlev)
                var%lev_out(1:nlev) = usr_lev(1:nlev)

                !--- Verify that all user supplied levels exist in input files
                do iz=1,var%nlev_out
                  found = .false.
                  do ix=1,var%nlev
                    if (var%lev_out(iz) .eq. var%lev(ix)) then
                      found = .true.
                      exit
                    endif
                  enddo
                  if (.not.found) then
                    write(6,'(a,i6,a)')'define_grid: Output model level --> ', &
                      var%lev_out(iz),' <-- is not an input level.'
                    write(6,'(4a)')'  This is not allowed when ib4_in=', &
                      trim(var%ib4_in),' and ib4_out=',trim(var%ib4_out)
                    write(6,'(a)')'  Input levels:'
                    write(6,'(25i6)')var%lev(1:var%nlev)
                    write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'ibuf: ',var%rec%ibuf(1:8)
                    call abort
                  endif
                enddo

                !--- Indicate that this variable will be output on a selected set of levels
                var%select_levs = .true.
              else
                !--- Use all input levels
                nlev = var%nlev
                allocate( xlev(nlev) )
                xlev(1:nlev) = var%lev(1:nlev)
              endif
              allocate( lev(nlev), lev_bnds(nlev+1) )
              allocate( mlev(nlev), alev(nlev), blev(nlev) )
              allocate( mlev_bnds(nlev+1), alev_bnds(nlev+1), blev_bnds(nlev+1) )

              call model_levels(nlev, xlev, .false., mlev, mlev_bnds, &
                                  alev, alev_bnds, blev, blev_bnds)
              deallocate( xlev )

              lev(1:nlev) = mlev(1:nlev)
              lev_bnds(1:nlev+1) = mlev_bnds(1:nlev+1)

              deallocate( mlev, mlev_bnds )
            case default
              !--- Inconsistent ib4_in and ib4_out
              write(6,'(2a)') &
                'grid_info: mlev output is not allowed when input is ',trim(var%ib4_in)
              write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'ibuf: ',var%rec%ibuf(1:8)
              call abort
          end select

        !--- Output ocn model levels ---
        case ("olev") OUTLEV
          !--- Process according to the value of var%ib4_in
          call tolower(var%ib4_in, strng)
          select case ( trim(adjustl(strng)) )
            case ("olev", "rlev")
              !--- The input data is on ocean levels
              if ( allocated( usr_lev ) .and. usr_nlev .gt. 0 ) then
                !--- Use levels supplied by the user
                if ( associated(var%lev_out) ) then
                  deallocate(var%lev_out)
                  nullify(var%lev_out)
                endif
                if ( allocated(lev) ) deallocate(lev)
                if ( allocated(lev_bnds) ) deallocate(lev_bnds)
                nlev         = usr_nlev
                var%nlev_out = usr_nlev
                allocate( lev(nlev), lev_bnds(nlev+1) )
                allocate( var%lev_out(var%nlev_out) )
                !--- Convert to meters for use as netcdf depth coordinate
                lev(1:nlev)         = usr_lev(1:nlev)/10.d0
                var%lev_out(1:nlev) = usr_lev(1:nlev)

                !--- Verify that all user supplied levels exist in input files
                do iz=1,var%nlev_out
                  found = .false.
                  do ix=1,var%nlev
                    if (var%lev_out(iz) .eq. var%lev(ix)) then
                      found = .true.
                      exit
                    endif
                  enddo
                  if (.not.found) then
                    write(6,'(a,i6,a)')'define_grid: Raw output level --> ', &
                      var%lev_out(iz),' <-- is not an input level.'
                    write(6,'(4a)')'  This is not allowed when ib4_in=', &
                      trim(var%ib4_in),' and ib4_out=',trim(var%ib4_out)
                    write(6,'(a)')'  Input levels:'
                    write(6,'(25i6)')var%lev(1:var%nlev)
                    write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'ibuf: ',var%rec%ibuf(1:8)
                    call abort
                  endif
                enddo

                !--- Indicate that this variable will be output on a selected set of levels
                var%select_levs = .true.

              else
                !--- Convert to meters for use as netcdf depth coordinate
                lev(1:nlev) = var%lev(1:nlev)/10.d0
              endif

              !--- Set level bounds at arithmetic means between each level
              !--- The first and last bounds are extrapolated
              lev_bnds(1) = lev(1) - 0.5d0*(lev(2)-lev(1))
              !--- Ocean level bounds .lt. 0 are a problem for cmor
              if ( lev_bnds(1).lt.0.d0 ) lev_bnds(1) = 0.d0
              lev_bnds(nlev+1) = lev(nlev) + 0.5d0*(lev(nlev)-lev(nlev-1))
              do iz=2,nlev
                lev_bnds(iz) = lev(iz-1) + 0.5d0*(lev(iz)-lev(iz-1))
              enddo

            case default
              !--- Inconsistent ib4_in and ib4_out
              write(6,'(2a)') &
                'grid_info: olev output is not allowed when input is ',trim(var%ib4_in)
              write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'ibuf: ',var%rec%ibuf(1:8)
              call abort
          end select

        !--- Output "raw" input levels ---
        case ("rlev") OUTLEV
          if ( allocated( usr_lev ) .and. usr_nlev .gt. 0 ) then
            !--- Use levels supplied by the user
            if ( associated(var%lev_out) ) then
              deallocate(var%lev_out)
              nullify(var%lev_out)
            endif
            if ( allocated(lev) ) deallocate(lev)
            if ( allocated(lev_bnds) ) deallocate(lev_bnds)
            nlev         = usr_nlev
            var%nlev_out = usr_nlev
            allocate( lev(nlev) )
            allocate( var%lev_out(var%nlev_out) )
            lev(1:nlev)         = usr_lev(1:nlev)
            var%lev_out(1:nlev) = usr_lev(1:nlev)

            !--- Verify that all user supplied levels exist in input files
            do iz=1,var%nlev_out
              found = .false.
              do ix=1,var%nlev
                if (var%lev_out(iz) .eq. var%lev(ix)) then
                  found = .true.
                  exit
                endif
              enddo
              if (.not.found) then
                write(6,'(a,i6,a)')'define_grid: Raw output level --> ', &
                  var%lev_out(iz),' <-- is not an input level.'
                write(6,'(4a)')'  This is not allowed when ib4_in=', &
                  trim(var%ib4_in),' and ib4_out=',trim(var%ib4_out)
                write(6,'(a)')'  Input levels:'
                write(6,'(25i6)')var%lev(1:var%nlev)
                write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'ibuf: ',var%rec%ibuf(1:8)
                call abort
              endif
            enddo

            !--- Indicate that this variable will be output on a selected set of levels
            var%select_levs = .true.

          else
            !--- Use input levels as output levels
            lev(1:nlev) = var%lev(1:nlev)
          endif

          !--- Set level bounds at arithmetic means between each level
          !--- The first and last bounds are extrapolated
          lev_bnds(1) = lev(1) - 0.5d0*(lev(2)-lev(1))
          lev_bnds(nlev+1) = lev(nlev) + 0.5d0*(lev(nlev)-lev(nlev-1))
          do iz=2,nlev
            lev_bnds(iz) = lev(iz-1) + 0.5d0*(lev(iz)-lev(iz-1))
          enddo

        case default OUTLEV
          !--- Output 'raw' input levels
          if (verbose.gt.1) then
            !--- Issue a warning that ib4_out is not valid
            write(6,'(3a)')'grid_info: Empty or invalid ib4_out value --> ', &
              trim(var%ib4_out),' <--'
            write(6,'(2a)') &
              'grid_info: Using "raw" input ibuf4 values as vertical levels for ',trim(var%rec%name)
          endif
          if ( allocated( usr_lev ) .and. usr_nlev .gt. 0 ) then
            !--- Use levels supplied by the user
            if ( associated(var%lev_out) ) then
              deallocate(var%lev_out)
              nullify(var%lev_out)
            endif
            if ( allocated(lev) ) deallocate(lev)
            if ( allocated(lev_bnds) ) deallocate(lev_bnds)
            nlev         = usr_nlev
            var%nlev_out = usr_nlev
            allocate( lev(nlev), lev_bnds(nlev+1) )
            allocate( var%lev_out(var%nlev_out) )
            lev(1:nlev)         = usr_lev(1:nlev)
            var%lev_out(1:nlev) = usr_lev(1:nlev)

            !--- Verify that all user supplied levels exist in input files
            do iz=1,var%nlev_out
              found = .false.
              do ix=1,var%nlev
                if (var%lev_out(iz) .eq. var%lev(ix)) then
                  found = .true.
                  exit
                endif
              enddo
              if (.not.found) then
                write(6,'(a,i6,a)')'define_grid: Raw output level --> ', &
                  var%lev_out(iz),' <-- is not an input level.'
                write(6,'(4a)')'  This is not allowed when ib4_in=', &
                  trim(var%ib4_in),' and ib4_out=',trim(var%ib4_out)
                write(6,'(a)')'  Input levels:'
                write(6,'(25i6)')var%lev(1:var%nlev)
                write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'ibuf: ',var%rec%ibuf(1:8)
                call abort
              endif
            enddo

            !--- Indicate that this variable will be output on a selected set of levels
            var%select_levs = .true.

          else
            !--- Use input levels as output levels
            lev(1:nlev) = var%lev(1:nlev)
          endif

          !--- Set level bounds at arithmetic means between each level
          !--- The first and last bounds are extrapolated
          lev_bnds(1) = lev(1) - 0.5d0*(lev(2)-lev(1))
          lev_bnds(nlev+1) = lev(nlev) + 0.5d0*(lev(nlev)-lev(nlev-1))
          do iz=2,nlev
            lev_bnds(iz) = lev(iz-1) + 0.5d0*(lev(iz)-lev(iz-1))
          enddo

      end select OUTLEV

      if (verbose.gt.vbmax) then
        write(6,*)'nlev=',nlev,'   lev:'
        write(6,*)lev(1:nlev)
      endif
    endif

    if ( var%rec%kind .eq. "TIME" ) then
      !--- TIME records will have no horizontal dimensions but possibly a vertical dimension

      nlon=1
      nlat=1
      if ( allocated(lon) ) deallocate(lon)
      if ( allocated(lat) ) deallocate(lat)
      if ( allocated(lon_bnds) ) deallocate(lon_bnds)
      if ( allocated(lat_bnds) ) deallocate(lat_bnds)
      allocate( lon(nlon), lat(nlat) )
      allocate( lon_bnds(nlon+1), lat_bnds(nlat+1) )

      lon(1) = 0.d0
      lat(1) = 0.d0
      lon_bnds(1:2) = (/ -1.d0, 1.d0 /)
      lat_bnds(1:2) = (/ -1.d0, 1.d0 /)

      use_X = .false.
      use_Y = .false.
      if ( var%nlev > 1 ) then
        ndims = 1
        use_Z = .true.
      else
        ndims = 0
        use_Z = .false.
      endif

      !--- Associate this info with the current variable
      var%ndims = ndims
      var%use_X = use_X
      var%use_Y = use_Y
!xxx      var%use_Z = use_Z

      if (verbose.gt.vbmax) then
        write(6,'(3(a,i3))')'define_grid: nlon=',nlon,'  nlat=',nlat,'  nlev=',nlev
        write(6,'(a,i2,3(a,l1))') 'define_grid: ndims=',var%ndims, &
          '  use_X= ',var%use_X,'  use_Y= ',var%use_Y,'  use_Z= ',var%use_Z
      endif

      return
    endif

    !--- Define horizontal coordinates
    nlon=nx
    nlat=ny
    if ( allocated(lon) ) deallocate(lon)
    if ( allocated(lat) ) deallocate(lat)
    if ( allocated(lon_bnds) ) deallocate(lon_bnds)
    if ( allocated(lat_bnds) ) deallocate(lat_bnds)
    allocate( lon(nlon), lat(nlat), lon_bnds(nlon+1), lat_bnds(nlat+1) )

    if (nlon.eq.1 .and. nlat.eq.1) then

      !--- Assign index values to each coordinate array
      lon(1:nlon) = (/ (ix, ix=1,nlon) /)
      lat(1:nlat) = (/ (iy, iy=1,nlat) /)

      lon_bnds(1) = 0.5d0
      lon_bnds(2:nlon+1) = lon(1:nlon) + 0.5d0
      lat_bnds(1) = 0.5d0
      lat_bnds(2:nlat+1) = lat(1:nlat) + 0.5d0

    else

      if ( var%hgid.eq.8 .or. var%hgid.eq.9 ) then
        !--- This is an ocean grid
        if (verbose.gt.vbmax) then
          write(6,'(a)')'define_grid: Creating ocean grid.'
          ! write(6,'(2(a,i6))')'define_grid: shape(lon)= ',shape(lon),&
          !   '   shape(lat)= ',shape(lat)
          ! write(6,'(2(a,i6))')'define_grid: shape(lon_bnds)= ',shape(lon_bnds), &
          !   '   shape(lat_bnds)= ',shape(lat_bnds)
          write(6,'(2(a,i6))')'define_grid: nlon= ',nlon,'  nlat= ',nlat
        endif

        if (nlon.eq.1 .and. nlat.gt.1) then
          !--- Assume this is a a zonally averaged ocean grid
          !--- Get the size of the ocean horizontal grid as defined in the
          !--- associated data description file
          call get_ocn_grid_size(nlon_desc, nlat_desc)
          !--- allocate space for a dummy lon and assign ocn horizontal grid
          allocate( lon_desc(nlon_desc), lon_bnds_desc(nlon_desc+1) )
          call ocn_coords(lon_desc, lat, lon_bnds_desc, lat_bnds, nlon_desc, nlat)
          deallocate( lon_desc, lon_bnds_desc )
          !--- Set the degenerate lon dim array to zero
          lon(1) = 0.d0
          lon_bnds(1) = -0.5d0
          lon_bnds(2) =  0.5d0

        else
          !--- Otherwise simply assign the ocean grid to the existing arrays
          call ocn_coords(lon, lat, lon_bnds, lat_bnds, nlon, nlat)

          if (.true.) then
            !--- The ocean tracer grid longitude starts with a negative longitude
            !--- This will cause problems with cmor which will blindly cyclicly shift
            !--- this grid without any indication to the user
            !--- To avoid this surprise shift it here
            lon = cshift( lon, 1 )
            lon_bnds = cshift( lon_bnds, 1 )
            if ( var%hgid.eq.8 ) then
              !--- ocn tracer grid (cshifted)
              var%hgid = 11
              if (lon(nlon).lt.0.0) lon(nlon) = 360.0 + lon(nlon)
              if (lon_bnds(nlon+1).lt.0.0) lon_bnds(nlon+1) = 360.0
            endif
            if ( var%hgid.eq.9 ) then
              !--- ocn velocity grid (cshifted)
              var%hgid = 12
            endif
          endif
        endif
      else if ( var%hgid.eq.13 ) then
        !--- This is a cfSites grid
        !--- Dimensions (# of sites, lev) or (# of sites)
        !--- In the input data file ibuf5 = # of sites and ibuf6 = 1
        !--- Assign index values to each coordinate array
        lon(1:nlon) = (/ (ix, ix=1,nlon) /)
        lat(1:nlat) = (/ (iy, iy=1,nlat) /)

        lon_bnds(1) = 0.5d0
        lon_bnds(2:nlon+1) = lon(1:nlon) + 0.5d0
        lat_bnds(1) = 0.5d0
        lat_bnds(2:nlat+1) = lat(1:nlat) + 0.5d0

      else if ( var%hgid.eq.15 ) then
        !--- The user has supplied a set of latitude values to be used
        !--- Longitudes will be as on a regular grid
        if ( .not. allocated(usr_lat) ) then
          write(6,'(a)')'define_grid: A user supplied set of latitudes is required.'
          call abort
        endif
        if ( allocated(usr_lat_bnds) ) then
          call atm_coords(lon, lat, lon_bnds, lat_bnds, nlon, nlat, var%hgid, &
                          usr_lat=usr_lat, usr_lat_bnds=usr_lat_bnds)
        else
          call atm_coords(lon, lat, lon_bnds, lat_bnds, nlon, nlat, var%hgid, &
                          usr_lat=usr_lat)
        endif

      else if ( var%hgid.eq.16 ) then
        !--- The user has supplied a set of longitude values to be used
        !--- Latitudes will be gaussian
        if ( .not. allocated(usr_lon) ) then
          write(6,'(a)')'define_grid: A user supplied set of longitudes is required.'
          call abort
        endif
        if ( allocated(usr_lon_bnds) ) then
          call atm_coords(lon, lat, lon_bnds, lat_bnds, nlon, nlat, var%hgid, &
                          usr_lon=usr_lon, usr_lon_bnds=usr_lon_bnds)
        else
          call atm_coords(lon, lat, lon_bnds, lat_bnds, nlon, nlat, var%hgid, &
                          usr_lon=usr_lon)
        endif

      else if ( var%hgid.eq.17 ) then
        !--- The user has supplied a set of longitude and latitude values to be used
        if ( .not. allocated(usr_lon) ) then
          write(6,'(a)')'define_grid: A user supplied set of longitudes is required.'
          call abort
        endif
        if ( .not. allocated(usr_lat) ) then
          write(6,'(a)')'define_grid: A user supplied set of latitudes is required.'
          call abort
        endif
        if ( allocated(usr_lon_bnds) .and. allocated(usr_lat_bnds) ) then
          call atm_coords(lon, lat, lon_bnds, lat_bnds, nlon, nlat, var%hgid, &
                          usr_lon=usr_lon, usr_lat=usr_lat, &
                          usr_lon_bnds=usr_lon_bnds, usr_lat_bnds=usr_lat_bnds)
        else if ( allocated(usr_lon_bnds) ) then
          call atm_coords(lon, lat, lon_bnds, lat_bnds, nlon, nlat, var%hgid, &
                          usr_lon=usr_lon, usr_lat=usr_lat, usr_lon_bnds=usr_lon_bnds)
        else if ( allocated(usr_lat_bnds) ) then
          call atm_coords(lon, lat, lon_bnds, lat_bnds, nlon, nlat, var%hgid, &
                          usr_lon=usr_lon, usr_lat=usr_lat, usr_lat_bnds=usr_lat_bnds)
        else
          call atm_coords(lon, lat, lon_bnds, lat_bnds, nlon, nlat, var%hgid, &
                          usr_lon=usr_lon, usr_lat=usr_lat)
        endif
        
      else
        !--- This is a gaussian or regular lat-lon grid
        if (verbose.gt.vbmax) then
          write(6,'(a)')'define_grid: Creating atm grid.'
          write(6,'(2(a,i6))')'define_grid: shape(lon)= ',shape(lon),&
            '   shape(lat)= ',shape(lat)
          write(6,'(2(a,i6))')'define_grid: shape(lon_bnds)= ',shape(lon_bnds), &
            '   shape(lat_bnds)= ',shape(lat_bnds)
          write(6,'(2(a,i6))')'define_grid: nlon= ',nlon,'  nlat= ',nlat
          write(6,'(a,i6)')'define_grid: hgid= ',var%hgid
        endif
        call atm_coords(lon, lat, lon_bnds, lat_bnds, nlon, nlat, var%hgid)
      endif

    endif

    if (verbose.gt.vbmax) then
      write(6,*)'lon: ',nlon
      write(6,'(10g14.6)')lon(1:nlon)
      if (verbose.gt.vbmax+1) then
        write(6,*)'lon_bnds: ',nlon+1
        write(6,'(10g14.6)')lon_bnds(1:nlon+1)
      endif
      write(6,*)'lat: ',nlat
      write(6,'(10g14.6)')lat(1:nlat)
      if (verbose.gt.vbmax+1) then
        write(6,*)'lat_bnds: ',nlat+1
        write(6,'(10g14.6)')lat_bnds(1:nlat+1)
      endif
      write(6,*)'lev: ',nlev
      write(6,'(10g14.6)')lev(1:nlev)
      if (verbose.gt.vbmax+1) then
        write(6,*)'lev_bnds: ',nlev+1
        write(6,'(10g14.6)')lev_bnds(1:nlev+1)
      endif
    endif

    if (verbose.gt.vbmax) then
      write(6,'(3(a,i3))')'define_grid: nlon=',nlon,'  nlat=',nlat,'  nlev=',nlev
      write(6,'(a,i2,3(a,l1))') 'define_grid: ndims=',var%ndims, &
        '  use_X= ',var%use_X,'  use_Y= ',var%use_Y,'  use_Z= ',var%use_Z
    endif

  end subroutine define_grid

  subroutine lev2plev_8(lev, nlev, plev)
    !--- Convert input coded pressure levels to real*8 pressure (in hPa)
    !--- Convert here rather than with lvdcode so that plev
    !--- can be assigned without loss of precision
    integer, intent(in) :: lev(:)
    integer, intent(in) :: nlev
    real(kind=8), intent(inout) :: plev(:)

    !--- Local
    integer :: ix, iy, iz
    character(len=8) :: str8

    if ( nlev < 1 ) then
      write(6,'(a,i8)')'lev2plev_8: nlev is out of range. nlev=',nlev
      call abort
    endif

    if ( size(lev) < nlev ) then
      write(6,'(a)')'lev2plev_8: Input lev array is too small.'
      write(6,'(a,i6)')'    size input=',size(lev),'  expecting size=',nlev
      call abort
    endif

    if ( size(plev) < nlev ) then
      write(6,'(a)')'lev2plev_8: Input plev array is too small.'
      write(6,'(a,i6)')'    size input=',size(plev),'  expecting size=',nlev
      call abort
    endif

    do iz = 1, nlev
      if (lev(iz) .lt. 0) then
        ix = lev(iz) / 1000
        iy = 1000*ix - lev(iz)
        write (str8,"(i3,'.e',i3.2)") iy, ix-2
        read  (str8,"(e8.0)") plev(iz)
      else if (lev(iz) .ge. 99101 .and. lev(iz) .le. 99999) then
        !--- This is non-standard but will decode data that was written
        !--- to use a higher precision for levels between 10 and 100 hPa
        !--- This only affects coded levels from 99101 to 99999 which
        !--- are unlikely to appear in normal data. Therefore it should
        !--- be relatively safe to use for all cases. ---USER CAVE---
        ix = lev(iz) - 99000
        plev(iz) = real(ix,kind=8)/10.0_8
      else
        if (lev(iz).lt.10) then
          write(6,'(a,i6,a)')'lev2plev_8: Invalid coded level --> ', &
                             lev(iz),' <-- must be > 9 when positive.'
          call abort
        endif
        plev(iz) = lev(iz)
      endif
    enddo
  end subroutine lev2plev_8

end module grid_info

