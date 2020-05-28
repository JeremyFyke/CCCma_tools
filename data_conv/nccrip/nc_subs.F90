module nc_subs

  use var_meta_data

  !--- Define netcdf library parameters
  !--- include "netcdf.inc"
  !--- use netcdf

  implicit none

  private

  public :: get_nc_vname
  public :: define_ncout
  public :: handle_err_nc
  public :: nc_write_field
  public :: valid_nc_name
  public :: define_var
  public :: flush_var

  !--- Define netcdf library parameters
  include "netcdf.inc"

contains

  function get_nc_vname(cccvname, mode, label, ftype)
    !======================================================================
    ! Given a CCCma variable name (from the ibuf3 value of a CCCma record),
    ! return the variable name to be used in the output netcdf file.
    !
    ! The input name in cccvname will be returned unless the user has
    ! supplied an alternate name on the command line via a meta_data file
    !
    !======================================================================
    use nccrip_params, only : verbose

    implicit none

    character*(*) :: cccvname
    integer :: mode
    character*(*), optional :: label
    character*(*), optional :: ftype

    !--- Local
    character(64) :: get_nc_vname
    character(64) :: strng
    integer :: i, vbmax
    logical :: found

    !--- vbmax sets a value for verbose, above which this subroutine will
    !--- write diagnostic messages to stdout
    vbmax=3

    !--- The default is to return the input CCCma name
    get_nc_vname = trim(adjustl(cccvname))

    !--- If this is a gp or xp file then use the label, if present, as the default ncname
    if ( present(label) .and. present(ftype) ) then
      if ( trim(adjustl(ftype)) .eq. "gp" .or. &
           trim(adjustl(ftype)) .eq. "xp" .or. &
           trim(adjustl(ftype)) .eq. "gp6" ) then
        if ( len_trim(label).gt.0 ) then
          if ( trim(adjustl(label)) .ne. "DATA DESCRIPTION" ) then
            !--- Use the label as the default netcdf file name
            get_nc_vname = trim(adjustl(label))
            if (verbose.gt.vbmax) then
              write(6,'(2a)') &
                'get_nc_vname: Using label as variable name. label = ',trim(label)
            endif
          endif
        endif
      endif
    endif

    !--- If there is an entry in usr_attr corresponding to cccvname
    !--- then use the associated ncname instead of cccvname
    if (nvar_usr_attr.gt.0) then
      found = .false.
      do i=1,nvar_usr_attr
        strng = ' '
        strng = trim(adjustl(usr_attr(i)%vname))
        if (len_trim(strng).le.0) cycle
        if ( trim(strng) .eq. trim(adjustl(cccvname)) ) then
          !--- Found a matching CCCma variable name in usr_attr

          if ( present(label) ) then
            !--- If the user has supplied a label then attempt to match with
            !--- the label found in the meta data
            !--- This is only done when both labels are defined (non-blank)
            if ( len_trim(label).gt.0 .and. &
                 len_trim(usr_attr(i)%label).gt.0 ) then
              if ( trim(adjustl(label)) .ne. trim(adjustl(usr_attr(i)%label)) ) then
                !--- Both labels are present but are different ...no match
                cycle
              endif
            endif
          endif

          strng = ' '
          strng = trim(adjustl(usr_attr(i)%ncname))
          if (len_trim(strng).gt.0) then
            !--- Assign the netcdf variable name if defined in usr_attr
            get_nc_vname = trim(strng)

            !--- Accept the first match and jump out of the loop
            found = .true.
            exit
          endif

        endif
      enddo

      if (.not.found .and. mode.eq.1) then
        !--- Look for a default entry in usr_attr and use the netcdf name
        !--- defined there, if available
        do i=1,nvar_usr_attr
          found = .false.
          if ( trim(adjustl(usr_attr(i)%vname)) .eq. "__DEFAULT__" ) then
            found=.true.
          endif
          if (.not.found) cycle
          if ( len_trim(usr_attr(i)%ncname) .gt. 0 ) then
            !--- Use ncname but only if it is non-blank
            get_nc_vname = trim(adjustl( usr_attr(i)%ncname ))
          endif
        enddo
      endif
    endif

    !--- Ensure this is a valid netcdf variable name
    strng = ' '
    strng = valid_nc_name(get_nc_vname)
    get_nc_vname = trim(adjustl(strng))

    if (verbose.gt.10) then
      write(6,'(3a,i2,2a,$)')'get_nc_vname: ncname=',trim(get_nc_vname), &
                             '  mode=',mode,'  ccname=',trim(cccvname)
      if ( present(label) ) then
        write(6,'(2a)')'  label=',trim(label)
      else
        write(6,*)
      endif
    endif

  end function get_nc_vname

  subroutine define_ncout(var)
    !======================================================================
    ! Create a netcdf file and define coordinates, variables and meta data
    !======================================================================

    use crec_subs, only : cvar_t, print_cvar_t

    !--- grid_info defines
    !---   nlon, nlat, nlev, lon(nlon), lat(nlat), lev(nlev)
    !---   alev(nlev), blev(nlev)
    use grid_info

    use nccrip_params, only : time_units_attrib
    use nccrip_params, only : fillvalue, fillvalue8, add_fillvalue_attr
    use nccrip_params, only : add_time_bnds
    use nccrip_params, only : add_time_cell_methods, time_cell_methods
    use nccrip_params, only : coord_as_real, var_as_real
    use nccrip_params, only : reverse_levs
    use nccrip_params, only : psfile, add_ps_to_nc
    use nccrip_params, only : add_axis_attr
    use nccrip_params, only : runid
    use nccrip_params, only : verbose
    use nccrip_params, only : cmor_dimensions

    use strings, only : tolower, toupper, split_on_delim

    implicit none

    !--- var contains info about the variable to be written to this file
    type(cvar_t) :: var

    !--- Local
    integer(kind=4) :: fid, vid
    logical :: is3d

    integer(kind=4) :: ret, idx, idx2, vbmax, ival41, ival42, var_type
    logical :: add_lfs = .false.
    logical :: zonal = .false.
    logical :: spectral = .false.
    logical :: data_rec = .false.
    logical :: have_runid_attr = .false.
    character(512)  :: strng=" "
    character(512)  :: strng2=" "
    character(8)    :: curr_date
    character(10)   :: curr_time
    character(4096) :: data_licence
    character(32)   :: xdim_name=" ", ydim_name=" ", zdim_name=" ", edim_name=" "
    character(32)   :: tdim_name=" ", tbnds_name=" "
    character(32)   :: dim_list(20)
    integer         :: ndim_list

    real(kind=8), allocatable :: wrk1d(:)

    integer(kind=4) :: dimids(10), ndimids
    integer(kind=4) :: time_dim_id, time_bnds_dim_id
    integer(kind=4) :: time_id, time_bnds_id
    integer(kind=4) :: lon_dim_id, lat_dim_id, lev_dim_id, ens_dim_id
    integer(kind=4) :: lon_id, lat_id, lev_id, ens_id
    integer(kind=4) :: alev_id, blev_id, ps_id

    !--- vbmax sets a value for verbose, above which this subroutine will
    !--- write diagnostic messages to stdout
    vbmax=5

    !-----------------------------------------------------------
    !--- There must be a record associated with this variable
    !--- (e.g. var%rec%name is used below)
    !-----------------------------------------------------------
    if ( .not.associated(var%rec) ) then
      write(6,*)'define_ncout: Record not associated with file ',trim(var%file)
      call abort
    endif

    if (verbose.gt.vbmax) then
      write(6,'(a)')' '
      write(6,'(a)')'################################'
      write(6,'(a)')'define_ncout: Incomming variable'
      call print_cvar_t(var)
    endif

    !--- If cmor_dimensions is defined, create a list of dimension names
    !--- in "dim_list" to use with the current variable
    ndim_list=0
    if ( len_trim(cmor_dimensions).gt.0 ) then
      call split_on_delim(dim_list,ndim_list,cmor_dimensions," ")
    endif

    if (ndim_list.gt.0) then
      !--- If the user has supplied cmor dimension names then check for
      !--- a name beginning with "time" and assign it to strng
      strng=" "
      idx2=-99
      do idx=1,ndim_list
        strng2=" "
        call tolower(dim_list(idx),strng2)
        if ( strng2(1:4).eq."time" .and. len_trim(strng2).le.5 ) then
          strng = trim(dim_list(idx))
          idx2 = idx
          exit
        endif
      enddo
    endif

    !----------------------------------------------------------------------------
    !--- Identify whether or not the file will contain ZONL, SPEC or DATA records
    !----------------------------------------------------------------------------
    if ( var%rec%kind .eq. "ZONL" ) then
      zonal = .true.
    else
      zonal = .false.
    endif

    if ( var%rec%kind .eq. "SPEC" ) then
      spectral = .true.
    else
      spectral = .false.
    endif

    if ( var%rec%kind .eq. "DATA" ) then
      data_rec = .true.
    else
      data_rec = .false.
    endif

    is3d = var%nlev .gt. 1

    !--------------------------
    !--- Create the netcdf file
    !--------------------------

    if (add_lfs) then
      !--- Create the netcdf file with a 64 bit offset
      ival41 = NF_64BIT_OFFSET
      ret = nf_create (trim(var%file), ival41, fid)
    else
      !--- Create a "classic" format netcdf file
      ival41 = NF_CLOBBER
      ret = nf_create (trim(var%file), ival41, fid)
    endif
    call handle_err_nc ("nf_create", ret, fid)

    !--- Assign to var%fid so that this file id gets
    !--- passed back to the calling program
    var%fid = fid

    !----------------------------
    !--- Define global attributes
    !----------------------------

    have_runid_attr = .false.
    if (nvar_usr_attr.gt.0) then
      !--- The user may have supplied global meta data
      !--- Determine if there is any user defined global meta data
      !--- and add it to the the netcdf file
      do idx=1,nvar_usr_attr
        !--- Global meta data is attached to a variable named GLOBAL_ATTR
        if (trim(adjustl(usr_attr(idx)%vname)) .ne. "GLOBAL_ATTR") cycle
        !---Found a match
        if (usr_attr(idx)%nattr .gt. 0) then
          !--- There are attributes attached to GLOBAL_ATTR
          !--- Write them as global attributes to the netcdf file
          vid = NF_GLOBAL
          call add_var_att(fid, vid, " ", ccname="GLOBAL_ATTR", mode=0)

          !--- Look for an attribute named "CCCma_runid"
          do idx2 = 1,usr_attr(idx)%nattr
            if ( trim(adjustl(usr_attr(idx)%attr(idx2)%name)) .eq. "CCCma_runid" ) then
              !--- This attribute is named CCCma_runid
              have_runid_attr = .true.
              exit
            endif
          enddo

        endif
        !---Accept the first matching name found
        exit
      enddo
    endif

    !--- CCCma_runid
    if ( .not. have_runid_attr .and. len_trim(runid).gt.0 ) then
      !--- Add runid as global attribute "CCCma_runid"
      strng = " "
      call toupper(runid, strng)
      vid = NF_GLOBAL
      ival41 = len_trim(runid)
      ret = nf_put_att_text(fid, vid, "CCCma_runid", ival41, strng)
      call handle_err_nc ("nf_put_att_text", ret, fid)
    endif

    !--- history
    call date_and_time(curr_date,curr_time)
    strng = "created: "//curr_date(1:4)//"-"//curr_date(5:6)//"-"     &
          //curr_date(7:8)//" "//curr_time(1:2)//":"//curr_time(3:4)  &
          //":"//curr_time(5:6)//" by nccrip"
    vid = NF_GLOBAL
    ival41 = len_trim(strng)
    ret = nf_put_att_text(fid, vid, "history", ival41, strng)
    call handle_err_nc ("nf_put_att_text", ret, fid)

    !--- Add the CCCma data licence as global meta data
    data_licence = define_data_licence()
    vid = NF_GLOBAL
    ival41 = len_trim(data_licence)
    ret = nf_put_att_text(fid, vid, "data_licence", ival41, data_licence)
    call handle_err_nc ("nf_put_att_text", ret, fid)

    !---------------------
    !--- Define dimensions
    !---------------------

    !--- Allow the user to rename the coordinate variables via the meta data file
    !--- get_nc_vname will either return the input name or a user supplied alternate
    tdim_name = get_nc_vname("time",0)
    if (spectral) then
      xdim_name = get_nc_vname("coef" ,0)
    else
      xdim_name = get_nc_vname("lon" ,0)
    endif
    ydim_name = get_nc_vname("lat" ,0)
    call tolower(var%ib4_out, strng)
    if ( trim(adjustl(strng)) .eq. "plev" ) then
      !--- Pressure levels are output
      zdim_name = get_nc_vname("plev" ,0)
    else
      zdim_name = get_nc_vname("lev" ,0)
    endif
    edim_name = get_nc_vname("ensemble" ,0)

    if (verbose.gt.vbmax) then
      write(6,'(2a)')'define_ncout: tdim_name = ',trim(tdim_name)
      write(6,'(3a,l1)')'define_ncout: xdim_name = ',trim(xdim_name),'  use_X = ',var%use_X
      write(6,'(3a,l1)')'define_ncout: ydim_name = ',trim(ydim_name),'  use_Y = ',var%use_Y
      write(6,'(3a,l1)')'define_ncout: zdim_name = ',trim(zdim_name),'  use_Z = ',var%use_Z
      write(6,'(3a,l1)')'define_ncout: edim_name = ',trim(edim_name),'  use_E = ',var%use_E
    endif

    !--- time (make time the unlimited dimension)
    ival41 = NF_UNLIMITED
    ret = nf_def_dim (fid, trim(tdim_name), ival41, time_dim_id)
    call handle_err_nc ("nf_def_dim...time", ret, fid)

    if (var%use_X .and. .not.zonal) then
      !--- lon
      ival41 = nlon
      ret = nf_def_dim (fid, trim(xdim_name), ival41, lon_dim_id)
      call handle_err_nc ("nf_def_dim...lon", ret, fid)
    endif

    if (var%use_Y .and. .not.data_rec) then
      !--- lat
      ival41 = nlat
      ret = nf_def_dim (fid, trim(ydim_name), ival41, lat_dim_id)
      call handle_err_nc ("nf_def_dim...lat", ret, fid)
    endif

    if (var%use_Z) then
      !--- lev
      ival41 = nlev
      ret = nf_def_dim (fid, trim(zdim_name), ival41, lev_dim_id)
      call handle_err_nc ("nf_def_dim...lev", ret, fid)
    endif

    if (var%use_E) then
      !--- ensemble
      ival41 = var%nens
      ret = nf_def_dim (fid, trim(edim_name), ival41, ens_dim_id)
      call handle_err_nc ("nf_def_dim...ens", ret, fid)
    endif

    if (add_time_bnds) then
      !--- bnds
      ival41 = 2
      ret = nf_def_dim (fid, "bnds", ival41, time_bnds_dim_id)
      call handle_err_nc ("nf_def_dim...bnds", ret, fid)
    endif

    !----------------------
    !--- Define coordinates
    !----------------------

    !--- DEFINE --- time

    if (coord_as_real) then
      !--- Use type float (real) for coordinate variables
      ival41 = NF_FLOAT
      ret = nf_def_var(fid,trim(tdim_name),ival41,1_4,time_dim_id,time_id)
    else
      !--- The default is to use type double for coordinate variables
      ival41 = NF_DOUBLE
      ret = nf_def_var(fid,trim(tdim_name),ival41,1_4,time_dim_id,time_id)
    endif
    call handle_err_nc ("nf_def_var...time", ret, fid)

    var%vids(1) = time_id

    if ( len_trim(var%ib2_fmt).gt.0 ) then
      if ( trim(var%ib2_fmt) .eq. "RAW" ) then
        strng = "Raw time"
      else
        strng = "time"
      endif
    else
      strng = "time"
    endif
    ival41 = len_trim(strng)
    ret = nf_put_att_text (fid,time_id,"long_name",ival41,strng)
    call handle_err_nc ("nf_put_att_text", ret, fid)

    strng = " "
    if ( associated( var%rec ) ) then
      if ( associated( var%rec%time ) ) then
        !--- Use variable specific time units, if possible
        strng = trim( var%rec%time%units )
      endif
    else
      !--- Otherwise use the global default time units
      strng = trim(time_units_attrib)
    endif
    if ( len_trim(strng) .le. 0 ) then
      write(6,'(a)')'define_ncout: Time units is undefined.'
      call abort
    endif
    ival41 = len_trim(strng)
    ret = nf_put_att_text (fid,time_id,"units",ival41,strng)
    call handle_err_nc ("nf_put_att_text", ret, fid)

    if (add_axis_attr) then
      strng = "T"
      ival41 = len_trim(strng)
      ret = nf_put_att_text (fid,time_id,"axis",ival41,strng)
      call handle_err_nc ("nf_put_att_text", ret, fid)
    endif

    strng = "365_day"
    ival41 = len_trim(strng)
    ret = nf_put_att_text (fid,time_id,"calendar",ival41,strng)
    call handle_err_nc ("nf_put_att_text", ret, fid)

    !--- Add any user defined attributes for "time"
    !--- Note: the name passed into add_var_att must be the original variable name
    !--- (ie the name defined above in the corresponding get_nc_vname parameter list)
    call add_var_att(fid, time_id, tdim_name, ccname="time", mode=0)

    if (add_time_bnds) then
      !--- DEFINE --- time_bnds
      tbnds_name = get_nc_vname("time_bnds",0)
      dimids(1) = time_bnds_dim_id
      dimids(2) = time_dim_id
      if (coord_as_real) then
        !--- Use type float (real) for coordinate variables
        ival41 = NF_FLOAT
        ret = nf_def_var(fid,trim(tbnds_name),ival41,2_4,dimids,time_bnds_id)
      else
        !--- The default is to use type double for coordinate variables
        ival41 = NF_DOUBLE
        ret = nf_def_var(fid,trim(tbnds_name),ival41,2_4,dimids,time_bnds_id)
      endif
      call handle_err_nc ("nf_def_var...time_bnds", ret, fid)

      var%vids(2) = time_bnds_id

      !--- Add any user defined attributes for "time_bnds"
      !--- Note: the name passed into add_var_att must be the original variable name
      !--- (ie the name defined above in the corresponding get_nc_vname parameter list)
      call add_var_att(fid, time_bnds_id, tbnds_name, ccname="time_bnds", mode=0)

      !--- Add the bounds attribute to time
      ival41 = len_trim(tbnds_name)
      ret = nf_put_att_text (fid,time_id,"bounds",ival41,trim(tbnds_name))
      call handle_err_nc ("nf_put_att_text", ret, fid)
    endif

    if (var%use_X .and. .not.zonal) then
      !--- DEFINE --- lon
      if (coord_as_real) then
        !--- Use type float (real) for coordinate variables
        ival41 = NF_FLOAT
        ret = nf_def_var(fid,trim(xdim_name),ival41,1_4,lon_dim_id,lon_id)
      else
        !--- The default is to use type double for coordinate variables
        ival41 = NF_DOUBLE
        ret = nf_def_var(fid,trim(xdim_name),ival41,1_4,lon_dim_id,lon_id)
      endif
      call handle_err_nc ("nf_def_var...lon", ret, fid)

      var%vids(3) = lon_id

      if (spectral) then
        strng = "Spectral coefficient"
        ival41 = len_trim(strng)
        ret = nf_put_att_text (fid,lon_id,"long_name",ival41,strng)
        call handle_err_nc ("nf_put_att_text", ret, fid)

        strng = "1"
        ival41 = len_trim(strng)
        ret = nf_put_att_text (fid,lon_id,"units",ival41,strng)
        call handle_err_nc ("nf_put_att_text", ret, fid)
      else
        strng = "Longitude"
        ival41 = len_trim(strng)
        ret = nf_put_att_text (fid,lon_id,"long_name",ival41,strng)
        call handle_err_nc ("nf_put_att_text", ret, fid)

        strng = "degrees_east"
        ival41 = len_trim(strng)
        ret = nf_put_att_text (fid,lon_id,"units",ival41,strng)
        call handle_err_nc ("nf_put_att_text", ret, fid)

        !--- Use the CF compliant standard name for longitude
        strng = "longitude"
        ival41 = len_trim(strng)
        ret = nf_put_att_text (fid,lon_id,"standard_name",ival41,strng)
        call handle_err_nc ("nf_put_att_text", ret, fid)

        if (add_axis_attr) then
          strng = "X"
          ival41 = len_trim(strng)
          ret = nf_put_att_text (fid,lon_id,"axis",ival41,strng)
          call handle_err_nc ("nf_put_att_text", ret, fid)
        endif
      endif

      !--- Add any user defined attributes for "lon"
      !--- Note: the name passed into add_var_att must be the original variable name
      !--- (ie the name defined above in the corresponding get_nc_vname parameter list)
      call add_var_att(fid, lon_id, xdim_name, ccname="lon", mode=0)
    endif

    if (var%use_Y .and. .not.data_rec) then
      !--- DEFINE --- lat
      if (coord_as_real) then
        !--- Use type float (real) for coordinate variables
        ival41 = NF_FLOAT
        ret = nf_def_var(fid,trim(ydim_name),ival41,1_4,lat_dim_id,lat_id)
      else
        !--- The default is to use type double for coordinate variables
        ival41 = NF_DOUBLE
        ret = nf_def_var(fid,trim(ydim_name),ival41,1_4,lat_dim_id,lat_id)
      endif
      call handle_err_nc ("nf_def_var...lat", ret, fid)

      var%vids(4) = lat_id

      strng = "Latitude"
      ival41 = len_trim(strng)
      ret = nf_put_att_text (fid,lat_id,"long_name",ival41,strng)
      call handle_err_nc ("nf_put_att_text", ret, fid)

      strng = "degrees_north"
      ival41 = len_trim(strng)
      ret = nf_put_att_text (fid,lat_id,"units",ival41,strng)
      call handle_err_nc ("nf_put_att_text", ret, fid)

      !--- Use the CF compliant standard name for latitude
      strng = "latitude"
      ival41 = len_trim(strng)
      ret = nf_put_att_text (fid,lat_id,"standard_name",ival41,strng)
      call handle_err_nc ("nf_put_att_text", ret, fid)

      if (add_axis_attr) then
        strng = "Y"
        ival41 = len_trim(strng)
        ret = nf_put_att_text (fid,lat_id,"axis",ival41,strng)
        call handle_err_nc ("nf_put_att_text", ret, fid)
      endif

      !--- Add any user defined attributes for "lat"
      !--- Note: the name passed into add_var_att must be the original variable name
      !--- (ie the name defined above in the corresponding get_nc_vname parameter list)
      call add_var_att(fid, lat_id, ydim_name, ccname="lat", mode=0)
    endif

    if (var%use_Z) then
      !--- DEFINE --- lev
      if (coord_as_real) then
        !--- Use type float (real) for coordinate variables
        ival41 = NF_FLOAT
        ret = nf_def_var(fid,trim(zdim_name),ival41,1_4,lev_dim_id,lev_id)
      else
        !--- The default is to use type double for coordinate variables
        ival41 = NF_DOUBLE
        ret = nf_def_var(fid,trim(zdim_name),ival41,1_4,lev_dim_id,lev_id)
      endif
      call handle_err_nc ("nf_def_var...lev", ret, fid)

      var%vids(5) = lev_id

      call tolower(var%ib4_out, strng)
      select case ( trim(adjustl(strng)) )
        !--- Output pressure levels ---
        case ("plev")
          strng = "Pressure"
          ival41 = len_trim(strng)
          ret = nf_put_att_text (fid,lev_id,"long_name",ival41,strng)
          call handle_err_nc ("nf_put_att_text", ret, fid)

          strng = "Pa"
          ival41 = len_trim(strng)
          ret = nf_put_att_text (fid,lev_id,"units",ival41,strng)
          call handle_err_nc ("nf_put_att_text", ret, fid)

          !--- Pressure levels are always positive down (meaning the direction in
          !--- which the coordinate values are increasing is down)
          strng = "down"
          ival41 = len_trim(strng)
          ret = nf_put_att_text (fid,lev_id,"positive",ival41,strng)
          call handle_err_nc ("nf_put_att_text", ret, fid)

        !--- Output atm model levels ---
        case ("mlev")
          strng = "Hybrid Sigma Pressure Level"
          ival41 = len_trim(strng)
          ret = nf_put_att_text (fid,lev_id,"long_name",ival41,strng)
          call handle_err_nc ("nf_put_att_text", ret, fid)

          strng = "1"
          ival41 = len_trim(strng)
          ret = nf_put_att_text (fid,lev_id,"units",ival41,strng)
          call handle_err_nc ("nf_put_att_text", ret, fid)

          !--- Use the CF compliant standard name for hybrid sigma pressure levels
          strng = "atmosphere_hybrid_sigma_pressure_coordinate"
          ival41 = len_trim(strng)
          ret = nf_put_att_text (fid,lev_id,"standard_name",ival41,strng)
          call handle_err_nc ("nf_put_att_text", ret, fid)

          !--- Atm model levels are always positive down (meaning the direction in
          !--- which the coordinate values are increasing is down)
          !--- This attribute is required for CF compliance
          strng = "down"
          ival41 = len_trim(strng)
          ret = nf_put_att_text (fid,lev_id,"positive",ival41,strng)
          call handle_err_nc ("nf_put_att_text", ret, fid)

          if ( allocated(alev) .and. allocated(blev) ) then
            !--- Add hybrid coordinate coefficients
            if (coord_as_real) then
              !--- Use type float (real) for coordinate variables
              ival41 = NF_FLOAT
              strng = get_nc_vname("ap",0)
              ret = nf_def_var(fid,trim(strng),ival41,1_4,lev_dim_id,alev_id)
              strng = get_nc_vname("b",0)
              ret = nf_def_var(fid,trim(strng),ival41,1_4,lev_dim_id,blev_id)
            else
              !--- The default is to use type double for coordinate variables
              ival41 = NF_DOUBLE
              strng = get_nc_vname("ap",0)
              ret = nf_def_var(fid,trim(strng),ival41,1_4,lev_dim_id,alev_id)
              strng = get_nc_vname("b",0)
              ret = nf_def_var(fid,trim(strng),ival41,1_4,lev_dim_id,blev_id)
            endif
            call handle_err_nc ("nf_def_var...lev", ret, fid)

            !--- Add any user defined attributes for "ap"
            call add_var_att(fid, alev_id, " ", ccname="ap", mode=0)

            !--- Add any user defined attributes for "b"
            call add_var_att(fid, blev_id, " ", ccname="b", mode=0)

            !--- Add a "formula" attribute to the level coordinate
            strng = "p = ap + b*ps"
            ival41 = len_trim(strng)
            ret = nf_put_att_text (fid,lev_id,"formula",ival41,strng)
            call handle_err_nc ("nf_put_att_text", ret, fid)

            !--- Add a "formula_terms" attribute to the level coordinate
            strng = "ap: ap b: b ps: ps"
            ival41 = len_trim(strng)
            ret = nf_put_att_text (fid,lev_id,"formula_terms",ival41,strng)
            call handle_err_nc ("nf_put_att_text", ret, fid)
          endif

          if ( add_ps_to_nc ) then
            !--- The name of a file containing surface pressure was supplied
            !--- Define a variable "ps" to hold the surface pressure
            if (zonal) then
              if (var%use_E) then
                dimids(1) = lat_dim_id
                dimids(2) = ens_dim_id
                dimids(3) = time_dim_id
                ndimids = 3
              else
                dimids(1) = lat_dim_id
                dimids(2) = time_dim_id
                ndimids = 2
              endif
              strng = get_nc_vname("ps",0)
              if (coord_as_real) then
                !--- Use type float (real) for surface pressure
                ival41 = NF_FLOAT
              else
                !--- The default is to use type double for for surface pressure
                ival41 = NF_DOUBLE
              endif
              ret = nf_def_var(fid,trim(strng),ival41,ndimids,dimids,ps_id)
              call handle_err_nc ("nf_def_var...ps", ret, fid)
            else
              if (var%use_E) then
                if ( var%use_X .and. var%use_Y ) then
                  dimids(1) = lon_dim_id
                  dimids(2) = lat_dim_id
                  dimids(3) = ens_dim_id
                  dimids(4) = time_dim_id
                  ndimids = 4
                else if ( var%use_X ) then
                  dimids(1) = lon_dim_id
                  dimids(2) = ens_dim_id
                  dimids(3) = time_dim_id
                  ndimids = 3
                else if ( var%use_Y ) then
                  dimids(1) = lat_dim_id
                  dimids(2) = ens_dim_id
                  dimids(3) = time_dim_id
                  ndimids = 3
                else
                  dimids(1) = ens_dim_id
                  dimids(2) = time_dim_id
                  ndimids = 2
                endif
              else
                if ( var%use_X .and. var%use_Y ) then
                  dimids(1) = lon_dim_id
                  dimids(2) = lat_dim_id
                  dimids(3) = time_dim_id
                  ndimids = 3
                else if ( var%use_X ) then
                  dimids(1) = lon_dim_id
                  dimids(2) = time_dim_id
                  ndimids = 2
                else if ( var%use_Y ) then
                  dimids(1) = lat_dim_id
                  dimids(2) = time_dim_id
                  ndimids = 2
                else
                  dimids(1) = time_dim_id
                  ndimids = 1
                endif
              endif
              strng = get_nc_vname("ps",0)
              if (coord_as_real) then
                !--- Use type float (real) for surface pressure
                ival41 = NF_FLOAT
              else
                !--- The default is to use type double for for surface pressure
                ival41 = NF_DOUBLE
              endif
              ret = nf_def_var(fid,trim(strng),ival41,ndimids,dimids,ps_id)
              call handle_err_nc ("nf_def_var...ps", ret, fid)
            endif

            var%vids(6) = ps_id

            strng = "Surface Pressure"
            ival41 = len_trim(strng)
            ret = nf_put_att_text (fid,ps_id,"long_name",ival41,strng)
            call handle_err_nc ("nf_put_att_text", ret, fid)

            strng = "Pa"
            ival41 = len_trim(strng)
            ret = nf_put_att_text (fid,ps_id,"units",ival41,strng)
            call handle_err_nc ("nf_put_att_text", ret, fid)

            !--- Use the CF compliant standard name for surface pressure
            strng = "surface_air_pressure"
            ival41 = len_trim(strng)
            ret = nf_put_att_text (fid,ps_id,"standard_name",ival41,strng)
            call handle_err_nc ("nf_put_att_text", ret, fid)

            !--- Add any user defined attributes for "ps"
            call add_var_att(fid, ps_id, "ps", mode=0)
          else
            !--- Issue a warning about the missing surface pressure
            write(6,*)" "
            write(6,'(a)') &
              "*** WARNING *** Atm model levels are output but no surface pressure was supplied."
            write(6,'(a)') &
              "*** WARNING *** You may supply the name of a file containing surface pressure"
            write(6,'(a)') &
              '*** WARNING *** using the command line option "psfile=FNAME"'
            write(6,*)" "
          endif

        !--- Output ocn model levels (depth) ---
        case ("olev")
          strng = "Depth"
          ival41 = len_trim(strng)
          ret = nf_put_att_text (fid,lev_id,"long_name",ival41,strng)
          call handle_err_nc ("nf_put_att_text", ret, fid)

          strng = "m"
          ival41 = len_trim(strng)
          ret = nf_put_att_text (fid,lev_id,"units",ival41,strng)
          call handle_err_nc ("nf_put_att_text", ret, fid)

          !--- Depth levels are always positive down (meaning the direction in
          !--- which the coordinate values are increasing is down)
          strng = "down"
          ival41 = len_trim(strng)
          ret = nf_put_att_text (fid,lev_id,"positive",ival41,strng)
          call handle_err_nc ("nf_put_att_text", ret, fid)

        case default
          !--- Assume "raw" levels, meaning the actual ibuf4 values from the 8 word label
          !--- in each record read from the input file is used as the level value
          strng = "Raw Level"
          ival41 = len_trim(strng)
          ret = nf_put_att_text (fid,lev_id,"long_name",ival41,strng)
          call handle_err_nc ("nf_put_att_text", ret, fid)

          strng = "1"
          ival41 = len_trim(strng)
          ret = nf_put_att_text (fid,lev_id,"units",ival41,strng)
          call handle_err_nc ("nf_put_att_text", ret, fid)
      end select

      if (add_axis_attr) then
        strng = "Z"
        ival41 = len_trim(strng)
        ret = nf_put_att_text (fid,lev_id,"axis",ival41,strng)
        call handle_err_nc ("nf_put_att_text", ret, fid)
      endif

      !--- Add any user defined attributes for "lev"
      !--- Note: the name passed into add_var_att must be the original variable name
      !--- (ie the name defined above in the corresponding get_nc_vname parameter list)
      call tolower(var%ib4_out, strng)
      if ( trim(adjustl(strng)) .eq. "plev" ) then
        !--- Pressure levels are output
        call add_var_att(fid, lev_id, zdim_name, ccname="plev", mode=0)
      else
        call add_var_att(fid, lev_id, zdim_name, ccname="lev", mode=0)
      endif
    endif

    if (var%use_E) then
      !--- DEFINE --- ensemble
      if (coord_as_real) then
        !--- Use type float (real) for coordinate variables
        ival41 = NF_FLOAT
        ret = nf_def_var(fid,trim(edim_name),ival41,1_4,ens_dim_id,ens_id)
      else
        !--- The default is to use type int for the ensemble coordinate variable
        ival41 = NF_INT
        ret = nf_def_var(fid,trim(edim_name),ival41,1_4,ens_dim_id,ens_id)
      endif
      call handle_err_nc ("nf_def_var...ensemble", ret, fid)

      var%vids(8) = ens_id

      strng = "Ensemble Member"
      ival41 = len_trim(strng)
      ret = nf_put_att_text (fid,ens_id,"long_name",ival41,strng)
      call handle_err_nc ("nf_put_att_text", ret, fid)

      !--- Add any user defined attributes for "ensemble"
      !--- Note: the name passed into add_var_att must be the original variable name
      !--- (ie the name defined above in the corresponding get_nc_vname parameter list)
      call add_var_att(fid, ens_id, edim_name, ccname="ensemble", mode=0)
    endif

    !--- DEFINE --- The output variable
    !--- put the netcdf variable name into strng
    if (var%is_vdef) then
      !--- If this is a derived variable then use var "id" to
      !--- determine the netcdf variable name
      strng = get_nc_vname(var%id, 1)
    else
      !--- Otherwise use var "rec%name" to determine the netcdf variable name
      strng = get_nc_vname(var%rec%name, 1, label=var%rec%label, ftype=var%ftype)
    endif

    if ( var_as_real ) then
      var_type = NF_FLOAT
    else
      var_type = NF_DOUBLE
    endif

    if (verbose.gt.vbmax) then
      write(6,'(2a)')'define_ncout: About to define variable ',trim(strng)
    endif

    if (zonal) then
      if (is3d) then
        if (var%use_E) then
          dimids(1) = lat_dim_id
          dimids(2) = lev_dim_id
          dimids(3) = ens_dim_id
          dimids(4) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,4_4,dimids,vid)
        else
          dimids(1) = lat_dim_id
          dimids(2) = lev_dim_id
          dimids(3) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,3_4,dimids,vid)
        endif
        call handle_err_nc ("nf_def_var...vout", ret, fid)
      else
        if (var%use_E) then
          dimids(1) = lat_dim_id
          dimids(2) = ens_dim_id
          dimids(3) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,3_4,dimids,vid)
        else
          dimids(1) = lat_dim_id
          dimids(2) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,2_4,dimids,vid)
        endif
        call handle_err_nc ("nf_def_var...vout", ret, fid)
      endif
    else if (data_rec) then
      if (is3d) then
        dimids(1) = lon_dim_id
        dimids(2) = lev_dim_id
        dimids(3) = time_dim_id
        ret = nf_def_var(fid,trim(strng),var_type,3_4,dimids,vid)
        call handle_err_nc ("nf_def_var...vout", ret, fid)
      else
        dimids(1) = lon_dim_id
        dimids(2) = time_dim_id
        ret = nf_def_var(fid,trim(strng),var_type,2_4,dimids,vid)
        call handle_err_nc ("nf_def_var...vout", ret, fid)
      endif
    else
      if (var%use_X .and. var%use_Y .and. var%use_Z) then
        if (var%use_E) then
          dimids(1) = lon_dim_id
          dimids(2) = lat_dim_id
          dimids(3) = lev_dim_id
          dimids(4) = ens_dim_id
          dimids(5) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,5_4,dimids,vid)
        else
          dimids(1) = lon_dim_id
          dimids(2) = lat_dim_id
          dimids(3) = lev_dim_id
          dimids(4) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,4_4,dimids,vid)
        endif
        call handle_err_nc ("nf_def_var...vout", ret, fid)
      else if (var%use_X .and. var%use_Y) then
        if (var%use_E) then
          dimids(1) = lon_dim_id
          dimids(2) = lat_dim_id
          dimids(3) = ens_dim_id
          dimids(4) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,4_4,dimids,vid)
        else
          dimids(1) = lon_dim_id
          dimids(2) = lat_dim_id
          dimids(3) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,3_4,dimids,vid)
        endif
        call handle_err_nc ("nf_def_var...vout", ret, fid)
      else if (var%use_X .and. var%use_Z) then
        if (var%use_E) then
          dimids(1) = lon_dim_id
          dimids(2) = lev_dim_id
          dimids(3) = ens_dim_id
          dimids(4) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,4_4,dimids,vid)
        else
          dimids(1) = lon_dim_id
          dimids(2) = lev_dim_id
          dimids(3) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,3_4,dimids,vid)
        endif
        call handle_err_nc ("nf_def_var...vout", ret, fid)
      else if (var%use_Y .and. var%use_Z) then
        if (var%use_E) then
          dimids(1) = lat_dim_id
          dimids(2) = lev_dim_id
          dimids(3) = ens_dim_id
          dimids(4) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,4_4,dimids,vid)
        else
          dimids(1) = lat_dim_id
          dimids(2) = lev_dim_id
          dimids(3) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,3_4,dimids,vid)
        endif
        call handle_err_nc ("nf_def_var...vout", ret, fid)
      else if (var%use_X) then
        if (var%use_E) then
          dimids(1) = lon_dim_id
          dimids(2) = ens_dim_id
          dimids(3) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,3_4,dimids,vid)
        else
          dimids(1) = lon_dim_id
          dimids(2) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,2_4,dimids,vid)
        endif
        call handle_err_nc ("nf_def_var...vout", ret, fid)
      else if (var%use_Y) then
        if (var%use_E) then
          dimids(1) = lat_dim_id
          dimids(2) = ens_dim_id
          dimids(3) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,3_4,dimids,vid)
        else
          dimids(1) = lat_dim_id
          dimids(2) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,2_4,dimids,vid)
        endif
        call handle_err_nc ("nf_def_var...vout", ret, fid)
      else if (var%use_Z) then
        if (var%use_E) then
          dimids(1) = lev_dim_id
          dimids(2) = ens_dim_id
          dimids(3) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,3_4,dimids,vid)
        else
          dimids(1) = lev_dim_id
          dimids(2) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,2_4,dimids,vid)
        endif
        call handle_err_nc ("nf_def_var...vout", ret, fid)
      else
        !--- No spatial dimensions, only time and possibly ensemble dims
        if (var%use_E) then
          dimids(1) = ens_dim_id
          dimids(2) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,2_4,dimids,vid)
        else
          dimids(1) = time_dim_id
          ret = nf_def_var(fid,trim(strng),var_type,1_4,dimids,vid)
        endif
        call handle_err_nc ("nf_def_var...vout", ret, fid)
      endif
    endif

    !--- Add variable specific attributes
    if (var%is_vdef) then
      !--- If this is a derived variable then use var "id" as the
      !--- key to determine which (if any) meta data to use
      !--- At this point strng will contain the netcdf variable name
      call add_var_att(fid, vid, trim(strng), ccname=var%id, mode=1)
    else
      !--- Otherwise use var "rec%name" as the key
      !--- At this point strng will contain the netcdf variable name
      call add_var_att(fid, vid, trim(strng), ccname=var%rec%name, mode=1, label=var%rec%label)
    endif

    if (add_time_cell_methods .and. len_trim(time_cell_methods) .gt. 0) then
      strng = trim(time_cell_methods)
      ival41 = len_trim(strng)
      ret = nf_put_att_text (fid,vid,"cell_methods",ival41,strng)
      call handle_err_nc ("nf_put_att_text", ret, fid)
    endif

    if (add_fillvalue_attr) then
      if ( var_as_real ) then
        ret = nf_put_att_real (fid,vid,"_FillValue",var_type,1_4,fillvalue)
        call handle_err_nc ("nf_put_att_real", ret, fid)
      else
        !--- Do not explicitly add the _FillValue for the time being
        ret = nf_put_att_double (fid,vid,"_FillValue",var_type,1_4,fillvalue8)
        call handle_err_nc ("nf_put_att_real", ret, fid)
      endif
    endif

    !--- Assign vid to the variable id array that
    !--- is passed back to the calling routine
    var%vids(7) = vid

    !---------------------------------------------
    !--- Take the netcdf file out of define mode
    !--- Changes are checked and committed to disk
    !---------------------------------------------

    ret = nf_enddef(fid)
    call handle_err_nc ("nf_enddef", ret, fid)

    if (verbose.gt.vbmax) then
      write(6,'(a)')'define_ncout: Netcdf file successfully defined.'
    endif

    !----------------------------
    !--- Assign coordinate values
    !----------------------------

    if (var%use_X .and. .not.zonal) then
      !--- ASSIGN --- lon
      ret = nf_put_var_double (fid,lon_id,lon)
      call handle_err_nc ("nf_put_var_double: lon", ret, fid)
    endif

    if (var%use_Y .and..not.data_rec) then
      !--- ASSIGN --- lat
      ret = nf_put_var_double (fid,lat_id,lat)
      call handle_err_nc ("nf_put_var_double: lat", ret, fid)
    endif

    if (var%use_Z) then
      !--- ASSIGN --- lev
      if (reverse_levs) then
        allocate( wrk1d(nlev) )
        wrk1d(1:nlev) = lev(nlev:1:-1)
        lev(1:nlev) = wrk1d(1:nlev)
      endif

      ret = nf_put_var_double (fid,lev_id,lev)
      call handle_err_nc ("nf_put_var_double: lev", ret, fid)

      call tolower(var%ib4_out, strng)
      if ( trim(adjustl(strng)) .eq. "mlev" ) then
        if ( allocated(alev) .and. allocated(blev) ) then
          !--- ASSIGN --- alev and blev hybrid coefficients
          if (reverse_levs) then
            wrk1d(1:nlev) = alev(nlev:1:-1)
            alev(1:nlev) = wrk1d(1:nlev)
            wrk1d(1:nlev) = blev(nlev:1:-1)
            blev(1:nlev) = wrk1d(1:nlev)
          endif

          ret = nf_put_var_double (fid,alev_id,alev)
          call handle_err_nc ("nf_put_var_double: alev", ret, fid)

          ret = nf_put_var_double (fid,blev_id,blev)
          call handle_err_nc ("nf_put_var_double: blev", ret, fid)
        endif
      endif

      if (reverse_levs) then
        deallocate( wrk1d )
      endif
    endif

    if (var%use_E) then
      !--- ASSIGN --- ensemble
      ret = nf_put_var_int (fid,ens_id,var%ens)
      call handle_err_nc ("nf_put_var_double: ensemble", ret, fid)
    endif

    !--- Syncronize with data on disk
    ret = nf_sync(fid)
    call handle_err_nc ("nf_sync", ret, fid)

    if (verbose.gt.vbmax) then
      write(6,'(a)')'define_ncout: Coordinate data written to disk.'
    endif

  end subroutine define_ncout

  subroutine define_ncout_cmor(var)
    !======================================================================
    ! Create a netcdf file and define coordinates, variables and meta data
    ! Use cmor routines to define this data set
    !======================================================================

    use crec_subs, only : cvar_t, print_cvar_t
    use cmor_users_functions

    !--- grid_info defines
    !---   nlon, nlat, nlev, lon(nlon), lat(nlat), lev(nlev)
    !---   alev(nlev), blev(nlev)
    use grid_info

    use strings, only : tolower, toupper, split_on_delim

    use ccc_subs, only : model_levels

    use nccrip_params, only : time_units_attrib
    use nccrip_params, only : fillvalue, add_fillvalue_attr
    use nccrip_params, only : add_time_bnds
    use nccrip_params, only : add_time_cell_methods, time_cell_methods
    use nccrip_params, only : reverse_levs
    use nccrip_params, only : psfile, add_ps_to_nc
    use nccrip_params, only : runid
    use nccrip_params, only : verbose
    use nccrip_params, only : remove_cyclic_lon
    use nccrip_params, only : mip_table
    use nccrip_params, only : mip_var_name
    use nccrip_params, only : mip_var_units
    use nccrip_params, only : table_dir_cmor
    use nccrip_params, only : project
    use nccrip_params, only : outpath_cmor
    use nccrip_params, only : create_subdirs_cmor
    use nccrip_params, only : parent_runid
    use nccrip_params, only : parent_experiment_id
    use nccrip_params, only : experiment_id
    use nccrip_params, only : realization
    use nccrip_params, only : initialization_method
    use nccrip_params, only : physics_version
    use nccrip_params, only : forcing
    use nccrip_params, only : positive
    use nccrip_params, only : source
    use nccrip_params, only : global_comment
    use nccrip_params, only : var_comment
    use nccrip_params, only : original_name
    use nccrip_params, only : references
    use nccrip_params, only : model_id
    use nccrip_params, only : parent_experiment_rip
    use nccrip_params, only : branch_time
    use nccrip_params, only : branch_time_YMDH
    use nccrip_params, only : institution
    use nccrip_params, only : institute_id
    use nccrip_params, only : contact
    use nccrip_params, only : calendar
    use nccrip_params, only : grids_table_file
    use nccrip_params, only : cmor_dimensions

    implicit none

    !--- var contains info about the variable to be written to this file
    type(cvar_t) :: var

    !--- Local
    !--- All integer variables passed into cmor routines must be 4 btyes
    integer(kind=4) :: err_cmor, nc_dispose, create_subdirs
    integer(kind=4) :: ival41, ival42, ival43, ival44, ival45
    integer(kind=4) :: table_id_cmor
    integer(kind=4) :: fid, vid_cmor, idx, idx2, vbmax
    integer(kind=4) :: time_id_cmor
    integer(kind=4) :: xaxis_id_cmor, yaxis_id_cmor, zaxis_id_cmor
    integer(kind=4) :: zfactor_ap_cmor, zfactor_b_cmor, zfactor_ps_cmor
    integer(kind=4) :: basin_id, oline_id, rho_id, table_grids_id
    integer(kind=4) :: alt40_id, sza5_id, plev7_id, tau_id, dbze_id
    integer(kind=4) :: scatratio_id, site_id, site_grid_id, site_lev_grid_id
    integer(kind=4), allocatable :: dimids(:), dimids2(:)
    character(4096) :: data_licence
    character(512)  :: strng=" ", strng2=" "
    character(32)   :: dim_list(20), dim_list2(20)
    integer         :: ndim_list, ndim_list2

    character(8)  :: curr_date
    character(10) :: curr_time
    character(32) :: xcoord_name, xcoord_units
    character(32) :: ycoord_name, ycoord_units
    character(32) :: zcoord_name, zcoord_units
    real(kind=8)  :: aval8, bval8, cval8
    real(kind=8), allocatable :: awrk8(:), bwrk8(:), cwrk8(:)
    real(kind=8), allocatable :: dwrk8(:), ewrk8(:), fwrk8(:)
    real, allocatable :: awrk(:), bwrk(:)
    integer, allocatable :: iwrk(:)
    integer :: ntmp
    logical :: zonal

    !--- The name of the file containing the MIP table that is used
    !--- This will be of the form ProjectName_TableName
    character(64) :: mip_table_file = ' '

    !--- Define lat-lon coords of cfSites site locations
    integer(kind=4), parameter :: cfsites_n_stations = 150
    real(kind=8), dimension(cfsites_n_stations) :: lon_site = &
    (/ 290.000, 287.500, 285.000, 282.500, 280.000, 277.500, 275.000, 270.000, &
       265.000, 260.000, 255.000, 250.000, 245.000, 240.000, 234.900, 237.000, &
       235.000, 231.000, 227.000, 223.000, 219.000, 215.000, 211.000, 207.000, &
       203.000, 199.000, 195.000, 191.000, 187.000, 177.000, 166.900, 156.000, &
       147.400, 140.500, 135.500, 130.900, 262.500, 203.400, 298.000,   4.900, &
       145.000, 309.000, 220.000, 215.000, 234.800, 120.000, 332.000,   8.400, &
       116.800, 129.600,  91.900, 134.500,  14.100,  26.600, 254.900, 297.500, &
       306.600, 336.000, 334.000, 331.000, 325.000, 303.500, 298.500, 240.500, &
       238.000, 275.000, 265.000, 255.000, 245.000, 235.000, 235.000, 291.000, &
        62.000, 345.600, 150.000, 338.100, 189.800, 301.100,  11.950, 144.800, &
        69.300, 158.900, 279.000, 192.300,  90.000, 115.000, 265.000, 337.000, &
       358.560,   2.200,  93.700, 254.400, 307.250, 183.400,  72.400, 350.120, &
       189.100, 210.400,   0.000, 273.500, 153.970, 167.900, 320.000,  87.950, &
         0.000,   2.500,   2.500,   2.000,   2.500,   2.200, 358.500,   2.500, &
         2.500,   5.500, 343.000, 195.000, 128.900, 110.000, 123.200, 133.888, &
       295.333, 271.634, 254.993, 354.683,   5.059, 284.287, 243.982, 311.483, &
       254.900, 279.130, 351.750,   4.567, 169.689, 358.817,   6.944, 255.287, &
        34.782,  46.410, 335.201,  39.589,   5.510, 140.133,  26.462, 331.971, &
       340.91 , 334.50 , 67.500 , 116.7  , 274.05 , 26.0 /)
    real(kind=8), dimension(cfsites_n_stations) :: lat_site = &
    (/ -20.000, -20.000, -20.000, -20.000, -20.000, -20.000, -20.000, -18.500, &
       -17.000, -15.500, -14.000, -12.500, -11.000,  -9.500,  -8.000,  38.100, &
        35.000,  32.000,  29.000,  26.000,  23.000,  20.000,  17.000,  14.000, &
        11.000,   8.000,   5.000,   2.000,  -1.000,  -1.000,  -0.500,  -2.000, &
        -2.100,  -4.750,  -8.000, -12.400,  36.400,  71.300, -11.000,  52.000, &
       -42.000,  15.000,  30.000,  50.000,   8.000,  23.500,  39.000,  48.500, &
        32.500,  62.300,  31.400,   7.500,  52.200,  67.400,  54.000,  82.500, &
       -28.600,  41.000,  35.000,  29.000,  12.000,  15.000,  18.000,  33.000, &
        31.500,  -2.500,  -2.500,  -2.500,  -2.500,  -2.500,  18.000,   1.000, &
        13.000,  -7.970,  37.000,  64.100,  57.150, -62.200,  78.930,  13.600, &
       -49.200, -54.600,  27.000,   8.700,  12.000,  12.000,  10.000,   8.500, &
        51.140,  48.710, -20.100, -58.500,  47.670, -43.950,  -7.300, -40.350, &
        38.200, -17.500, -56.000, -42.700,  24.300, -29.030,  50.000,  65.780, &
         0.000,   3.500,   6.500,   9.500,  11.500,  13.500,  15.500,  18.000, &
        20.500,  23.000,  15.000,  76.000,  71.600,  88.000, -75.100, -23.798, &
        32.267,  40.067,  40.050,  50.217,  44.083,  36.905,  36.626, -27.533, &
        48.317,  34.250, -70.650,   8.533, -45.045,  60.133,  46.815,  50.205, &
        30.905,  24.910, -89.983, -69.005,  22.780,  36.050,  58.254,  39.091, &
        54.640,  54.300,  57.73,   68.93,   79.983,  -5.0 /)

    !-------------------------------------------------------------------------------
    !-------------------------------------------------------------------------------

    !--- vbmax sets a value for verbose, above which this subroutine will
    !--- write diagnostic messages to stdout
    vbmax=0

    !--- There must be a record associated with this variable
    if ( .not.associated(var%rec) ) then
      write(6,'(2a)')'define_ncout_cmor: Record not associated with file ',trim(var%file)
      call abort
    endif

    if (verbose.gt.vbmax) then
      write(6,'(a)')' '
      write(6,'(a)')'################################'
      write(6,'(a)')'define_ncout_cmor: Incomming variable'
      call print_cvar_t(var)
      call flush(6)
    endif

    !--- Identify whether or not the variable contains ZONL data
    if ( var%rec%kind .eq. "ZONL" ) then
      zonal = .true.
    else
      zonal = .false.
    endif

    !--- Set a default source attribute, if source is not provided
    if ( len_trim(source).le.0 ) then
      !--- CMOR requires this string to begin with whatever is in model_id
      call date_and_time(curr_date,curr_time)
      source = trim(adjustl(model_id))//" "//curr_date(1:4)
    endif

    !--- Check for required parameter definitions
    if (len_trim(mip_table).le.0) then
      write(6,'(a)')"define_ncout_cmor: A MIP table name is required on the command line."
      write(6,'(a)')"    e.g. mip_table=Amon or mip_table=day  ..."
      call abort
    endif

    if (len_trim(mip_var_name).le.0) then
      write(6,'(a)')"define_ncout_cmor: A MIP variable name is required on the command line."
      write(6,'(a)')"    e.g. mip_var_name=ta or mip_var_name=sfcWind  ..."
      call abort
    endif

    if (len_trim(project).le.0) then
      write(6,*)"define_ncout_cmor: A project name is required."
      call abort
    endif
  
    !--- Specify path where tables can be found
    !--- e.g. table_dir_cmor/CMIP5_3hr  or table_dir_cmor/CMIP5_Amon
    if ( len_trim(table_dir_cmor).le.0 ) then
      table_dir_cmor = '/home/rls/wrk/AR5/NC_convert/data/CMIP5_tables'
    endif

    !--- Define the name of the file that will contain the MIP table
    !--- Both project and mip_table must be defined by now
    mip_table_file=' '
    mip_table_file=trim(adjustl(project))//"_"//trim(adjustl(mip_table))
    if ( len_trim(table_dir_cmor).gt.0 ) then
      mip_table_file=trim(adjustl(table_dir_cmor))//"/"//trim(adjustl(mip_table_file))
    endif

    if (verbose.gt.0) then
      write(6,*)'Project: ',trim(project)
      write(6,*)'MIP table file name: ',trim(mip_table_file)
      write(6,*)'MIP variable name: ',trim(mip_var_name)
    endif

    !--- If cmor_dimensions is defined, create a list of dimension names
    !--- in "dim_list" to use with the current variable
    ndim_list=0
    if ( len_trim(cmor_dimensions).gt.0 ) then
      call split_on_delim(dim_list,ndim_list,cmor_dimensions," ")
    else
      write(6,'(a)')"define_ncout_cmor: A list of CMOR dimensions is required."
      call abort
    endif

    if (ndim_list.le.0) then
      write(6,'(a)')"define_ncout_cmor: Invalid CMOR dimensions definition."
      write(6,'(2a)')"                   cmor_dimensions = ",trim(cmor_dimensions)
      call abort
    endif

    if (verbose.gt.0) then
      do idx=1,ndim_list
        write(6,'(a,i2,2a)')'  dimension ',idx,' = ',trim(dim_list(idx))
      enddo
    endif

    if (verbose.gt.0) then
      write(6,*)'Output levels: ',trim(var%ib4_out)
      write(6,*)'use_X use_Y use_Z: ',var%use_X,var%use_Y,var%use_Z
    endif

    !--- Indicate whether existing netCDF files should be overwritten or not
    !--- nc_dispose = CMOR_REPLACE
    !--- nc_dispose = CMOR_PRESERVE
    !--- nc_dispose = CMOR_APPEND
    nc_dispose = CMOR_REPLACE

    !--- create_subdirs_cmor = 0 means do not create subdirs
    !--- create_subdirs_cmor = 1 means create subdirs
    create_subdirs = create_subdirs_cmor

    !--- Initialize cmor
    err_cmor = cmor_setup(inpath=trim(table_dir_cmor),       &
                          netcdf_file_action=CMOR_REPLACE,   &
                          exit_control=CMOR_EXIT_ON_MAJOR,   &
                          set_verbosity=CMOR_NORMAL,         &
                          create_subdirectories=create_subdirs)

    if (err_cmor.ne.0) then
      write(6,*)"define_ncout_cmor: cmor_setup error = ",err_cmor
      call abort
    endif

    if ( trim(adjustl(mip_table)) .eq. "fx" ) then
      parent_experiment_id = "N/A"
      parent_experiment_rip = "N/A"
      branch_time = 0
      branch_time_YMDH = " "
    endif

    !--- Define the cmor dataset and set global attributes
    ival41 = realization
    ival42 = initialization_method
    ival43 = physics_version
    aval8 = branch_time
    err_cmor = cmor_dataset(                                   &
       outpath=trim(outpath_cmor),                             &
       experiment_id=trim(experiment_id),                      &
       institution=trim(institution),                          &
       source=trim(source),                                    &
       calendar=trim(calendar),                                &
       realization=ival41,                                     &
       initialization_method=ival42,                           &
       physics_version=ival43,                                 &
       contact=trim(contact),                                  &
       comment=trim(global_comment),                           &
       references=trim(references),                            &
       model_id=trim(model_id),                                &
       forcing=trim(forcing),                                  &
       parent_experiment_id=trim(parent_experiment_id),        &
       parent_experiment_rip=trim(parent_experiment_rip),      &
       branch_time=aval8)

    if (err_cmor.ne.0) then
      write(6,*)"define_ncout_cmor: cmor_dataset error = ",err_cmor
      call abort
    endif

    !--- cmor_set_cur_dataset_attribute will override existing global attribute
    !--- definitions and/or create new global attributes (char only)
    if (len_trim(branch_time_YMDH).gt.0) then
      err_cmor = cmor_set_cur_dataset_attribute( 'branch_time_YMDH', &
                     trim(branch_time_YMDH))
      if (err_cmor.ne.0) then
        write(6,*)"define_ncout_cmor: cmor_set_cur_dataset_attribute error = ",err_cmor
        call abort
      endif
    endif

    if (len_trim(institute_id).gt.0) then
      err_cmor = cmor_set_cur_dataset_attribute( 'institute_id', &
                     trim(institute_id))
      if (err_cmor.ne.0) then
        write(6,*)"define_ncout_cmor: cmor_set_cur_dataset_attribute error = ",err_cmor
        call abort
      endif
    endif

    if (len_trim(runid).gt.0) then
      if ( trim(adjustl(mip_table)) .ne. "fx" ) then
        !--- Do not add the CCCma_runid attribute to "fx" variables
        err_cmor = cmor_set_cur_dataset_attribute( 'CCCma_runid', trim(runid) )
        if (err_cmor.ne.0) then
          write(6,*)"define_ncout_cmor: cmor_set_cur_dataset_attribute error = ",err_cmor
          call abort
        endif
      endif
    endif

    if (len_trim(parent_runid).gt.0) then
      if ( trim(adjustl(mip_table)) .ne. "fx" ) then
        !--- Do not add the CCCma_parent_runid attribute to "fx" variables
        err_cmor = cmor_set_cur_dataset_attribute( &
            'CCCma_parent_runid', trim(parent_runid) )
        if (err_cmor.ne.0) then
          write(6,*)"define_ncout_cmor: cmor_set_cur_dataset_attribute error = ",err_cmor
          call abort
        endif
      endif
    endif

    data_licence = define_data_licence()
    if (len_trim(data_licence).gt.0) then
      err_cmor = cmor_set_cur_dataset_attribute( &
          'CCCma_data_licence', trim(data_licence) )
      if (err_cmor.ne.0) then
        write(6,*)"define_ncout_cmor: cmor_set_cur_dataset_attribute error = ",err_cmor
        call abort
      endif
    endif

    !--- Load the required table into memory
    table_id_cmor  = cmor_load_table(trim(adjustl(mip_table_file)))

    !--- Set the the table to be used by subsequent calls to cmor routines
    call cmor_set_table(table_id_cmor)

    !--- Allocate space to hold dimension ids and initialize with a value that may be used
    !--- to identify missing ids prior to defining the variable below via cmor_variable
    if ( allocated(dimids) ) deallocate(dimids)
    allocate( dimids(ndim_list) )
    dimids(:)=-99

    !------------------------------
    !--- Define the time coordinate
    !------------------------------
    strng=" "
    idx2=-99
    !--- If the user has supplied cmor dimension names then check for
    !--- a name beginning with "time" and assign it to strng
    do idx=1,ndim_list
      strng2=" "
      call tolower(dim_list(idx),strng2)
      if ( strng2(1:4).eq."time" .and. len_trim(strng2).le.5 ) then
        strng = trim(dim_list(idx))
        idx2 = idx
        exit
      endif
    enddo

    if ( len_trim(strng).gt.0 ) then
      !--- One of the dimensions is time
      !--- The time axis is defined here, but time coordinate
      !--- values and bounds will be assigned elswhere
      time_id_cmor = cmor_axis( table=trim(mip_table_file),   &
                                table_entry=trim(strng),      &
                                units=trim(time_units_attrib),  &
                                length=1_4 )

      !--- Assign time_id_cmor to dimension id array used by cmor_variable
      dimids(idx2) = time_id_cmor

      !--- Assign time_id_cmor to the variable id array that
      !--- is passed back to the calling routine
      var%vids(1) = time_id_cmor

      var%use_T = .true.

    else
      var%use_T = .false.
    endif

    if (verbose.gt.0) then
      write(6,*)'use_T: ',var%use_T
    endif

    !--- Define spatial coordinate dimensions as appropriate
    xaxis_id_cmor   = -1
    yaxis_id_cmor   = -1
    zaxis_id_cmor   = -1
    site_id         = -1
    site_grid_id    = -1
    site_lev_grid_id= -1
    zfactor_ps_cmor = -1
    zfactor_ap_cmor = -1
    zfactor_b_cmor  = -1

    !--- Find the horizontal dimensions first
    !--- These horizontal dimids may be used below (e.g. with zfactor_ps)
    do idx=1,ndim_list
      strng2=" "
      call tolower(dim_list(idx),strng2)
      select case ( trim(adjustl(strng2)) )

        case ("longitude")
          if ( .not. var%use_X ) then
            write(6,*)"define_ncout_cmor: Dimemsion longitude required but use_X=F"
            call abort
          endif
          if ( .not. remove_cyclic_lon ) then
            !--- It is mandatory to remove the cyclic lon when cmor is used
            write(6,*)"define_ncout_cmor: You must use -rem_cyclic_lon with -cmor"
            call abort
          endif

          !--- It is necessecary to ensure that the longitude coord bounds array
          !--- does not contain a negative value at the start otherwise cmor will
          !--- complain that the first coordinate is not within the bounds supplied
          !--- even though it clearly is. The error from cmor is as follows
          !---     Error: axis longitude has values not within bounds at indice: 0:
          !---     0.000000 not within: 1.406250, 4.218750
          !--- resulting (apparently) from cmor shifting the longitude bounds values
          !--- because the first value was negative
          !---
          !--- Setting the first lower bound to the first coordinate value will
          !--- work around this bug in cmor
          if (lon_bnds(1).lt.0.0) lon_bnds(1) = lon(1)
 
          ival41 = nlon
          xaxis_id_cmor = cmor_axis(       &
              table=trim(mip_table_file),  &
              table_entry="longitude",     &
              units="degrees_east",        &
              length=ival41,               &
              coord_vals=lon,              &
              cell_bounds=lon_bnds )

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = xaxis_id_cmor

        case ("latitude")
          if ( .not. var%use_Y ) then
            write(6,*)"define_ncout_cmor: Dimemsion latitude required but use_Y=F"
            call abort
          endif
          ival41 = nlat
          yaxis_id_cmor = cmor_axis(       &
              table=trim(mip_table_file),  &
              table_entry="latitude",      &
              units="degrees_north",       &
              length=ival41,               &
              coord_vals=lat,              &
              cell_bounds=lat_bnds )

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = yaxis_id_cmor

        case ("site")
          !--- Index coordinate for CF station locations
          allocate( awrk(cfsites_n_stations) )
          awrk(1:cfsites_n_stations) = (/ (idx2, idx2=1,cfsites_n_stations) /)
          site_id = cmor_axis(            &
             table=trim(mip_table_file),  &
             table_entry='site',          &
             units='1',                   &
             length=cfsites_n_stations,   &
             coord_vals=awrk )
          deallocate( awrk )

          !--- The grids table is required to provide defs for i_index and j_index
          grids_table_file = trim(adjustl(project))//"_grids"
          table_grids_id = cmor_load_table(trim(adjustl(grids_table_file)))
          call cmor_set_table(table_grids_id)

          !--- Associate station indicies with lat/lon coordinates
          site_grid_id = cmor_grid(  &
             axis_ids=(/site_id/),   &
             latitude=lat_site,      &
             longitude=lon_site)

          xaxis_id_cmor = site_grid_id

          !--- Reset to the original cfSites table
          call cmor_set_table(table_id_cmor)

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = site_grid_id

      end select
    enddo

    !--- Now find the verical dimension
    do idx=1,ndim_list
      strng2=" "
      call tolower(dim_list(idx),strng2)
      select case ( trim(adjustl(strng2)) )

        case ("plevs", "plev3", "plev8")
          if ( .not. var%use_Z ) then
            write(6,*)"define_ncout_cmor: Dimemsion plevs required but use_Z=F"
            call abort
          endif
          !--- Store vertical levels and level bounds in temporary arrays
          !--- so we can change units if required
          if ( allocated(awrk8) ) deallocate( awrk8 )
          if ( allocated(bwrk8) ) deallocate( bwrk8 )
          allocate( awrk8(nlev), bwrk8(nlev+1) )

          !--- Assume input pressure levels are already in Pa
          awrk8(1:nlev)   = lev(1:nlev)
          bwrk8(1:nlev+1) = lev_bnds(1:nlev+1)

          ival41 = nlev
          zaxis_id_cmor = cmor_axis(              &
              table=trim(mip_table_file),         &
              table_entry=trim(adjustl(strng2)),  &
              units='Pa',                         &
              length=ival41,                      &
              coord_vals=awrk8,                   &
              cell_bounds=bwrk8)

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = zaxis_id_cmor

          deallocate( awrk8, bwrk8 )

        case ("alevel")
          if ( .not. var%use_Z ) then
            write(6,*)"define_ncout_cmor: Dimemsion alevel required but use_Z=F"
            call abort
          endif

          if (verbose.gt.10) then
            write(6,'(a,50g16.8)')'alevel eta: ',lev(1:nlev)
            write(6,'(a,50g16.8)')'alevel eta_bnds: ',lev_bnds(1:nlev+1)
          endif

          !--- Output levels are on atm model levels
          ival41 = nlev
          zaxis_id_cmor = cmor_axis(                 &
              table=trim(mip_table_file),            &
              table_entry="alternate_hybrid_sigma",  &
              units='1',                             &
              length=ival41,                         &
              coord_vals=lev,                        &
              cell_bounds=lev_bnds)

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = zaxis_id_cmor

          zfactor_ap_cmor = cmor_zfactor(   &
              zaxis_id=zaxis_id_cmor,       &
              zfactor_name='ap',            &
              axis_ids=(/zaxis_id_cmor/),   &
              units='Pa',                   &
              zfactor_values=alev,          &
              zfactor_bounds=alev_bnds)

          zfactor_b_cmor = cmor_zfactor(   &
              zaxis_id=zaxis_id_cmor,      &
              zfactor_name='b',            &
              axis_ids=(/zaxis_id_cmor/),  &
              units='1',                   &
              zfactor_values=blev,         &
              zfactor_bounds=blev_bnds)

          if ( trim(adjustl(mip_table)) .eq. "cfSites" ) then
            !--- Data is defined at 150 discrete sites whose locations are determined
            !--- by a "site" dimension pointed to by the integer xaxis_id_cmor
            zfactor_ps_cmor = cmor_zfactor(             &
                zaxis_id=zaxis_id_cmor,                 &
                zfactor_name='ps',                      &
                axis_ids=(/site_grid_id,time_id_cmor/), &
                units='Pa')

          else
            zfactor_ps_cmor = cmor_zfactor(   &
                zaxis_id=zaxis_id_cmor,       &
                zfactor_name='ps',            &
                axis_ids=(/xaxis_id_cmor,yaxis_id_cmor,time_id_cmor/),  &
                units='Pa')

          endif

        case ("alevhalf")
          if ( .not. var%use_Z ) then
            write(6,*)"define_ncout_cmor: Dimemsion alevhalf required but use_Z=F"
            call abort
          endif
          !write(6,*)"define_ncout_cmor: Dimemsion alevhalf required but not yet implimented."
          !call abort

          !--- Determine hybrid parameters for model interface levels
          if ( allocated(awrk8) ) deallocate( awrk8 )
          if ( allocated(bwrk8) ) deallocate( bwrk8 )
          if ( allocated(cwrk8) ) deallocate( cwrk8 )
          if ( allocated(dwrk8) ) deallocate( dwrk8 )
          if ( allocated(ewrk8) ) deallocate( ewrk8 )
          if ( allocated(fwrk8) ) deallocate( fwrk8 )
          allocate( awrk8(nlev), bwrk8(nlev+1) )
          allocate( cwrk8(nlev), dwrk8(nlev+1) )
          allocate( ewrk8(nlev), fwrk8(nlev+1) )
          !--- awrk8 = eta   bwrk8 = eta_bnds
          !--- cwrk8 = a     dwrk8 = a_bnds
          !--- ewrk8 = b     fwrk8 = b_bnds
          call model_levels(nlev,var%lev,.true.,awrk8,bwrk8,cwrk8,dwrk8,ewrk8,fwrk8)

          if (verbose.gt.10) then
            write(6,'(a,50g16.8)')'alevhalf eta: ',awrk8(1:nlev)
            write(6,'(a,50g16.8)')'alevhalf eta_bnds: ',bwrk8(1:nlev+1)
          endif

          !--- Output levels are on atm model interface levels
          ival41 = nlev
          zaxis_id_cmor = cmor_axis(                 &
              table=trim(mip_table_file),            &
              table_entry="alternate_hybrid_sigma",  &
              units='1',                             &
              length=ival41,                         &
              coord_vals=awrk8,                      &
              cell_bounds=bwrk8)

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = zaxis_id_cmor

          zfactor_ap_cmor = cmor_zfactor(   &
              zaxis_id=zaxis_id_cmor,       &
              zfactor_name='ap',            &
              axis_ids=(/zaxis_id_cmor/),   &
              units='Pa',                   &
              zfactor_values=cwrk8,         &
              zfactor_bounds=dwrk8)

          zfactor_b_cmor = cmor_zfactor(   &
              zaxis_id=zaxis_id_cmor,      &
              zfactor_name='b',            &
              axis_ids=(/zaxis_id_cmor/),  &
              units='1',                   &
              zfactor_values=ewrk8,         &
              zfactor_bounds=fwrk8)

          if ( trim(adjustl(mip_table)) .eq. "cfSites" ) then
            !--- Data is defined at 150 discrete sites whose locations are determined
            !--- by a "site" dimension pointed to by the integer xaxis_id_cmor
            zfactor_ps_cmor = cmor_zfactor(             &
                zaxis_id=zaxis_id_cmor,                 &
                zfactor_name='ps',                      &
                axis_ids=(/site_grid_id,time_id_cmor/), &
                units='Pa')

          else
            zfactor_ps_cmor = cmor_zfactor(   &
                zaxis_id=zaxis_id_cmor,       &
                zfactor_name='ps',            &
                axis_ids=(/xaxis_id_cmor,yaxis_id_cmor,time_id_cmor/),  &
                units='Pa')

          endif

          deallocate( awrk8, bwrk8, cwrk8, dwrk8, ewrk8, fwrk8 )

        case ("alev1")

          !--- This is a single level field (lowest model level) but requires
          !--- a vertical dimension as per the CMIP5 data request
          var%use_Z = .true.
          var%nlev = 1

          !--- Determine hybrid parameters for model levels
          if ( allocated(awrk8) ) deallocate( awrk8 )
          if ( allocated(bwrk8) ) deallocate( bwrk8 )
          if ( allocated(cwrk8) ) deallocate( cwrk8 )
          if ( allocated(dwrk8) ) deallocate( dwrk8 )
          if ( allocated(ewrk8) ) deallocate( ewrk8 )
          if ( allocated(fwrk8) ) deallocate( fwrk8 )

          !--- Determine hybrid coeffs for a predetermined set of levels
          !--- Note, ntmp needs to be a default integer type
          ntmp = 35

          allocate( iwrk(ntmp) )
          allocate( awrk8(ntmp), bwrk8(ntmp+1) )
          allocate( cwrk8(ntmp), dwrk8(ntmp+1) )
          allocate( ewrk8(ntmp), fwrk8(ntmp+1) )

          iwrk(1:ntmp) = (/ -102,-265,-612, 13, 23, 36, 52, 65, 82,104,130,164, &
                             207, 261, 329,398,466,531,592,648,698,742,780,813, &
                             841, 865, 885,902,916,930,944,958,972,986,995 /)
          !--- awrk8 = eta   bwrk8 = eta_bnds
          !--- cwrk8 = a     dwrk8 = a_bnds
          !--- ewrk8 = b     fwrk8 = b_bnds
          call model_levels(ntmp,iwrk,.false.,awrk8,bwrk8,cwrk8,dwrk8,ewrk8,fwrk8)

          if (verbose.gt.10) then
            write(6,'(a,50g16.8)')'alev1 eta: ',awrk8(1:ntmp)
            write(6,'(a,50g16.8)')'alev1 eta_bnds: ',bwrk8(1:ntmp+1)
          endif

          !--- Output levels are on atm model interface levels
          ival41 = ntmp
          zaxis_id_cmor = cmor_axis(                 &
              table=trim(mip_table_file),            &
              table_entry="alternate_hybrid_sigma",  &
              units='1',                             &
              length=1_4,                            &
              coord_vals=(/awrk8(ntmp)/),            &
              cell_bounds=(/bwrk8(ntmp),bwrk8(ntmp+1)/) )

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = zaxis_id_cmor

          zfactor_ap_cmor = cmor_zfactor(   &
              zaxis_id=zaxis_id_cmor,       &
              zfactor_name='ap',            &
              axis_ids=(/zaxis_id_cmor/),   &
              units='Pa',                   &
              zfactor_values=(/cwrk8(ntmp)/),         &
              zfactor_bounds=(/dwrk8(ntmp),dwrk8(ntmp+1)/) )

          zfactor_b_cmor = cmor_zfactor(   &
              zaxis_id=zaxis_id_cmor,      &
              zfactor_name='b',            &
              axis_ids=(/zaxis_id_cmor/),  &
              units='1',                   &
              zfactor_values=(/ewrk8(ntmp)/),         &
              zfactor_bounds=(/fwrk8(ntmp),fwrk8(ntmp+1)/) )

          zfactor_ps_cmor = cmor_zfactor(   &
              zaxis_id=zaxis_id_cmor,       &
              zfactor_name='ps',            &
              axis_ids=(/xaxis_id_cmor,yaxis_id_cmor,time_id_cmor/),  &
              units='Pa')

          deallocate( iwrk, awrk8, bwrk8, cwrk8, dwrk8, ewrk8, fwrk8 )

        case ("olevel")
          if ( .not. var%use_Z ) then
            if ( .not. (trim(adjustl(mip_var_name)) .eq. "hfsithermds") ) then
              write(6,*)"define_ncout_cmor: Dimemsion olevel required but use_Z=F"
              call abort
            endif
          endif
          !--- Output levels are ocean depths
          if ( trim(adjustl(mip_var_name)) .eq. "hfsithermds" ) then
            !--- heat_flux_into_sea_water_due_to_sea_ice_thermodynamics
            !--- This is a single level field for CanESM2 (top ocean level) but requires
            !--- a vertical dimension as per the CMIP5 data request
            !--- Assume input levels are ocean levels
            aval8 = 2.5d0       !--- mid point of first ocean level in meters
            bval8 = 0.d0
            cval8 = 2.d0*aval8
            zaxis_id_cmor = cmor_axis(          &
               table=trim(mip_table_file),      &
               table_entry='depth_coord',  &
               length=1_4,                   &
               units='m',                  &
               coord_vals=(/aval8/),           &
               cell_bounds=(/bval8,cval8/) )
            !--- Reset use_Z true. It will be false comming into this routine since nlev=1
            var%use_Z = .true.
          else
            ival41 = nlev
            zaxis_id_cmor = cmor_axis(       &
                table=trim(mip_table_file),  &
                table_entry='depth_coord',   &
                length=ival41,               &
                units='m',                   &
                coord_vals=lev,              &
                cell_bounds=lev_bnds)
          endif

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = zaxis_id_cmor

        case ("sdepth")
          !--- Output levels are soil depth
          if ( nlev.ne.3 ) then
            write(6,*)'define_ncout_cmor: Requested soil levels but nlev=',nlev
            write(6,*)'                   Expecting nlev = 3'
            call abort
          endif
          if ( allocated(awrk8) ) deallocate( awrk8 )
          if ( allocated(bwrk8) ) deallocate( bwrk8 )
          allocate( awrk8(nlev), bwrk8(nlev+1) )
          !--- awrk8 is soil levels
          awrk8(1) = 0.05d0
          awrk8(2) = 0.25d0
          awrk8(3) = 2.225d0
          !--- bwrk8 is soil level bounds
          bwrk8(1) = 0.d0
          bwrk8(2) = 0.1d0
          bwrk8(3) = 0.35d0
          bwrk8(4) = 4.1d0

          ival41 = nlev
          zaxis_id_cmor = cmor_axis(       &
              table=trim(mip_table_file),  &
              table_entry='sdepth',        &
              length=ival41,               &
              units='m',                   &
              coord_vals=awrk8,            &
              cell_bounds=bwrk8)

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = zaxis_id_cmor

          deallocate( awrk8, bwrk8 )

      end select
    enddo

    !--- Assign axis ids to the vids element of the current variable
    !--- so that these values are available to flush_var
    var%vids( 3) = xaxis_id_cmor
    var%vids( 4) = yaxis_id_cmor
    var%vids( 5) = zaxis_id_cmor
    var%vids( 6) = zfactor_ps_cmor
    var%vids( 9) = zfactor_ap_cmor
    var%vids(10) = zfactor_b_cmor

    !--- Check for uncommon dimension names and define as appropriate
    basin_id = -1
    rho_id = -1
    oline_id = -1
    do idx=1,ndim_list
      strng2=" "
      call tolower(dim_list(idx),strng2)
      select case ( trim(adjustl(strng2)) )

        case ("basin", "basins")
          !--- Typically ibuf7 indicates the ocean basin
          !---   ibuf7 = 0 for global_ocean
          !---   ibuf7 = 1 for atlantic_arctic_ocean
          !---   ibuf7 = 2 for indian_pacific_ocean
          !--- cmor expect ocean basins in the following order
          basin_id = cmor_axis(           &
             table=trim(mip_table_file),  &
             table_entry='basin',         &
             units='1',                   &  
             length=3_4,                  &
             coord_vals=(/ "atlantic_arctic_ocean", &
                           "indian_pacific_ocean ", &
                           "global_ocean         " /) )

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = basin_id

!xxx          !--- Handle special cases
!xxx          if ( trim(adjustl(mip_table)) .eq. "Omon" ) then
!xxx
!xxx            !--- dimensioned (latitude rho basin time)
!xxx            if ( trim(adjustl(mip_var_name)) .eq. "msftmrhoz"   .or. &
!xxx                 trim(adjustl(mip_var_name)) .eq. "msftmrhozba" .or. &
!xxx                 trim(adjustl(mip_var_name)) .eq. "msftyrhoz"   .or. &
!xxx                 trim(adjustl(mip_var_name)) .eq. "msftyrhozba" ) then
!xxx              !--- vars msftmrhoz,msftmrhozba,msftyrhoz,msftyrhozba from table Omon
!xxx              !--- These variables must be treated as a special case
!xxx              !--- dimensioned (latitude rho basin time) but appear in the
!xxx              !--- CCCma binary files in records similar to
!xxx              !--- GRID    185001  OVTM     27500       1     192        0  2
!xxx              !--- GRID    185001  OVTM     27500       1     192        1  2
!xxx              !--- GRID    185001  OVTM     27500       1     192        2  2
!xxx              !--- where ibuf7 indicates the basin
!xxx              !---    0 for global_ocean
!xxx              !---    1 for atlantic_arctic_ocean
!xxx              !---    2 for indian_pacific_ocean
!xxx              !--- and ibuf4 indicates the rho value
!xxx              !---    rho = ibuf4/1000 + 1000  (kg m-3)
!xxx              !--- allocate( field3d(ny,nz,3) )
!xxx
!xxx              !--- Set ib7 related components for this variable so that flush_var will
!xxx              !--- know that it needs to read a field with ib7 representing the "basin"
!xxx              !--- dimension for each time in the file
!xxx              var%use_ib7 = .true.
!xxx              var%nib7 = 3
!xxx              if ( associated(var%ib7) ) deallocate(var%ib7)
!xxx              allocate( var%ib7(var%nib7) )
!xxx              !--- Note the ibuf7 values are 0,1,2
!xxx              var%ib7(1:var%nib7) = (/ (idx2, idx2=0,var%nib7-1) /)
!xxx
!xxx              !--- Also increment the number of dimension associated with this variable
!xxx              !--- to accomodate the extra ibuf7 dimension
!xxx              var%ndims = var%ndims + 1
!xxx            endif
!xxx
!xxx            !--- dimensioned (latitude depth basin time)
!xxx            if ( trim(adjustl(mip_var_name)) .eq. "msftyyz"   .or. &
!xxx                 trim(adjustl(mip_var_name)) .eq. "msftmyz"   .or. &
!xxx                 trim(adjustl(mip_var_name)) .eq. "msftyyzba" .or. &
!xxx                 trim(adjustl(mip_var_name)) .eq. "msftmyzba" ) then
!xxx              !--- vars msftyyz,msftmyz,msftyyzba,msftmyzba from table Omon
!xxx              !--- They are dimensioned (latitude depth basin time) but appear in the
!xxx              !--- CCCma binary files in records similar to
!xxx              !--- ZONL    185001  OTBZ       100     192       1        0  1
!xxx              !--- ZONL    185001  OTBZ       100     192       1        1  1
!xxx              !--- ZONL    185001  OTBZ       100     192       1        2  1
!xxx              !--- where ibuf7 indicates the basin
!xxx              !---    0 for global_ocean
!xxx              !---    1 for atlantic_arctic_ocean
!xxx              !---    2 for indian_pacific_ocean
!xxx              !--- and ibuf4 indicates the ocean depth
!xxx              !--- The ibuf5 and ibuf6 values are transposed compared with msft_data
!xxx              !--- allocate( field3d(ny,nz,3) )
!xxx              !--- The ocean velocity grid and base levels for depth are used
!xxx              !--- ocn_tracer_grid = .true.
!xxx              !--- ocn_vel_grid    = .false.
!xxx              !--- ocn_base_levels = .true.
!xxx              !--- nlev_o = 41
!xxx
!xxx              !--- Set ib7 related components for this variable so that flush_var will
!xxx              !--- know that it needs to read a field with ib7 representing the "basin"
!xxx              !--- dimension for each time in the file
!xxx              var%use_ib7 = .true.
!xxx              var%nib7 = 3
!xxx              if ( associated(var%ib7) ) deallocate(var%ib7)
!xxx              allocate( var%ib7(var%nib7) )
!xxx              !--- Note the ibuf7 values are 0,1,2
!xxx              var%ib7(1:var%nib7) = (/ (idx2, idx2=0,var%nib7-1) /)
!xxx
!xxx              !--- Also increment the number of dimension associated with this variable
!xxx              !--- to accomodate the extra ibuf7 dimension
!xxx              var%ndims = var%ndims + 1
!xxx            endif
!xxx
!xxx            !--- dimensioned (latitude basin time)
!xxx            if ( trim(adjustl(mip_var_name)) .eq. "htovovrt"  .or. &
!xxx                 trim(adjustl(mip_var_name)) .eq. "sltovovrt" ) then
!xxx              !--- vars htovovrt,sltovovrt from table Omon
!xxx              !--- These variables must be treated as a special case
!xxx              !--- They are dimensioned (latitude basin time) but appear in the
!xxx              !--- CCCma binary files in records similar to
!xxx              !--- ZONL    185001  OVHT         1     192       1        0  2
!xxx              !--- ZONL    185001  OVHT         1     192       1        1  2
!xxx              !--- ZONL    185001  OVHT         1     192       1        2  2
!xxx              !--- where ibuf7 indicates the basin
!xxx              !---    0 for global_ocean
!xxx              !---    1 for atlantic_arctic_ocean
!xxx              !---    2 for indian_pacific_ocean
!xxx              !--- allocate( field2d(nx,3) )
!xxx
!xxx              !--- Set ib7 related components for this variable so that flush_var will
!xxx              !--- know that it needs to read a field with ib7 representing the "basin"
!xxx              !--- dimension for each time in the file
!xxx              var%use_ib7 = .true.
!xxx              var%nib7 = 3
!xxx              if ( associated(var%ib7) ) deallocate(var%ib7)
!xxx              allocate( var%ib7(var%nib7) )
!xxx              !--- Note the ibuf7 values are 0,1,2
!xxx              var%ib7(1:var%nib7) = (/ (idx2, idx2=0,var%nib7-1) /)
!xxx
!xxx              !--- Also increment the number of dimension associated with this variable
!xxx              !--- to accomodate the extra ibuf7 dimension
!xxx              var%ndims = var%ndims + 1
!xxx            endif
!xxx          endif

        case ("rho")
          !--- isopicnals (typically determined from ibuf4 values)
          !--- rho = ibuf4/1000 + 1000 kg m-3
          allocate( awrk8(var%nlev), bwrk8(var%nlev+1) )
          awrk8(:) = 0.d0
          awrk8(1:var%nlev) = dble(var%lev(1:var%nlev))/1000.d0 + 1000.d0
          bwrk8(1) = 1027.d0
          bwrk8(var%nlev+1) = 1039.d0
          do idx2=2,var%nlev
            bwrk8(idx2) = 0.5d0*(awrk8(idx2)+awrk8(idx2-1))
          enddo
          ival41 = var%nlev
          rho_id = cmor_axis(             &
             table=trim(mip_table_file),  &
             table_entry='rho',           &
             units='kg m-3',              &
             length=ival41,               &
             coord_vals=awrk8,             &
             cell_bounds=bwrk8)
          deallocate( awrk8, bwrk8 )

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = rho_id

        case ("oline")
          !--- This coordinate is used with variable mfo (table Omon)
          !--- Sea Water Transport across lines
          !--- Typical order written to CCCm atime series files
          !--- GRID     185001 VMFO       1       1       1       0       1
          !--- GRID     185001 VMFO       2       1       1       0       1
          !--- GRID     185001 VMFO       3       1       1       0       1
          !--- GRID     185001 VMFO       4       1       1       0       1
          !--- GRID     185001 VMFO       5       1       1       0       1
          !--- GRID     185001 VMFO       6       1       1       0       1
          !--- GRID     185001 VMFO       7       1       1       0       1
          !--- GRID     185001 VMFO       8       1       1       0       1
          !--- GRID     185001 VMFO       9       1       1       0       1
          !--- GRID     185001 VMFO      10       1       1       0       1
          !--- GRID     185001 VMFO      11       1       1       0       1
          !--- GRID     185001 VMFO      12       1       1       0       1
          !--- GRID     185001 VMFO      13       1       1       0       1
          !--- GRID     185001 VMFO      14       1       1       0       1
          !--- GRID     185001 VMFO      15       1       1       0       1
          oline_id = cmor_axis(           &
             table=trim(mip_table_file),  &
             table_entry='oline',         &
             units=' ',                   &
             length=15_4,                 &
             coord_vals=(/                &
               "barents_opening                ",  &
               "bering_strait                  ",  &
               "canadian_archipelago           ",  &
               "denmark_strait                 ",  &
               "drake_passage                  ",  &
               "english_channel                ",  &
               "pacific_equatorial_undercurrent",  &
               "faroe_scotland_channel         ",  &
               "florida_bahamas_strait         ",  &
               "fram_strait                    ",  &
               "iceland_faroe_channel          ",  &
               "indonesian_throughflow         ",  &
               "mozambique_channel             ",  &
               "taiwan_luzon_straits           ",  &
               "windward_passage               "/) )

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = oline_id

        case ("alt40")
          !--- This vertical coordinate is used with CFMIP monthly offline data (table cfOff)
          if ( var%nlev .ne. 40 ) then
            write(6,*)'define_ncout_cmor: Requested alt40 coordinate but nlev=',var%nlev
            call abort
          endif
          allocate( awrk8(var%nlev), bwrk8(var%nlev+1) )
          awrk8(1:var%nlev) = var%lev(1:var%nlev)
          bwrk8(1:var%nlev+1) = (/ 0.,480.,960.,1440.,1920., &
            2400.,2880.,3360.,3840.,                 &
            4320.,4800.,5280.,5760.,                 &
            6240.,6720.,7200.,7680.,                 &
            8160.,8640.,9120.,9600.,                 &
            10080.,10560.,11040.,11520.,             &
            12000.,12480.,12960.,13440.,             &
            13920.,14400.,14880.,15360.,             &
            15840.,16320.,16800.,17280.,             &
            17760.,18240.,18720.,19200. /)
          ival41 = var%nlev
          alt40_id = cmor_axis(          &
            table=trim(mip_table_file),  &
            table_entry="alt40",         &
            units='m',                   &
            length=ival41 ,              &
            coord_vals=awrk8,            &
            cell_bounds=bwrk8 )
          deallocate( awrk8, bwrk8 )

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = alt40_id

        case ("sza5")
          !--- This coordinate is used with CFMIP data (var parasolRefl)
          if ( allocated(awrk8) ) deallocate( awrk8 )
          allocate( awrk8(5) )
          awrk8(1:5) = (/0.d0, 20.d0, 40.d0, 60.d0, 80.d0/)
          sza5_id = cmor_axis(           &
            table=trim(mip_table_file),  &
            table_entry="sza5",          &
            units="degree",              &
            length=5_4,                  &
            coord_vals=awrk8 )
          deallocate( awrk8 )

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = sza5_id

        case ("plev7")
          !--- This coordinate is used with CFMIP data (var clisccp)
          !--- clisccp is cloud_area_fraction_in_atmosphere_layer
          !--- clisccp is a 5D variable that requires extra special attention
          !--- dimension (longitude latitude plev7 tau time) 
          !--- where plev7 is pressure levels and tau is optical thickness
          !---   plev7 = 90000. 74000. 62000. 50000. 37500. 24500. 9000.
          !---     tau = 0.15 0.8 2.45 6.5 16.2 41.5 100.
          !--- dimids(1:5) = (/ xaxis_id, yaxis_id, plev7_id, tau_id, time_id /)
          if (var%nlev.ne.7) then
            write(6,*)'define_ncout_cmor: Requested plev7 coordinate but nlev=',var%nlev
            write(6,*)'                   plev7 must have exactly 7 levels.'
            call abort
          endif
          allocate( awrk8(7), bwrk8(8) )
          awrk8(1:7) = (/ 90000., 74000., 62000., 50000., 37500., 24500., 9000. /)
          bwrk8(1:8) = (/ 100000.0, 80000.0, 68000.0, 56000.0   &
                         ,44000.0, 31000.0, 18000.0, 0.0 /)
          plev7_id = cmor_axis(   &
            table=trim(mip_table_file),&
            table_entry="plev7",  &
            units='Pa',           &
            length=7_4,           &
            coord_vals=awrk8,     &
            cell_bounds=bwrk8 )
          deallocate( awrk8, bwrk8 )

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = plev7_id

        case ("tau")
          !--- This coordinate is used with CFMIP data (var clisccp from cfMon and cfDay tables)
          !--- clisccp is cloud_area_fraction_in_atmosphere_layer
          !--- clisccp is a 5D variable that requires extra special attention
          !--- dimension (longitude latitude plev7 tau time) 
          !--- where plev7 is pressure levels and tau is optical thickness
          !---   plev7 = 90000. 74000. 62000. 50000. 37500. 24500. 9000.
          !---     tau = 0.15 0.8 2.45 6.5 16.2 41.5 100.
          !--- dimids(1:5) = (/ xaxis_id, yaxis_id, plev7_id, tau_id, time_id /)
          allocate( awrk8(7), bwrk8(8) )
          awrk8(1:7) = (/ 0.15, 0.8, 2.45, 6.5, 16.2, 41.5, 100. /)
          bwrk8(1:8) = (/ 0.0, 0.3, 1.3, 3.6, 9.4, 23.0, 60.0, 100000. /)
          tau_id = cmor_axis(   &
            table=trim(mip_table_file),&
            table_entry="tau",  &
            units='1',          &
            length=7_4,         &
            coord_vals=awrk8,   &
            cell_bounds=bwrk8 )
          deallocate( awrk8, bwrk8 )

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = tau_id

        case ("dbze")
          !--- This coordinate is used with CFMIP data (var cfadDbze94 from cfOff table)
          allocate( awrk8(15), bwrk8(16) )
          awrk8(1:15) = (/ -47.5, -42.5, -37.5, -32.5, -27.5, -22.5, -17.5, &
                           -12.5, -7.5, -2.5, 2.5, 7.5, 12.5, 17.5, 22.5 /)
          bwrk8(1:16) = (/ -50., -45., -40., -35., -30., -25., -20., -15.,  &
                           -10., -5., 0., 5., 10., 15., 20., 25. /)
          dbze_id = cmor_axis(           &
            table=trim(mip_table_file),  &
            table_entry="dbze",          &
            units='dBZ',                 &
            length=15_4,                 &
            coord_vals=awrk8,            &
            cell_bounds=bwrk8 )
          deallocate( awrk8, bwrk8 )

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = dbze_id

          if ( trim(adjustl(mip_var_name)) .eq. "cfadDbze94" ) then
            !--- Set ib7 related components for this variable so that flush_var will
            !--- know that it needs to read a 4d field (with ib7 representing the 4th
            !--- dimension) for each time in the file
            var%use_ib7 = .true.
            var%nib7 = 15
            if ( associated(var%ib7) ) deallocate(var%ib7)
            allocate( var%ib7(var%nib7) )
            var%ib7(1:var%nib7) = (/ (idx2, idx2=1,var%nib7) /)
          endif

        case ("scatratio")
          !--- This coordinate is used with CFMIP data (var cfadLidarsr532 from cfOff table)
          !--- backscattering ratio
          allocate( awrk8(15), bwrk8(16) )
          awrk8(1:15) = (/ 0.005, 0.605, 2.1, 4., 6., 8.5, 12.5, 17.5, &
                           22.5, 27.5, 35., 45., 55., 70., 50040. /)
          bwrk8(1:16) = (/ 0., 0.01, 1.2, 3., 5., 7., 10., 15., 20.,  &
                           25., 30., 40., 50., 60., 80., 100000. /)
          scatratio_id = cmor_axis(      &
            table=trim(mip_table_file),  &
            table_entry="scatratio",     &
            units='1',                   &
            length=15_4,                 &
            coord_vals=awrk8,            &
            cell_bounds=bwrk8 )
          deallocate( awrk8, bwrk8 )

          !--- Assign this id to the dimension id array used by cmor_variable
          dimids(idx) = scatratio_id

          if ( trim(adjustl(mip_var_name)) .eq. "cfadLidarsr532" ) then
            !--- Set ib7 related components for this variable so that flush_var will
            !--- know that it needs to read a 4d field (with ib7 representing the 4th
            !--- dimension) for each time in the file
            var%use_ib7 = .true.
            var%nib7 = 15
            if ( associated(var%ib7) ) deallocate(var%ib7)
            allocate( var%ib7(var%nib7) )
            var%ib7(1:var%nib7) = (/ (idx2, idx2=1,var%nib7) /)
          endif

      end select
    enddo

    if ( var%use_ib7 ) then
      !--- Increment the number of dimension associated with this variable
      !--- to accomodate the extra ibuf7 dimension
      var%ndims = var%ndims + 1
    endif


!xxx  if (msft_data) then
!xxx    !--- vars msftmrhoz,msftmrhozba,msftyrhoz,msftyrhozba from table Omon
!xxx    !--- These variables must be treated as a special case
!xxx    !--- For msfta_data ---
!xxx    !--- They are dimensioned (latitude rho basin time) but appear in the
!xxx    !--- CCCma binary files in records similar to
!xxx    !--- GRID    185001  OVTM     27500       1     192        0  2
!xxx    !--- GRID    185001  OVTM     27500       1     192        1  2
!xxx    !--- GRID    185001  OVTM     27500       1     192        2  2
!xxx    !--- where ibuf7 indicates the basin
!xxx    !---    0 for global_ocean
!xxx    !---    1 for atlantic_arctic_ocean
!xxx    !---    2 for indian_pacific_ocean
!xxx    !--- and ibuf4 indicates the rho value
!xxx    !---    rho = ibuf4/1000 + 1000  (kg m-3)
!xxx    allocate( field3d(ny,nz,3) )
!xxx  else if (msft_zba_data) then
!xxx    !--- vars msftyyz,msftmyz,msftyyzba,msftmyzba from table Omon
!xxx    !--- For msfta_zba_data ---
!xxx    !--- They are dimensioned (latitude depth basin time) but appear in the
!xxx    !--- CCCma binary files in records similar to
!xxx    !--- ZONL    185001  OTBZ       100     192       1        0  1
!xxx    !--- ZONL    185001  OTBZ       100     192       1        1  1
!xxx    !--- ZONL    185001  OTBZ       100     192       1        2  1
!xxx    !--- where ibuf7 indicates the basin
!xxx    !---    0 for global_ocean
!xxx    !---    1 for atlantic_arctic_ocean
!xxx    !---    2 for indian_pacific_ocean
!xxx    !--- and ibuf4 indicates the ocean depth
!xxx    !--- The ibuf5 and ibuf6 values are transposed compared with msft_data
!xxx    allocate( field3d(ny,nz,3) )
!xxx    !--- The ocean velocity grid and base levels for depth are used
!xxx    ocn_tracer_grid = .true.
!xxx    ocn_vel_grid    = .false.
!xxx    ocn_base_levels = .true.
!xxx    nlev_o = 41
!xxx  else if (tovrt_data) then
!xxx    !--- vars htovovrt,sltovovrt from table Omon
!xxx    !--- These variables must be treated as a special case
!xxx    !--- They are dimensioned (latitude basin time) but appear in the
!xxx    !--- CCCma binary files in records similar to
!xxx    !--- ZONL    185001  OVHT         1     192       1        0  2
!xxx    !--- ZONL    185001  OVHT         1     192       1        1  2
!xxx    !--- ZONL    185001  OVHT         1     192       1        2  2
!xxx    !--- where ibuf7 indicates the basin
!xxx    !---    0 for global_ocean
!xxx    !---    1 for atlantic_arctic_ocean
!xxx    !---    2 for indian_pacific_ocean
!xxx    allocate( field2d(nx,3) )

    if ( any(dimids(:).eq.-99) ) then
      !--- One or more dimension id was not defined
      !--- Assume this was because the dimension in question was a singlton dimension
      !--- and cmor will define this type of dimension internally
      idx2 = ndim_list - count(dimids(:).eq.-99)
      if ( allocated(dimids2) ) deallocate( dimids2 )
      allocate( dimids2(idx2) )
      idx2 = 0
      dim_list2(:) = " "
      do idx = 1,ndim_list
        if (dimids(idx).eq.-99) then
          if (verbose.gt.1) then
            write(6,'(2a)')'define_ncout_cmor: Ignoring dimension ',trim(dim_list(idx))
          endif
          cycle
        endif
        idx2 = idx2+1
        dimids2(idx2) = dimids(idx)
        dim_list2(idx2) = dim_list(idx)
      enddo

      !--- Reallocate dimids and assign it with the list of valid ids now in dimids2
      deallocate(dimids)
      allocate( dimids(idx2) )
      dimids(1:idx2) = dimids2(1:idx2)
      deallocate( dimids2 )

      !--- Assign dim_list with the list of coord names now in dim_list2
      dim_list(:) = " "
      dim_list(1:idx2) = dim_list2(1:idx2)
    endif

    if (verbose.gt.vbmax) then
      write(6,'(a,10i6)')'define_ncout_cmor: dimids = ',dimids(:)
      write(6,'(a,$)')'define_ncout_cmor: dim names ='
      do idx=1,size(dimids)
        write(6,'(2a,$)')' ',trim(dim_list(idx))
      enddo
      write(6,*)
      call flush(6)
    endif

    !--- Define the variable
    if ( trim(adjustl(mip_var_name)) .eq. "basin" ) then
      !--- "basin" is an integer variable
      !--- cmor chokes on the "missing_value=1.0e38" parameter
      vid_cmor = cmor_variable(            &
        table=trim(mip_table_file),        &
        table_entry=trim(mip_var_name),    &
        units=trim(mip_var_units),         &
        axis_ids=dimids,                   &
        original_name=trim(original_name), &
        comment=trim(var_comment) )

      !--- Create an integer 2d array to hold the basin field
      !--- allocate( ifield2d(size(field2d,1),size(field2d,2)) )

    else

      !--- if ( trim(adjustl(mip_var_name)) .eq. "tro3" ) then
        !--- The variable comment for tro3 is too long to be read in a namelist using pgf90
        !--- It is also too long for cmor which has an internally hard coded
        !--- limit of 1024 on all strings.
        !--- This comment will need to be inserted using ncatted after cmor creates
        !--- the netcdf file
        !--- The comment is left here as documentation
        !---
        !--- var_comment="The CanESM2 simulations used specified zonally and monthly-averaged " &
        !--- //"ozone that was developed from the CMIP5-specified ozone database  described in " &
        !--- //"Cionni et al. (Atmos. Chem. Phys, 11, 11267-11292, 2011). " &
        !--- //"Ozone over the historical period (1850-2009) is identical to the  original AR5 database," &
        !--- //" except that it is zonally averaged. From 2010, ozone in the troposphere is also " &
        !--- //"identical to the original AR5 database for all RCPs, though zonally averaged, " &
        !--- //"while ozone in the stratosphere has been modified from the CMIP5-specified ozone " &
        !--- //"database. During this  future period stratospheric ozone is derived by combining " &
        !--- //"two separate terms derived from multiple linear regression (MLR). " &
        !--- //"The first term is calculated using MLR of ozone on to equivalent effective stratospheric" &
        !--- //" chlorine (EESC) from the historical period, extended into the future " &
        !--- //"using predictions of EESC from a suite of the CCMVal-2 models used to " &
        !--- //"produce the original future ozone predictions. The CCMVal-2 timeseries " &
        !--- //"of future ozone was independently fitted to an EESC and a linear trend " &
        !--- //"using MLR. The linear trend term from the models was the second term " &
        !--- //"used to construct the future ozone, combined with the EESC term  described above. " &
        !--- //"Construction of the ozone timeseries in this manner helped ensure the response " &
        !--- //"of ozone to EESC in the historical period was equal to the response of ozone to EESC " &
        !--- //"in the future, as halogen  concentrations decrease."

        !--- Ensure that the variable comment is blank
        !--- var_comment=" "
      !--- endif

      vid_cmor = cmor_variable(            &
        table=trim(mip_table_file),        &
        table_entry=trim(mip_var_name),    &
        units=trim(mip_var_units),         &
        axis_ids=dimids,                   &
        original_name=trim(original_name), &
        positive=trim(positive),           &
        comment=trim(var_comment),         &
        missing_value=fillvalue )
    endif

    !--- Assign vid_cmor to the variable id array that
    !--- is passed back to the calling routine
    var%vids(7) = vid_cmor

    deallocate( dimids )

    if (verbose.gt.vbmax) then
      write(6,'(4a)')'define_ncout_cmor: Defined variable ',trim(mip_var_name), &
        ' from table ',trim(mip_table)
      call flush(6)
    endif

  end subroutine define_ncout_cmor

  character(len=4096) function define_data_licence() result(data_licence)
    !===============================================================================
    ! Define the CCCma data licence that will be attached to all output netcdf files
    !===============================================================================
    data_licence = " "
    data_licence = '1) GRANT OF LICENCE - The Government of Canada (Environment Canada) is the ' //char(10) &
    //'owner of all intellectual property rights (including copyright) that may exist in this Data ' //char(10) &
    //'product. You (as "The Licensee") are hereby granted a non-exclusive, non-assignable, ' //char(10) &
    //'non-transferable unrestricted licence to use this data product for any purpose including ' //char(10) &
    //'the right to share these data with others and to make value-added and derivative ' //char(10) &
    //"products from it. This licence is not a sale of any or all of the owner's rights." //char(10) &
    //'2) NO WARRANTY - This Data product is provided "as-is"; it has not been designed or ' //char(10) &
    //"prepared to meet the Licensee's particular requirements. Environment Canada makes no " //char(10) &
    //'warranty, either express or implied, including but not limited to, warranties of ' //char(10) &
    //'merchantability and fitness for a particular purpose. In no event will Environment Canada ' //char(10) &
    //'be liable for any indirect, special, consequential or other damages attributed to the '  //char(10) &
    //"Licensee's use of the Data product."
  end function define_data_licence

  subroutine nc_write_field(var,field,nx,ny,nz,ne,nt,curr_time,time_bnds,ps)
    !======================================================================
    ! Write a single 2D field to a previously defined netcdf file.
    ! This is typically a horizontal grid at a single level and time
    ! The level and time indicies for this field are passed in nz and nt
    !======================================================================

    use crec_subs, only : cvar_t, print_cvar_t

    use nccrip_params, only : verbose
    use nccrip_params, only : add_time_bnds
    use nccrip_params, only : psfile, add_ps_to_nc
    use nccrip_params, only : time_units

    implicit none

    !--- var contains info about the variable to be written to this file
    type(cvar_t) :: var

    integer :: nx, ny, nz, ne, nt
    real(kind=4), intent(in), dimension(:,:) :: field
    real(kind=4), intent(in), dimension(:,:), optional :: ps
    real(kind=8), intent(in)                  :: curr_time
    real(kind=8), intent(in), dimension(:,:) :: time_bnds

    !--- Local
    integer(kind=4) :: ret, fid
    integer :: vbmax
    logical :: zonal
    integer(kind=4) :: start(7),nvals(7)
    integer(kind=4) :: tid, tbid, psid, vid
    integer(kind=4) :: ntime, nwrds, idx, ival41
    real(kind=8), allocatable :: time_val(:), time_bnds_val(:,:)
    integer(kind=8) :: itime, itime1_bnds, itime2_bnds
    integer(kind=8), parameter :: sec_per_year = 31536000
    integer(kind=8), parameter :: sec_per_day  =    86400
    integer(kind=8), parameter :: sec_per_hour =     3600
    integer(kind=8), parameter :: sec_per_min  =       60

    if ( .not.associated(var%rec) ) then
      write(6,'(a)')'nc_write_field: No associated record for the variable.'
      call print_cvar_t( var )
      call abort
    endif

    if ( .not.associated(var%rec%ibuf) ) then
      write(6,'(a)')'nc_write_field: No associated ibuf for the variable'
      call print_cvar_t( var )
      call abort
    endif

    !--- vbmax sets a value for verbose, above which this subroutine will
    !--- write diagnostic messages to stdout
    vbmax=5

    !--- Identify whether or not the variable contains ZONL data
    if ( var%rec%kind .eq. "ZONL" ) then
      zonal = .true.
    else
      zonal = .false.
    endif

    !--- nwrds is used when writing TIME records
    nwrds = var%rec%ibuf(5) * var%rec%ibuf(6)

    fid  = var%fid

    tid  = var%vids(1)
    tbid = var%vids(2)
    psid = var%vids(6)
    vid  = var%vids(7)

    start(:) = 1
    nvals(:) = 0

    !--- Get the number of time slices currently written to the file
    ret = nf_inq_dimlen(fid, tid, ntime)
    call handle_err_nc ("nf_inq_dimlen", ret, fid)
    if (ntime .lt. 0) then
      write(6,'(a)')'nc_write_field: cannot determine current time index.'
      call abort
    endif

    if ( var%rec%kind .eq. "TIME" ) then
      !--- TIME records require special handling
      if (var%use_Z) then
        if (var%nens .gt. 0) then
          !--- There are multiple ensemble members
          if (nz == 1 .and. ne == 1) then
            !--- Write to the next nwrds in time only on the first ensemble member and first level
            ntime = ntime + 1
          else
            !--- Otherwise write the current ensemble for the previous nwrds in time
            ntime = ntime - nwrds + 1
          endif
        else
          if ( nz == 1 ) then
            !--- Increment ntime to point to the next unwritten time record
            ntime = ntime + 1
          else
            !--- Otherwise write the current level for the previous nwrds in time
            !--- This will be over the same time interval as the first level
            ntime = ntime - nwrds + 1
          endif
        endif
      else
        if (var%nens .gt. 0) then
          !--- There are multiple ensemble members
          if (ne.eq.1) then
            !--- Write to the next nwrds in time only on the first ensemble member
            ntime = ntime + 1
          else
            !--- Otherwise write the current ensemble for the previous nwrds in time
            ntime = ntime - nwrds + 1
          endif
        else
          !--- Increment ntime to point to the next unwritten time record
          ntime = ntime + 1
        endif
      endif
      !--- Write as many time coordinate values as there are input values
      if (allocated(time_val)) deallocate(time_val)
      allocate( time_val(nwrds), time_bnds_val(2,nwrds) )
      if ( associated(var%rec%time) ) then
        !--- Use info in this time record to assign time_val
        if ( var%rec%time%interval_secs .le. 0 ) then
          write(6,'(a)')'nc_write_field: A time record exists but interval_secs is out of range.'
          write(6,'(a,i6)')'    interval_secs = ', var%rec%time%interval_secs
          call abort
        endif
        do idx=1,nwrds
          !--- itime is time in seconds since the start of this TIME record
          itime = var%rec%time%secs + (idx+ntime-2)*var%rec%time%interval_secs
          itime1_bnds = itime - var%rec%time%interval_secs/2
          itime2_bnds = itime + var%rec%time%interval_secs/2
          if ( trim(adjustl(time_units)) .eq. "years" ) then
            time_val(idx) = dble(itime)/dble(sec_per_year)
            time_bnds_val(1,idx) = dble(itime1_bnds)/dble(sec_per_year)
            time_bnds_val(2,idx) = dble(itime2_bnds)/dble(sec_per_year)
          else if ( trim(adjustl(time_units)) .eq. "days" ) then
            time_val(idx) = dble(itime)/dble(sec_per_day)
            time_bnds_val(1,idx) = dble(itime1_bnds)/dble(sec_per_day)
            time_bnds_val(2,idx) = dble(itime2_bnds)/dble(sec_per_day)
          else if ( trim(adjustl(time_units)) .eq. "hours" ) then
            time_val(idx) = dble(itime)/dble(sec_per_hour)
            time_bnds_val(1,idx) = dble(itime1_bnds)/dble(sec_per_hour)
            time_bnds_val(2,idx) = dble(itime2_bnds)/dble(sec_per_hour)
          else if ( trim(adjustl(time_units)) .eq. "minutes" ) then
            time_val(idx) = dble(itime)/dble(sec_per_min)
            time_bnds_val(1,idx) = dble(itime1_bnds)/dble(sec_per_min)
            time_bnds_val(2,idx) = dble(itime2_bnds)/dble(sec_per_min)
          else if ( trim(adjustl(time_units)) .eq. "seconds" ) then
            time_val(idx) = dble(itime)
            time_bnds_val(1,idx) = dble(itime1_bnds)
            time_bnds_val(2,idx) = dble(itime2_bnds)
          else
            write(6,*)'nc_write_field: Invalid time units --> ',trim(time_units),' <--'
            call abort
          endif
        enddo
      else
        !--- Use index values when no time info is available
        do idx=1,nwrds
          time_val(idx) = idx+ntime-1
          time_bnds_val(1,idx) = (idx+ntime-1)*1.d0 - 0.5d0
          time_bnds_val(2,idx) = (idx+ntime-1)*1.d0 + 0.5d0
        enddo
      endif
      start(1) = ntime
      nvals(1) = nwrds
      if ( verbose.gt.vbmax ) then
        write(6,'(2(a,i6))')'nc_write_field: time_start = ', &
          start(1),' time_count = ',nvals(1)
      endif
      ret = nf_put_vara_double (fid,tid,start,nvals,time_val)
      call handle_err_nc ("nf_put_var_double: lon", ret, fid)
      deallocate( time_val )
    else
      !--- Write the current time into the time coordinate
      !--- Use the input value of "nt" as the time index rather than ntime

      if ( verbose.gt.10 ) then
        write(6,'(3(a,i6))')'nc_write_field: ntime = ',ntime, &
          '  nt = ',nt,'  nwrds = ',nwrds
        if (ntime.gt.0 .and. ntime.ne.nt .and. ntime.ne.nt-1) then
          write(6,'(2(a,i6))') 'nc_write_field: *** WARNING *** ntime=', &
            ntime,' is not equal to nt=',nt
        endif
      endif

      ival41 = nt
      ret = nf_put_var1_double (fid, tid, ival41, curr_time)
      call handle_err_nc ("nf_put_var1_double", ret, fid)
    endif

    if (add_time_bnds) then
      !--- Write the current time bounds into the time_bnds variable
      if ( var%rec%kind .eq. "TIME" ) then
        start(1) = 1
        nvals(1) = 2
        start(2) = 1
        nvals(2) = nwrds
        ret = nf_put_vara_double (fid, tbid, start, nvals, time_bnds_val)
        call handle_err_nc ("nf_put_vara_double", ret, fid)
      else
        start(1) = 1
        nvals(1) = 2
        start(2) = nt
        nvals(2) = 1
        ret = nf_put_vara_double (fid, tbid, start, nvals, time_bnds)
        call handle_err_nc ("nf_put_vara_double", ret, fid)
      endif
    endif

    if ( allocated(time_bnds_val) ) deallocate(time_bnds_val)

    if (var%use_X .and. var%use_Y .and. var%use_Z) then
      if (var%use_E) then
        start(1) = 1
        nvals(1) = nx
        start(2) = 1
        nvals(2) = ny
        start(3) = nz
        nvals(3) = 1
        start(4) = ne
        nvals(4) = 1
        start(5) = nt
        nvals(5) = 1
      else
        start(1) = 1
        nvals(1) = nx
        start(2) = 1
        nvals(2) = ny
        start(3) = nz
        nvals(3) = 1
        start(4) = nt
        nvals(4) = 1
      endif
    else if (var%use_X .and. var%use_Y) then
      if (var%use_E) then
        start(1) = 1
        nvals(1) = nx
        start(2) = 1
        nvals(2) = ny
        start(3) = ne
        nvals(3) = 1
        start(4) = nt
        nvals(4) = 1
      else
        start(1) = 1
        nvals(1) = nx
        start(2) = 1
        nvals(2) = ny
        start(3) = nt
        nvals(3) = 1
      endif
    else if (var%use_X .and. var%use_Z) then
      if (var%use_E) then
        start(1) = 1
        nvals(1) = nx
        start(2) = nz
        nvals(2) = 1
        start(3) = ne
        nvals(3) = 1
        start(4) = nt
        nvals(4) = 1
      else
        start(1) = 1
        nvals(1) = nx
        start(2) = nz
        nvals(2) = 1
        start(3) = nt
        nvals(3) = 1
      endif
    else if (var%use_Y .and. var%use_Z) then
      if (var%use_E) then
        start(1) = 1
        nvals(1) = ny
        start(2) = nz
        nvals(2) = 1
        start(3) = ne
        nvals(3) = 1
        start(4) = nt
        nvals(4) = 1
      else
        start(1) = 1
        nvals(1) = ny
        start(2) = nz
        nvals(2) = 1
        start(3) = nt
        nvals(3) = 1
      endif
    else if (var%use_X) then
      if (var%use_E) then
        start(1) = 1
        nvals(1) = nx
        start(2) = ne
        nvals(2) = 1
        start(3) = nt
        nvals(3) = 1
      else
        start(1) = 1
        nvals(1) = nx
        start(2) = nt
        nvals(2) = 1
      endif
    else if (var%use_Y) then
      if (var%use_E) then
        start(1) = 1
        nvals(1) = ny
        start(2) = ne
        nvals(2) = 1
        start(3) = nt
        nvals(3) = 1
      else
        start(1) = 1
        nvals(1) = ny
        start(2) = nt
        nvals(2) = 1
      endif
    else if (var%use_Z) then
      if ( var%rec%kind .eq. "TIME" ) then
        if (var%use_E) then
          start(1) = nz
          nvals(1) = 1
          start(2) = ne
          nvals(2) = 1
          start(3) = ntime
          nvals(3) = nwrds
        else
          start(1) = nz
          nvals(1) = 1
          start(2) = ntime
          nvals(2) = nwrds
        endif
      else
        if (var%use_E) then
          start(1) = nz
          nvals(1) = 1
          start(2) = ne
          nvals(2) = 1
          start(3) = nt
          nvals(3) = 1
        else
          start(1) = nz
          nvals(1) = 1
          start(2) = nt
          nvals(2) = 1
        endif
      endif
    else
      !--- There are no spatial dimensions, only time and possibly ensemble dims
      if ( var%rec%kind .eq. "TIME" ) then
         if (var%use_E) then
          start(1) = ne
          nvals(1) = 1
          start(2) = ntime
          nvals(2) = nwrds
        else
          start(1) = ntime
          nvals(1) = nwrds
        endif
      else
        if (var%use_E) then
          start(1) = ne
          nvals(1) = 1
          start(2) = nt
          nvals(2) = 1
        else
          start(1) = nt
          nvals(1) = 1
        endif
      endif
    endif

    if ( verbose.gt.vbmax) then
      write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'nc_write_field: ',var%rec%ibuf(1:8)
      write(6,'(a,3i6)')'nc_write_field:     nx,ny,nz: ',nx,ny,nz
      ! write(6,'(a,2i6)')'nc_write_field: shape(field): ',shape(field)
      write(6,'(a,4i6)')'nc_write_field: start: ',start(1:4)
      write(6,'(a,4i6)')'nc_write_field: nvals: ',nvals(1:4)
    endif

    !--- Write the current record to the netcdf file
    ret = nf_put_vara_real (fid, vid, start, nvals, field)
    call handle_err_nc ("nf_put_vara_real", ret, fid)

    if ( add_ps_to_nc .and. present(ps) ) then
      !--- also write surface pressure for the current time
      if ( var%rec%kind .eq. "ZONL" ) then
        if (var%use_E) then
          start(1) = 1
          nvals(1) = ny
          start(2) = ne
          nvals(2) = 1
          start(3) = nt
          nvals(3) = 1
        else
          start(1) = 1
          nvals(1) = ny
          start(2) = nt
          nvals(2) = 1
        endif
      else
        if (var%use_E) then
          if (var%use_X .and. var%use_Y) then
            start(1) = 1
            nvals(1) = nx
            start(2) = 1
            nvals(2) = ny
            start(3) = ne
            nvals(3) = 1
            start(4) = nt
            nvals(4) = 1
          else if (var%use_X) then
            start(1) = 1
            nvals(1) = nx
            start(2) = ne
            nvals(2) = 1
            start(3) = nt
            nvals(3) = 1
          else if (var%use_Y) then
            start(1) = 1
            nvals(1) = ny
            start(2) = ne
            nvals(2) = 1
            start(3) = nt
            nvals(3) = 1
          else
            start(1) = ne
            nvals(1) = 1
            start(2) = nt
            nvals(2) = 1
          endif
        else
          if (var%use_X .and. var%use_Y) then
            start(1) = 1
            nvals(1) = nx
            start(2) = 1
            nvals(2) = ny
            start(3) = nt
            nvals(3) = 1
          else if (var%use_X) then
            start(1) = 1
            nvals(1) = nx
            start(2) = nt
            nvals(2) = 1
          else if (var%use_Y) then
            start(1) = 1
            nvals(1) = ny
            start(2) = nt
            nvals(2) = 1
          else
            start(1) = nt
            nvals(1) = 1
          endif
        endif
      endif
      ret = nf_put_vara_real (fid, psid, start, nvals, ps)
      call handle_err_nc ("nf_put_vara_real", ret, fid)
    endif

    !--- Syncronize with data on disk after every write so that data is
    !--- immediately available to be read elsewhere
    ret = nf_sync(fid)
    call handle_err_nc ("nf_sync", ret, fid)

    if ( verbose.gt.vbmax) then
      write(6,'(a,3i6)')'nc_write_field: Successful write.'
    endif

  end subroutine nc_write_field

  subroutine handle_err_nc(str, status, fid)
    !======================================================================
    ! Handle error conditions returned from calls to netcdf routines.
    !======================================================================

    implicit none

    !--- Input
    character*(*) str         ! Information string to print on error
    integer(kind=4) :: status ! return code from nf_* call
    integer(kind=4) :: fid    ! netCDF file id from last nf_* call

    !--- Local
    integer(kind=4) :: ret

    !----- If no error, do nothing
    if (status.eq.NF_NOERR) return

    write(6,*)trim(str),":   return code ",status
    print *, '***** netCDF error: ', nf_strerror (status),' *****'
    ret = nf_close (fid)

    call abort

  end subroutine handle_err_nc

  subroutine define_var(var)
    !--------------------------------------------------
    !--- Create the output netdf file for this variable
    !--------------------------------------------------
    use crec_subs,     only : cvar_t, crec_print, print_cvar_t
    use var_meta_data, only : var_att_t
    use var_meta_data, only : destroy_var_att_t, init_cdf_att_t, append_usr_meta
    use grid_info,     only : define_grid
    use nccrip_params, only : verbose
    use nccrip_params, only : ib4_in_from_cmdl
    use nccrip_params, only : add_label_attr
    use nccrip_params, only : use_cmor

    implicit none

    type(cvar_t) :: var

    !--- Local
    type (var_att_t) :: var_att

    if ( .not.associated(var%rec) ) then
      write(6,'(a)')'define_var: No associated internal record for this variable.'
      call print_cvar_t( var )
      call abort
    endif

    if ( var%defined ) then
      write(6,'(3a)')'define_var: The variable --> ', &
        var%rec%name,' <-- is already defined.'
      call print_cvar_t( var )
      call abort
    endif

    if ( .not.associated(var%lev) ) then
      write(6,'(3a)')'define_var: Level array for the variable --> ', &
        var%rec%name,' <-- is not defined.'
      call print_cvar_t( var )
      call abort
    endif

    if ( .not.associated(var%rec%ibuf) ) then
      write(6,'(a)')'define_var: Internal ibuf for this variable is not associated.'
      call print_cvar_t( var )
      call abort
    endif

    !--- Tweaks to ib4(in|out) can be made here, after the number of levels
    !--- is known and before the variable is defined
    if ( .not. ib4_in_from_cmdl ) then
      if ( var%nlev .le.5 ) then
        !--- These should always be raw levels
        var%ib4_in  = "rlev"
        var%ib4_out = "rlev"
      endif
    endif

    !--- Add "label" meta data, if available and requested
    if ( add_label_attr .and. len_trim(var%rec%label).gt.0 ) then
      !--- Initialize and assign a var_att_t variable that will contain
      !--- the label meta data for the current variable
      call destroy_var_att_t(var_att)
      var_att%vname  = trim(adjustl(var%rec%name))
      var_att%ncname = " "
      var_att%label  = trim(adjustl(var%rec%label))
      var_att%nattr  = 1
      allocate( var_att%attr(1) )
      call init_cdf_att_t( var_att%attr(1) )
      var_att%attr(1) % name = "label"
      var_att%attr(1) % char_vals = trim(adjustl(var%rec%label))
      var_att%attr(1) % length = len_trim(adjustl(var%rec%label))
      var_att%attr(1) % xtype = 2  !--- xtype=2 means char
      var_att%attr(1) % type = "char"

      !--- Append this to the internal meta data array, any existing label
      !--- attribute will not be changed by this call (dispose=0)
      call append_usr_meta(var_att, dispose=0)

      !--- Clean up
      call destroy_var_att_t(var_att)
    endif

    if (verbose.gt.10) then
      write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)')'define_var: ',var%rec%ibuf(1:8)
    endif

    !--- Define lon, lat and lev in grid_info
    call define_grid(var)

    !--- Create and initialize the output netcdf file for this variable
    !--- The netcdf file id (var%fid) and variable ids (var%vids) are returned
    if (use_cmor) then
      call define_ncout_cmor(var)
    else
      call define_ncout(var)
    endif

    var%defined = .true.
    var%know_levs = .true.

  end subroutine define_var

  subroutine flush_var(var)
    !----------------------------------------------------------------------------
    !--- Write any unwritten records for this variable to the output netcdf file
    !--- Use cmor_write to write the data
    !----------------------------------------------------------------------------

    use cmor_users_functions

    !--- iocom defines maxx, ibuf(8), idat(2*maxx) and wrk(maxx)
    use iocom

    use ccc_io,        only : newunit
    use crec_subs,     only : crec_t, cvar_t, crec_array_t, print_cvar_t
    use crec_subs,     only : crec_find, crec_print, crec_count
    use crec_data,     only : ps_grid
    use time_subs,     only : time_print
    use nccrip_params, only : verbose, add_fillvalue_attr, fillvalue
    use nccrip_params, only : remove_cyclic_lon
    use nccrip_params, only : psfile, strict_ps_time
    use nccrip_params, only : write_ccout
    use nccrip_params, only : allow_ps_as_data
    use strings,       only : tolower
    use nccrip_params, only : use_cmor
    use nccrip_params, only : seq_ps_grid

    implicit none

    type (cvar_t) :: var

    !--- local
    type (crec_t), pointer :: current
    integer :: nx, ny, nz, ne, nt, n7, ix, iy, iz, nwrds, nz_out, ios, idx1
    integer(kind=4) :: vid_cmor, err_cmor
    integer(kind=4) :: xaxis_id_cmor, yaxis_id_cmor, zaxis_id_cmor
    integer(kind=4) :: zfactor_ap_cmor, zfactor_b_cmor, zfactor_ps_cmor
    real(kind=8) :: curr_time_value, time_bnds(2,1)
    real(kind=4), allocatable :: field2d(:,:), wrkps(:,:), field3d(:,:,:), field4d(:,:,:,:)
    real(kind=4), allocatable :: zonl1d(:), zonl2d(:,:), wrk1d(:), wrk2d(:,:), wrk3d(:,:,:)
    logical :: ok, new_time, add_ps, write_this_lev, use_timers = .false.
    logical :: have_all_levels
    integer :: first_ibuf(8), prev_ibuf(8), n_matches, curr_nlev
    character(512) :: strng
    type (crec_t), pointer :: curr_ps_grid, curr_ps_grid_step
    integer, parameter :: max_matches = 20
    type (crec_array_t) :: matches(max_matches)
    integer, allocatable :: curr_lev(:)
    real :: timer1, timer2

    !--- Allocate and assign an array containing coded levels
    if ( allocated( curr_lev ) ) deallocate( curr_lev )
    curr_nlev = 0
    if ( var%use_alt_rec ) then
      if ( .not.associated(var%lev_out) ) then
        write(6,'(a)')'flush_var: Level out array is not defined for the variable'
        call print_cvar_t( var )
        call abort
      endif
      if ( var%nlev_out .le. 0 ) then
        write(6,'(a)')'flush_var: nlev_out is out of range for the variable'
        call print_cvar_t( var )
        call abort
      endif
      allocate( curr_lev( var%nlev_out ) )
      curr_lev(1:var%nlev_out) = var%lev_out(1:var%nlev_out)
      curr_nlev = var%nlev_out
    else
      if ( .not.associated(var%lev) ) then
        write(6,'(3a)')'flush_var: Level array is not defined for the variable'
        call print_cvar_t( var )
        call abort
      endif
      if ( var%nlev .le. 0 ) then
        write(6,'(a)')'flush_var: nlev is out of range for the variable'
        call print_cvar_t( var )
        call abort
      endif
      allocate( curr_lev( var%nlev ) )
      curr_lev(1:var%nlev) = var%lev(1:var%nlev)
      curr_nlev = var%nlev
    endif

    if (verbose.gt.10) then
      if ( var%use_alt_rec ) then
        write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)')' flush_var: ',var%alt_rec%ibuf(1:8)
      else
        write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)')' flush_var: ',var%rec%ibuf(1:8)
      endif
    endif

    if (var%use_ib7) then
      if ( var%nib7 .le. 0 ) then
        !--- Ensure nib7 is in range
        write(6,'(a,i6,a)') &
          ' flush_var: Using ibuf7 as a dimension but nib7 = ',var%nib7,' is out of range.'
        call flush(6)
        call abort
      endif
      if ( .not. associated(var%ib7) ) then
        !--- The ibuf7 values must also be present in var%ib7
        write(6,'(a)')' flush_var: Using ibuf7 as a dimension but the ib7 array is not defined.'
        call flush(6)
        call abort
      endif
    endif

    nt = 0  !--- nt is the time step counter
    ne = 0  !--- ne is used when the file contains multiple ensemble members
    n7 = 0  !--- n7 is used when ibuf7 contains a dimension counter
    first_ibuf(1:8) = -1
    prev_ibuf(1:8) = -1
    if ( associated(ps_grid) ) then
      curr_ps_grid => ps_grid
      curr_ps_grid_step => ps_grid
    else
      nullify( curr_ps_grid )
      nullify( curr_ps_grid_step )
    endif

    if (use_timers) call timer_cpu('start', idx=1, tag='main loop')

    if ( var%use_alt_rec ) then
      !--- Use the alternate record list
      current => var%alt_rec
    else
      !--- Use the primary record list
      current => var%rec
    endif
    do while ( associated(current) )

      if (use_timers) call timer_cpu('start', idx=5, tag='top of loop')

      if ( .not.associated(current%ibuf) ) then
        write(6,'(3a)')'flush_var: The internal ibuf label for --> ', &
          current%name,' <-- is not defined.'
        call print_cvar_t( var )
        call abort
      endif

      if (var%use_ib7) then
        !--- Determine the current ib7 index by comparing the current ibuf7 value
        !--- with elements of the ib7 array associated with this variable
        n7=0
        do idx1=1,var%nib7
          if ( var%ib7(idx1) .eq. current%ibuf(7) ) then
            n7 = idx1
            exit
          endif
        enddo
        if (n7.eq.0) then
          write(6,'(a)')'flush_var: Unable to determine index of current ibuf7 value.'
          call flush(6)
          call abort
        endif

        if (verbose.gt.10) then
          write(6,'(2(a,i8))')'  n7 = ',n7,'  ibuf7 = ',current%ibuf(7)
          call flush(6)
        endif

        !--- This loop will always start from the first record in the list
        !--- Determine the integer time step by incrementing nt each time the
        !--- ibuf4 value returns to level 1 and ibuf7 returns to its initial value
        !--- This should work for both 2D and 3D fields
        if ( current%ibuf(4) .eq. curr_lev(1) .and. n7.eq.1 ) then
          nt = nt+1
          new_time = .true.
          if ( nt.gt.1 .and. associated(curr_ps_grid_step) ) then
            !--- Use curr_ps_grid_step to step through ps_grid one record at a time
            !--- This may be used below when the search for a matching surface pressure
            !--- fails and the user has set no_strict_ps_time = T
            curr_ps_grid_step => curr_ps_grid_step%next
          endif
        else
          new_time = .false.
        endif

      else

        !--- This loop will always start from the first record in the list
        !--- Determine the integer time step by incrementing nt each time the
        !--- level (ibuf4) returns to level 1
        !--- This should work for both 2D and 3D fields
        if ( current%ibuf(4) .eq. curr_lev(1) ) then
          nt = nt+1
          new_time = .true.
          if ( nt.gt.1 .and. associated(curr_ps_grid_step) ) then
            !--- Use curr_ps_grid_step to step through ps_grid one record at a time
            !--- This may be used below when the search for a matching surface pressure
            !--- fails and the user has set no_strict_ps_time = T
            curr_ps_grid_step => curr_ps_grid_step%next
          endif
        else
          new_time = .false.
        endif

      endif

      if ( all( first_ibuf .eq. -1 ) ) then
        !--- This is the first time through the loop
        first_ibuf(1:8) = current%ibuf(1:8)
        if (var%use_E) then
          !--- This variable has multiple ensemble members defined
          ne = 1
          if (verbose.gt.10) write(6,'(a,i8)')'  ne = ',ne
        endif
      else
        if (var%use_E) then
          !--- This variable has multiple ensemble members defined
          if ( all( first_ibuf(1:6) .eq. current%ibuf(1:6) ) ) then
            !--- The current record (actually just ibuf(1:6)) is identical to that
            !--- of the first record found for this variable
            !--- Assume this implies the next ensemble member
            ne = ne + 1
            if (verbose.gt.10) write(6,'(a,i8)')'  ne = ',ne

            !--- Also reset the time counter since the new ensemble member is assumed
            !--- to cover the same time range as the previous ensemble member
            nt = 1
          endif
        endif
      endif

      if (verbose.gt.10) write(6,'(a,i8)')'  nt = ',nt

      !--- prev_ibuf is currently used only in conjunction with use_ib7
      prev_ibuf(1:8) = current%ibuf(1:8)

      if (use_timers) call timer_cpu('stop', idx=5, tag='top of loop')

      if (use_timers) call timer_cpu('start', idx=6, tag='bottom of loop')

      if ( .not.current%written ) then
        !--- This record has not be written

        if (use_timers) call timer_cpu('start', idx=4, tag='top of write')

        if ( .not.associated(current%time) ) then
          write(6,'(3a)')'flush_var: Missing time info for --> ',current%name,' <--'
          call print_cvar_t( var )
          call abort
        endif

        nz = 0
        do ix=1,curr_nlev
          if ( current%ibuf(4) .eq. curr_lev(ix) ) then
            nz = ix
            exit
          endif
        enddo
        if (nz.le.0) then
          write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') &
            'flush_var: Unable to determine level index for record: ',current%ibuf(1:8)
          call print_cvar_t( var )
          call abort
        endif

        if (verbose.gt.9) then
          write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8,a,i3,a,i3,a,i3,a,i6,1x,3a,g16.8)') &
            '=== write record: --> ',current%ibuf(1:8),' <--  nz=',nz, &
            '  n7=',n7,'  ne=',ne,'  nt=',nt,' to ',trim(var%file),'  time = ',current%time%time
          call flush(6)
        endif

        if (current%kind.eq."ZONL") then
          !--- For ZONL records ibuf5 = ny
          nx = 1
          ny = current%ibuf(5)
        else if (current%kind.eq."DATA") then
          !--- DATA records are 1 dimensional of length ibuf5
          nx = current%ibuf(5)
          ny = current%ibuf(6)
        else
          nx = current%ibuf(5)
          if (nx.gt.1 .and. remove_cyclic_lon) nx=nx-1
          ny = current%ibuf(6)
        endif

        if ( allocated(field2d) ) deallocate(field2d)
        allocate( field2d(nx,ny) )

        if ( var%use_ib7 ) then
          !--- Create a 4D array in which the entire 4D field
          !--- at a single time step may be accumulated
          if ( .not. allocated(field4d) ) then
            allocate( field4d(nx,ny,curr_nlev,var%nib7) )
            if (verbose.gt.10) then
              write(6,'(a,4i4)')'Allocating 4D work space dimensioned ',shape(field4d)
            endif

            if (add_fillvalue_attr) then
              field4d(:,:,:,:) = fillvalue
            else
              field4d(:,:,:,:) = 0.0
            endif
          endif
        else if ( curr_nlev.gt.1 ) then
          !--- Create a 3D array in which the entire 3D field
          !--- at a single time step may be accumulated
          if ( .not. allocated(field3d) ) then
            allocate( field3d(nx,ny,curr_nlev) )
            if (verbose.gt.10) then
              write(6,'(a,3i4)')'Allocating 3D work space dimensioned ',shape(field3d)
            endif

            if (add_fillvalue_attr) then
              field3d(:,:,:) = fillvalue
            else
              field3d(:,:,:) = 0.0
            endif
          endif
          if (current%kind.eq."ZONL") then
            !--- Allocate a 2D array that will be used to pass
            !--- this ZONL field to cmor_write
            if ( .not. allocated(zonl2d) ) then
              allocate( zonl2d(ny,curr_nlev) )

              if (add_fillvalue_attr) then
                zonl2d(:,:) = fillvalue
              else
                zonl2d(:,:) = 0.0
              endif
            endif
          endif
        endif

        if ( var%data_in_mem ) then
          !--- Use data associated with this record
          if ( .not.associated(current%data) ) then
            write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') &
              'flush_var: Missing data in record: ',current%ibuf(1:8)
            call print_cvar_t( var )
            call abort
          endif
        else
          !--- Read data from a file
          if ( var%use_alt_rec ) then
            !--- Read the data from the alternate tmp file
            if ( var%alt_iutmp .lt. 0 ) then
              !--- The tmp file containing the data is not attached
              write(6,'(3a)') &
                'flush_var: Alternate temporary file for ',current%name,' is not attached.'
              call print_cvar_t( var )
              call abort
            endif
            !--- Read the next record from the tmp file
            if (verbose.gt.10) then
              write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8,a,i5,a,i3,$)') &
                'reading alt_rec: ',current%ibuf(1:8),'  nt=',nt,'  ne=',ne
              call time_print(current%time, 0, " at time")
            endif
            call getfld2(var%alt_iutmp,wrk,-1,-1,-1,-1,ibuf,maxx,ok)
          else
            !--- Read the data from iutmp
            if ( var%iutmp .lt. 0 ) then
              !--- The tmp file containing the data is not attached
              write(6,'(3a)') &
                'flush_var: Temporary file for ',current%name,' is not attached.'
              call print_cvar_t( var )
              call abort
            endif
            !--- Read the next record from the tmp file
            call getfld2(var%iutmp,wrk,-1,-1,-1,-1,ibuf,maxx,ok)
          endif
          if (.not.ok) then
            write(6,'(2a)') &
              'flush_var: Error reading temporary file ',trim(var%ftmp)
            call print_cvar_t( var )
            call abort
          endif
          !--- Verify that we have the correct record
          if ( any(current%ibuf(1:8) .ne. ibuf(1:8)) ) then
            !--- The record read from the tmp file does not match the one in memory
            write(6,*)'Unexpected record read from tmp file ',trim(var%ftmp)
            write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'EXPECTED: ',current%ibuf(1:8)
            write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') '   FOUND: ',ibuf(1:8)
            call print_cvar_t( var )
            call abort
          endif
        endif

        !--- Assign data values to the 2D array field2d
        if (current%kind.eq."ZONL") then
          !--- For ZONL records ibuf5 = ny
          !--- The first ny elements should be the fields values over latitude
          if ( var%data_in_mem ) then
            !--- Use data stored in memory
            field2d(1,1:ny)=current%data(1:ny)
          else
            !--- Use data read from a file
            field2d(1,1:ny)=wrk(1:ny)
          endif
        else if (current%kind.eq."DATA") then
          !--- DATA records are 1 dimensional of length ibuf5
          !--- The first nx elements should be the data values
          if ( var%data_in_mem ) then
            !--- Use data stored in memory
            field2d(1:nx,1)=current%data(1:nx)
          else
            !--- Use data read from a file
            field2d(1:nx,1)=wrk(1:nx)
          endif
        else
          if (current%kind.ne."TIME" .and. nx.gt.1 .and. remove_cyclic_lon) then
            !--- Remove the last longitude from the 2d field
            do iy=1,ny
              do ix=1,nx
                !--- The nx dimension (typically longitude for GRID records)
                !--- varies the fastest in the output netcdf file
                if ( var%data_in_mem ) then
                  !--- Use data stored in memory
                  field2d(ix,iy)=current%data(ix+(iy-1)*(nx+1))
                else
                  !--- Use data read from a file
                  field2d(ix,iy)=wrk(ix+(iy-1)*(nx+1))
                endif
              enddo
            enddo
          else
            !--- Return all longitudes
            do iy=1,ny
              do ix=1,nx
                !--- The nx dimension (typically longitude for GRID records)
                !--- varies the fastest in the output netcdf file
                if ( var%data_in_mem ) then
                  !--- Use data stored in memory
                  field2d(ix,iy)=current%data(ix+(iy-1)*nx)
                else
                  !--- Use data read from a file
                  field2d(ix,iy)=wrk(ix+(iy-1)*nx)
                endif
              enddo
            enddo
          endif
        endif

        if (var%hgid .eq. 11 .or. var%hgid .eq. 12) then
          !--- This is an ocean grid with longitude cyclically shifted
          field2d = cshift( field2d, 1 )
        endif

        curr_time_value  = current%time%time
        time_bnds(1:2,1) = current%time%time_bnds(1:2)

        if (verbose.gt.10) then
          if (new_time) then
            write(6,'(a,g16.7,a,2g16.7)') &
                "time = ",curr_time_value,"   bnds: ",time_bnds(1:2,1)
          endif
        endif

        if (add_fillvalue_attr) then
          where (field2d.eq.1E38) field2d=fillvalue
        endif

        if (use_timers) call timer_cpu('stop', idx=4, tag='top of write')

        if (use_timers) call timer_cpu('start', idx=3, tag='levels')

        call tolower(var%ib4_out, strng)
        if ( var%use_Z .and. (trim(adjustl(strng)) .eq. "mlev") ) then
          !--- Surface pressure should be written along with this variable
          if ( associated(ps_grid) ) then
            !--- Surface pressure is available in memory
            if (new_time) then
              !--- Only write surface pressure when the time has changed
              add_ps = .true.

              if ( .not. strict_ps_time ) then

                !--- The user has indicated that the time associated with the surface
                !--- pressure field does not need to match the time associated with
                !--- the current data field
                if ( associated(curr_ps_grid_step) ) then
                  !--- Use the next surface pressure record, if present
                  !--- This pointer is stepped linearly through ps_grid
                  curr_ps_grid => curr_ps_grid_step
                else
                  nullify( curr_ps_grid )
                endif

                if ( associated(curr_ps_grid) ) then
                  add_ps = .true.
                else
                  add_ps = .false.
                endif

              else

                if ( .not. associated(var%prev_ps_match) ) then
                  var%prev_ps_match => ps_grid
                endif

                if ( seq_ps_grid ) then
                  !--- ps_grid is sequential in time and therefore each new match
                  !--- will appear after the previous match in the ps_grid list
                  if (verbose.gt.10) then
                    write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8,$)') &
                      'prev_ps_match: ',var%prev_ps_match%ibuf(1:8)
                    call time_print(var%prev_ps_match%time, 0, " at time")
                  endif

                  if ( allow_ps_as_data ) then
                    !--- Look for a surface pressure record that matches only the
                    !--- time (ibuf2 value) found in the data record
                    n_matches = crec_find( var%prev_ps_match, matches, time=current%time, &
                                           max_matches=1 )
                  else
                    !--- Look for a surface pressure record that matches the
                    !--- kind and time (ibuf2 value) found in the data record
                    n_matches = crec_find( var%prev_ps_match, matches, kind=current%ibuf(1), &
                                           time=current%time, max_matches=1 )
                  endif

                else
                  !--- Do not assume ps_grid is stored sequentially
                  if ( allow_ps_as_data ) then
                    !--- Look for a surface pressure record that matches only the
                    !--- ibuf2 value found in the data record
                    n_matches = crec_find( ps_grid, matches, time=current%time )
                  else
                    !--- Look for a surface pressure record that matches the
                    !--- kind and ibuf2 value found in the data record
                    n_matches = crec_find( ps_grid, matches, kind=current%ibuf(1), &
                                                             time=current%time )
                  endif
                endif

                if ( var%use_E ) then
                  !--- When multiple ensembles are present there should be as many
                  !--- matches as there are ensemble members. If this is not the case
                  !--- then the number of surface pressure ensemble members present in
                  !--- the input surface pressure file is not the same as the number
                  !--- of ensemble members present in the input data files
                  if ( n_matches .ne. var%nens ) then
                    write(6,'(a,i3,a,i3)') &
                      'flush_var: The number of ensemble members, ',var%nens, &
                     ', is inconsistent with that found in the surface pressure ',n_matches
                    call abort
                  endif
                endif

                if (n_matches.eq.1) then
                  !--- A single surface pressure record matches
                  curr_ps_grid => matches(1)%rec
                  var%prev_ps_match => curr_ps_grid
                else if (n_matches.gt.1) then
                  !--- More than 1 surface pressure record matches
                  !--- This can happen when multiple ensembles are processed
                  if ( var%use_E ) then
                    !--- There are multiple ensembles present
                    !--- Assume the nth match corresponds with the nth ensemble member
                    curr_ps_grid => matches(ne)%rec
                  else
                    !--- Otherwise use the first match
                    curr_ps_grid => matches(1)%rec
                  endif
                  var%prev_ps_match => curr_ps_grid
                else
                  !--- No surface pressure record matches
                  !--- No surface pressure will be written
                  add_ps = .false.

                  if (verbose.gt.10) then
                    write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') &
                      'flush_var: Cannot find a surface pressure matching ',current%ibuf(1:8)
                  endif
                endif

                if (verbose.gt.10) then
                  write(6,'(a,i3,a)')'flush_var: Found ',n_matches,' matches for PS'
                  if (n_matches.gt.0) then
                    do ix=1,n_matches
                      write(6,'(i3,3x,$)')ix
                      call crec_print(matches(ix)%rec, 0)
                    enddo
                  endif
                  if ( associated(curr_ps_grid) ) then
                    write(6,'(a,$)')'Using '
                    call crec_print(curr_ps_grid, 0)
                  endif
                endif
              endif

              if (add_ps) then
                if (verbose.gt.10) then
                  write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8,a,i5,a,i3,$)') &
                    'surface pressure: ',curr_ps_grid%ibuf(1:8),'  nt=',nt,'  ne=',ne
                  call time_print(curr_ps_grid%time, 0, " at time")
                  write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8,a,i5,a,i3,$)') &
                    '     data record: ',current%ibuf(1:8),'  nt=',nt,'  ne=',ne
                  call time_print(current%time, 0, " at time")
                endif
              else
                write(6,'(2a,$)') &
                  '  *** WARNING *** No surface pressure written for ',current%name
                call time_print(current%time, 0, " at time")
              endif

            else
              !--- Otherwise do not write surface pressure
              add_ps = .false.
            endif
          else
            !--- No surface pressure available
            add_ps = .false.
            if ( new_time .and. len_trim(psfile).gt.0 ) then
              !--- Only write this message when surface pressure should have been written
              write(6,'(2a,$)') &
                'flush_var: *** WARNING *** No surface pressure available for ',current%name
              if ( var%use_E ) then
                write(6,'(a,i2,a,$)')' (ensemble ',ne,')'
              endif
              call time_print(current%time, -1, " at time")
            endif
          endif
        else
          !--- No surface pressure required
          add_ps = .false.
        endif

        if ( var%select_levs ) then
          !--- Only a subset of the input levels will be written to the output file
          if ( .not. associated( var%lev_out) .or. var%nlev_out .le. 0 ) then
            write(6,'(a)')'flush_var: Select levels requested but lev_out is undefined'
            call abort
          endif
          write_this_lev = .false.
          nz_out = 0
          do iz=1,var%nlev_out
            if ( var%lev_out(iz) .eq. var%lev(nz) ) then
              !--- This level should be written
              nz_out = iz
              write_this_lev = .true.
              exit
            endif
          enddo
        else
          write_this_lev = .true.
        endif

        if (add_ps) then
          if ( associated(curr_ps_grid%time) ) then
            call time_print(curr_ps_grid%time, noisy=0, pfx="Surface pressure: ")
            call flush(6)
          endif
          !--- Allocate and assign the surface pressure array wrkps
          if ( allocated(wrkps) ) deallocate( wrkps )
          allocate( wrkps(nx,ny) )
          if (curr_ps_grid%kind.eq."ZONL") then
            !--- For ZONL records ibuf5 = ny
            !--- The first ny elements should be the fields values over latitude
            wrkps(1,1:ny)=curr_ps_grid%data(1:ny)
          else
            if (remove_cyclic_lon) then
              !--- Remove the last longitude from the 2d field
              do iy=1,ny
                do ix=1,nx
                  !--- The nx dimension (typically longitude for GRID records)
                  !--- varies the fastest in the output netcdf file
                  wrkps(ix,iy)=curr_ps_grid%data(ix+(iy-1)*(nx+1))
                enddo
              enddo
            else
              !--- Use all longitudes
              do iy=1,ny
                do ix=1,nx
                  !--- The nx dimension (typically longitude for GRID records)
                  !--- varies the fastest in the output netcdf file
                  wrkps(ix,iy)=curr_ps_grid%data(ix+(iy-1)*nx)
                enddo
              enddo
            endif
          endif
        endif

        if (use_timers) call timer_cpu('stop', idx=3, tag='levels')

        if (use_cmor) then
          !--- Write to the netcdf file using cmor library routines

          if (use_timers) call timer_cpu('start', idx=2, tag='cmor')

          !--- This was assigned in subroutine define_ncout_cmor via a call to cmor_variable
          vid_cmor = var%vids(7)

          !--- These were assigned in define_ncout_cmor
          xaxis_id_cmor   = var%vids( 3)
          yaxis_id_cmor   = var%vids( 4)
          zaxis_id_cmor   = var%vids( 5)
          zfactor_ps_cmor = var%vids( 6)
          zfactor_ap_cmor = var%vids( 9)
          zfactor_b_cmor  = var%vids(10)

          if (var%use_ib7) then
            !--- This is a field in which ibuf7 is used to identify a dimension
            !--- This will be in addition to any ibuf4 dimension so we want to write
            !--- the field when both ibuf4 and ibuf7 have reached their final values
            if (curr_nlev.gt.1) then
              have_all_levels = current%ibuf(4) .eq. curr_lev(curr_nlev)
            else
              !--- If not using levels then this should always be true
              have_all_levels = .true.
            endif
            if ( have_all_levels .and. &
                 current%ibuf(7) .eq. var%ib7(var%nib7) ) then
              !--- This is the last level at the current time step and
              !--- the last ib7 value at the current time step

              !--- Verify that the internal counter (n7) is still in sync
              if ( n7 .ne. var%nib7 ) then
                write(6,*)"flush_var: Inconsistent ibuf7 counter n7 = ",n7
                write(6,*)" expecting ",var%nib7
                call flush(6)
                call abort
              endif

              if ( verbose.gt.10 ) then
                write(6,*)'write to netcdf file: '
                call flush(6)
              endif

              !--- Assign this last level to the field4d array and
              !--- then write the full field for the current time step
              field4d(:,:,nz,n7) = field2d(:,:)

              if (verbose.gt.10) then
                write(6,*)'shape(field4d) = ',shape(field4d)
                call flush(6)
              endif

              if (var%ndims .eq. 4) then
                !--- Write a 4D field
                if ( var%use_T ) then
                  err_cmor = cmor_write(                        &
                      var_id        = vid_cmor,                 &
                      data          = field4d,                  &
                      ntimes_passed = 1_4,                      &
                      time_vals     = (/ curr_time_value /),    &
                      time_bnds     = time_bnds  )
                else
                  err_cmor = cmor_write(                        &
                      var_id        = vid_cmor,                 &
                      data          = field4d,                  &
                      ntimes_passed = 0_4  )
                endif

              else if (var%ndims .eq.3) then
                !--- Write a 3D field
                if ( allocated(wrk3d) ) deallocate(wrk3d)
                allocate( wrk3d(ny,nz,n7) )
                wrk3d(:,:,:) = field4d(1,:,:,:)

                if (verbose.gt.10) then
                  write(6,*)'shape(wrk3d) = ',shape(wrk3d)
                  call flush(6)
                endif

                if ( var%use_T ) then
                  err_cmor = cmor_write(                        &
                      var_id        = vid_cmor,                 &
                      data          = wrk3d,                    &
                      ntimes_passed = 1_4,                      &
                      time_vals     = (/ curr_time_value /),    &
                      time_bnds     = time_bnds  )
                else
                  err_cmor = cmor_write(                        &
                      var_id        = vid_cmor,                 &
                      data          = wrk3d,                    &
                      ntimes_passed = 0_4  )
                endif

                deallocate( wrk3d )

              else if (var%ndims .eq.2) then
                !--- Write a 2D field
                if ( allocated(wrk2d) ) deallocate(wrk2d)
                allocate( wrk2d(ny,n7) )
                wrk2d(:,:) = field4d(1,:,1,:)

                if (verbose.gt.10) then
                  write(6,*)'shape(wrk2d) = ',shape(wrk2d)
                  call flush(6)
                endif

                if ( var%use_T ) then
                  err_cmor = cmor_write(                        &
                      var_id        = vid_cmor,                 &
                      data          = wrk2d,                    &
                      ntimes_passed = 1_4,                      &
                      time_vals     = (/ curr_time_value /),    &
                      time_bnds     = time_bnds  )
                else
                  err_cmor = cmor_write(                        &
                      var_id        = vid_cmor,                 &
                      data          = wrk2d,                    &
                      ntimes_passed = 0_4  )
                endif

                deallocate( wrk2d )

              endif

              if (err_cmor.ne.0) then
                write(6,*)"flush_var: cmor_write 4D field error = ",err_cmor
                call flush(6)
                call abort
              endif

              !--- Reinitialize the 4d array for the next time step
              if (add_fillvalue_attr) then
                field4d(:,:,:,:) = fillvalue
              else
                field4d(:,:,:,:) = 0.0
              endif

            else
              !--- Copy the current 2D field into field4d
              field4d(:,:,nz,n7) = field2d(:,:)
            endif

          else if (curr_nlev.gt.1) then
            !--- This is a 3d field
            if ( current%ibuf(4) .eq. curr_lev(curr_nlev) ) then
              !--- This is the last level at the current time step

              !--- Assign this last level to the field3d array and
              !--- then write all levels for the current time step
              field3d(:,:,nz) = field2d(:,:)

              if (current%kind.eq."ZONL") then
                !--- Write a 2D ZONL field using zonl2d as temporary space
                !--- cmor_write will complain if this is not done
                zonl2d(:,:) = field3d(1,:,:)
                if ( var%use_T ) then
                  err_cmor = cmor_write(                        &
                      var_id        = vid_cmor,                 &
                      data          = zonl2d,                   &
                      ntimes_passed = 1_4,                      &
                      time_vals     = (/ curr_time_value /),    &
                      time_bnds     = time_bnds  )
                else
                  err_cmor = cmor_write(                        &
                      var_id        = vid_cmor,                 &
                      data          = zonl2d,                   &
                      ntimes_passed = 0_4  )
                endif

              else if (nx.eq.1 .and. ny.eq.1) then
                !--- There is a single value for each ibuf4 value
                !--- Dimensions of field3d are (# of sites, 1, lev)
                !--- Pass a 1d array to cmor with dims (lev)
                if ( allocated(wrk1d) ) deallocate(wrk1d)
                allocate( wrk1d(nz) )
                wrk1d(:) = field3d(1,1,:)
                if ( var%use_T ) then
                  err_cmor = cmor_write(                        &
                      var_id        = vid_cmor,                 &
                      data          = wrk1d,                    &
                      ntimes_passed = 1_4,                      &
                      time_vals     = (/ curr_time_value /),    &
                      time_bnds     = time_bnds  )
                else
                  err_cmor = cmor_write(                        &
                      var_id        = vid_cmor,                 &
                      data          = wrk1d,                    &
                      ntimes_passed = 0_4  )
                endif
                deallocate( wrk1d )

              else if ( var%hgid .eq. 13 ) then
                !--- This is a cfSites grid
                !--- Dimensions of field3d are (# of sites, 1, lev)
                !--- Pass a 2d array to cmor with dims (lev, # of sites)
                if ( allocated(wrk2d) ) deallocate(wrk2d)
                allocate( wrk2d(nz,nx) )
                wrk2d(:,:) = transpose( field3d(:,1,:) )
                if ( var%use_T ) then
                  err_cmor = cmor_write(                        &
                      var_id        = vid_cmor,                 &
                      data          = wrk2d,                    &
                      ntimes_passed = 1_4,                      &
                      time_vals     = (/ curr_time_value /),    &
                      time_bnds     = time_bnds  )
                else
                  err_cmor = cmor_write(                        &
                      var_id        = vid_cmor,                 &
                      data          = wrk2d,                    &
                      ntimes_passed = 0_4  )
                endif
                deallocate( wrk2d )

              else
                !--- Write a 3D field
                if ( var%use_T ) then
                  err_cmor = cmor_write(                        &
                      var_id        = vid_cmor,                 &
                      data          = field3d,                  &
                      ntimes_passed = 1_4,                      &
                      time_vals     = (/ curr_time_value /),    &
                      time_bnds     = time_bnds  )
                else
                  err_cmor = cmor_write(                        &
                      var_id        = vid_cmor,                 &
                      data          = field3d,                  &
                      ntimes_passed = 0_4  )
                endif

              endif

              if (err_cmor.ne.0) then
                write(6,*)"flush_var: cmor_write 3D field error = ",err_cmor
                call flush(6)
                call abort
              endif

              !--- Reinitialize the 3d array for the next time step
              if (add_fillvalue_attr) then
                field3d(:,:,:) = fillvalue
              else
                field3d(:,:,:) = 0.0
              endif

              if ( allocated(wrkps) ) then
                !--- wrkps should contain the surface pressure at the current time
                !--- Note that wrkps was actually allocated and assigned when the first level
                !--- of this 3d array was read but at this point we have just finished reading
                !--- the last level of the 3d array. However, wrkps should not have been
                !--- modified between then and now. If this is ever done then the wrong surface
                !--- pressure will be associated with the current 3d variable

                !--- Write the surface pressure for the current time
                if ( var%use_T ) then
                  err_cmor = cmor_write(                        &
                      var_id        = zfactor_ps_cmor,          &
                      data          = wrkps,                    &
                      ntimes_passed = 1_4,                      &
                      time_vals     = (/ curr_time_value /),    &
                      time_bnds     = time_bnds,                &
                      store_with    = vid_cmor )
                else
                  err_cmor = cmor_write(                        &
                      var_id        = zfactor_ps_cmor,          &
                      data          = wrkps,                    &
                      ntimes_passed = 0_4,                      &
                      store_with    = vid_cmor )
                endif

                if (err_cmor.ne.0) then
                  write(6,*)"flush_var: cmor_write surface pressure error = ",err_cmor
                 call flush(6)
                 call abort
                endif
              endif

            else
              !--- Simply copy the current 2D field into field3d
              field3d(:,:,nz) = field2d(:,:)
            endif

          else
            !--- append a single time sample of data for a 1D or 2D field
            if (nx.eq.1 .and. ny.eq.1) then
              !--- Write the current 1d field, a single value
              if ( var%use_T ) then
                err_cmor = cmor_write(                        &
                    var_id        = vid_cmor,                 &
                    data          = (/ field2d(1,1) /),       &
                    ntimes_passed = 1_4,                      &
                    time_vals     = (/ curr_time_value /),    &
                    time_bnds     = time_bnds  )
              else
                err_cmor = cmor_write(                        &
                    var_id        = vid_cmor,                 &
                    data          = (/ field2d(1,1) /),       &
                    ntimes_passed = 0_4 )
              endif
            else if (current%kind.eq."ZONL") then
              !--- Write a 1D ZONL field using zonl1d as temporary space
              !--- cmor_write will complain if this is not done
              if ( allocated(zonl1d) ) deallocate(zonl1d)
              allocate( zonl1d(ny) )
              zonl1d(1:ny) = field2d(1,1:ny)
              if ( var%use_T ) then
                err_cmor = cmor_write(                        &
                    var_id        = vid_cmor,                 &
                    data          = zonl1d,                   &
                    ntimes_passed = 1_4,                      &
                    time_vals     = (/ curr_time_value /),    &
                    time_bnds     = time_bnds  )
              else
                err_cmor = cmor_write(                        &
                    var_id        = vid_cmor,                 &
                    data          = zonl1d,                   &
                    ntimes_passed = 0_4 )
              endif
              deallocate( zonl1d )
            else
              !--- Write the current 2d field
              if ( var%use_T ) then
                err_cmor = cmor_write(                        &
                    var_id        = vid_cmor,                 &
                    data          = field2d,                  &
                    ntimes_passed = 1_4,                      &
                    time_vals     = (/ curr_time_value /),    &
                    time_bnds     = time_bnds  )
              else
                err_cmor = cmor_write(                        &
                    var_id        = vid_cmor,                 &
                    data          = field2d,                  &
                    ntimes_passed = 0_4 )
              endif
            endif

            if (err_cmor.ne.0) then
              write(6,*)"flush_var: cmor_write 2D field error = ",err_cmor
              call flush(6)
              call abort
            endif

            if ( var%use_Z .and. allocated(wrkps) ) then
              !--- wrkps should contain the surface pressure at the current time
              !--- Note that wrkps was actually allocated and assigned when the first level
              !--- of this 3d array was read but at this point we have just finished reading
              !--- the last level of the 3d array. However, wrkps should not have been
              !--- modified between then and now. If this is ever done then the wrong surface
              !--- pressure will be associated with the current 3d variable

              !--- Write the surface pressure for the current time
              if ( var%use_T ) then
                err_cmor = cmor_write(                        &
                    var_id        = zfactor_ps_cmor,          &
                    data          = wrkps,                    &
                    ntimes_passed = 1_4,                      &
                    time_vals     = (/ curr_time_value /),    &
                    time_bnds     = time_bnds,                &
                    store_with    = vid_cmor )
              else
                err_cmor = cmor_write(                        &
                    var_id        = zfactor_ps_cmor,          &
                    data          = wrkps,                    &
                    ntimes_passed = 0_4,                      &
                    store_with    = vid_cmor )
              endif

              if (err_cmor.ne.0) then
                write(6,*)"flush_var: cmor_write surface pressure error = ",err_cmor
               call flush(6)
               call abort
              endif
            endif

          endif

          if (use_timers) call timer_cpu('stop', idx=2, tag='cmor')

        else
          !--- Write to the netcdf file using nc_write_field defined above

          if (add_ps) then
            !--- Write the field plus the surface pressure
            if ( var%select_levs ) then
              if ( write_this_lev ) then
                call nc_write_field(var, field2d, nx, ny, nz_out, ne, nt, &
                                      curr_time_value, time_bnds, ps=wrkps )
              endif
            else
              call nc_write_field(var, field2d, nx, ny, nz, ne, nt, &
                                    curr_time_value, time_bnds, ps=wrkps )
            endif
            deallocate( wrkps )
          else
            !--- Write a single (2D) time sample at a single level to the output netcdf file
            if ( var%select_levs ) then
              if ( write_this_lev ) then
                call nc_write_field(var, field2d, nx, ny, nz_out, ne, nt, curr_time_value, time_bnds)
              endif
            else
              call nc_write_field(var, field2d, nx, ny, nz, ne, nt, curr_time_value, time_bnds)
            endif
          endif

        endif

        if ( write_ccout .and. write_this_lev) then
          !--- Echo input data to CCCma binary format files
          if ( var%iuccout .lt. 0 ) then
            !--- This file is not been attached to a unit number, attach it
            var%iuccout = newunit(200)
            open( var%iuccout, file=trim(var%ccout), form='unformatted', iostat=ios)
            if (ios.ne.0) then
              write(6,'(2a)')'Error opening ',trim(var%ccout)
              call abort
            endif
            !--- Overwrite any existing data in this file
            rewind( var%iuccout )
          endif
          ibuf(1:8) = current%ibuf(1:8)
          if (current%kind.eq."ZONL") then
            !--- For ZONL records ibuf5 = ny
            ibuf(5) = ny
            ibuf(6) = nx
          else
            ibuf(5) = nx
            ibuf(6) = ny
          endif
          nwrds = ibuf(5)*ibuf(6)
          wrk(1:nwrds) = reshape( field2d, (/ nwrds /) )
          call putfld2(var%iuccout,wrk,ibuf,maxx)
        endif

        if ( allocated(field2d) ) deallocate(field2d)

        current%written = .true.

        if ( var%data_in_mem ) then
          !--- Deallocate the data array associated with this record
          deallocate( current%data )
          nullify(    current%data )
          current%ndata = 0
        endif

      endif
      current => current%next

      if (use_timers) call timer_cpu('stop', idx=6, tag='bottom of loop')

    enddo

    !--- Clean up
    if ( allocated(curr_lev) ) deallocate( curr_lev )
    if ( allocated(zonl1d)   ) deallocate( zonl1d )
    if ( allocated(zonl2d)   ) deallocate( zonl2d )
    if ( allocated(field3d)  ) deallocate( field3d )
    if ( allocated(field4d)  ) deallocate( field4d )

    if (use_timers) call timer_cpu('stop', idx=1, tag='main loop')
    if (use_timers) call timer_cpu( 'print' )

  end subroutine flush_var

  subroutine timer_cpu(action, idx, tag)
    implicit none

    character(*), intent(in) :: action
    integer, intent(in), optional :: idx
    character(*), intent(in), optional :: tag

    !--- Local
    integer, parameter :: max_timers=100
    logical, save, dimension(max_timers) :: in_use = .false.
    real, save, dimension(max_timers) :: total_cpu = 0.0
    real, save, dimension(max_timers) :: time_in  = 0.0
    real, save, dimension(max_timers) :: time_out = 0.0
    character(32), save, dimension(max_timers) :: tags = " "
    real :: curr_cpu = 0.0
    integer :: curr_timer

    if ( len_trim(action) .le. 0 ) then
      write(6,'(a)')'timer_cpu: Missing action.'
      call abort
    endif

    if ( trim(adjustl(action)) .ne. 'print' ) then
      if ( .not. present(idx) ) then
        write(6,'(a)')'timer_cpu: idx must be present unless action=print.'
        call abort
      endif

      if ( idx.le.0 .or. idx.gt.max_timers ) then
        write(6,'(a,i6,a)')'timer_cpu: Index = ',idx,' is out of range.'
        call abort
      endif

      if ( present(tag) ) then
        tags(idx) = trim(adjustl(tag))
      endif
    endif

    select case ( trim(adjustl(action)) )
      case ('start')
        if ( in_use(idx) ) then
          write(6,'(a,i4,a)')'timer_cpu: Attempting to start timer ',idx, &
            ' but it is currently running ...Ignored'
          return
        endif
        in_use(idx) = .true.
        call cpu_time( time_in(idx) )

      case ('stop', 'stop_and_print')
        if ( .not. in_use(idx) ) then
          write(6,'(a,i4,a)')'timer_cpu: Attempting to stop timer ',idx, &
            ' but it is not running ...Ignored'
          return
        endif
        call cpu_time( time_out(idx) )
        curr_cpu = time_out(idx) - time_in(idx)
        total_cpu(idx) = total_cpu(idx) + curr_cpu
        if ( trim(adjustl(action)) .eq. 'stop_and_print' ) then
          if ( present(tag) ) then
            write(6,'(a,i4,a,g16.8,a,g16.8,4x,a)') 'Stopped timer ',idx,' after ', &
              curr_cpu,' seconds.  Total=',total_cpu(idx),trim(tag)
          else
            write(6,'(a,i4,a,g16.8,a,g16.8)') 'Stopped timer ',idx,' after ', &
              curr_cpu,' seconds.  Total=',total_cpu(idx)
          endif
        endif
        in_use(idx) = .false.

      case ('print')
        do curr_timer=1,max_timers
          if ( total_cpu(curr_timer) .gt. 0.0 ) then
            if ( len_trim(tags(curr_timer)).gt.0 ) then
              write(6,'(a,i4,a,g16.8,a,4x,a)')'Total for timer ',curr_timer, &
                ' is ',total_cpu(curr_timer),' seconds.',trim(tags(curr_timer))
            else
              write(6,'(a,i4,a,g16.8,a)')'Total for timer ',curr_timer, &
                ' is ',total_cpu(curr_timer),' seconds.'
            endif
          endif
        enddo

      case default
        write(6,*)"timer_cpu: Invalid action ",trim(action)
        call abort
    end select

  end subroutine timer_cpu

  subroutine add_var_att(fid, vid, ncname, ccname, mode, label)
    !======================================================================
    ! For the input variable name (ccname) add appropriate variable
    ! attributes to the variable (vid) in the netcdf file (fid)
    !======================================================================
    use var_meta_data, only : print_var_att_t

    implicit none

    integer(kind=4) :: fid, vid
    !--- Netcdf variable name
    character(*) :: ncname
    !--- CCCma variable name
    character(*), intent(in), optional :: ccname
    !--- mode = 1 ...look for a name __DEFAULT__ if no match can be found
    integer, intent(in), optional :: mode
    !---- CCCma super label
    character(*), intent(in), optional :: label

    !--- Local
    character(512) :: strng=" ", curr_name, curr_label
    integer :: i, j, idx, lmode
    logical :: found, found_ccname, found_label, match_ccname, match_label
    logical :: found_attr
    integer :: verbose=0

    if ( present(ccname) ) then
      curr_name = trim(adjustl(ccname))
    else
      curr_name = ' '
    endif
    if ( present(label) ) then
      curr_label = trim(adjustl(label))
    else
      curr_label = ' '
    endif
    if ( present(mode) ) then
      lmode = mode
    else
      lmode = 0
    endif
    found_attr = .false.

    if (verbose.gt.20) write(6,'(a,i6)')'add_var_att: nvar_usr_attr = ',nvar_usr_attr

    if (nvar_usr_attr.gt.0) then
      !---Internal, possibly user supplied, meta data exists for specific variables
      !---Determine if this is one of them and add the internal meta data to this fid/vid
      do i=1,nvar_usr_attr

        if ( len_trim(ncname).gt.0 .and. len_trim(usr_attr(i)%ncname).gt.0 ) then
          !--- Match ncname, if both the input ncname and the usr_attr ncname are non-blank

          if ( trim(adjustl(ncname)) .eq. trim(adjustl(usr_attr(i)%ncname)) ) then
            found = .true.
          else
            found = .false.
          endif

        else
          !--- Match one or both of ccname and label

          if (len_trim(curr_name).gt.0 .and. len_trim(usr_attr(i)%vname).gt.0 ) then
            !--- Both input ccname and usr_attr ccname are non-blank, see if they match
            match_ccname = .true.
            if ( trim(adjustl(curr_name)) .eq. trim(adjustl(usr_attr(i)%vname)) ) then
              found_ccname=.true.
            else
              found_ccname=.false.
            endif
          else
            !--- Ignore ccname
            match_ccname = .false.
            found_ccname = .false.
          endif

          if (len_trim(curr_label).gt.0 .and. len_trim(usr_attr(i)%label).gt.0 ) then
            !--- Both input label and usr_attr label are non-blank, see if they match
            match_label = .true.
            if ( trim(adjustl(curr_label)) .eq. trim(adjustl(usr_attr(i)%label)) ) then
              found_label=.true.
            else
              found_label=.false.
            endif
          else
            !--- Ignore the label
            match_label = .false.
            found_label = .false.
          endif

          if ( match_ccname .and. match_label ) then
            found = found_ccname .and. found_label
          else if ( match_ccname ) then
            found = found_ccname
          else if ( match_label ) then
            found = found_label
          else
            found = .false.
          endif

        endif

        if (.not.found) cycle
        found_attr = .true.

        if (verbose.gt.10) then
          write(6,'(a)')'add_var_att: Found a match for'
          write(6,'(2a)')'   curr_name=',trim(curr_name)
          write(6,'(2a)')'  curr_label=',trim(curr_label)
          call print_var_att_t( usr_attr(i) )
        endif

        !---Add all attributes associated with usr_attr(i)
        call addattribs(fid, vid, usr_attr(i))

        !---Use the first variable name that matches and ignore the rest
        exit
      enddo

      if (.not.found_attr .and. lmode.eq.1) then
        !--- Look for a default set of meta data and use that if it exists
        do i=1,nvar_usr_attr
          found=.false.
          if ( trim(adjustl(usr_attr(i)%vname)) .eq. "__DEFAULT__" ) then
            found=.true.
            idx=i
          endif
          if (.not.found) cycle
          found_attr = .true.
        enddo

        if (found_attr) then
          if (verbose.gt.-10) then
            write(6,*)'add_var_att: Using DEFAULT attributes for ',trim(curr_name), &
              " = ",trim(usr_attr(idx)%ncname)
          endif

          call addattribs(fid, vid, usr_attr(idx))
        endif
      endif

    endif

    if (.not.found_attr .and. lmode.ne.0 .and. verbose.gt.0) then
      write(6,*)'add_var_att: No variable attributes found for ',trim(curr_name)
    endif

    contains
      subroutine addattribs(fid, vid, attribs)
        !--- Add all attributes associated with attribs to the netcdf variable
        !--- identified by netcdf file id (fid) and netcdf variable id (vid)

        integer(kind=4) :: fid, vid
        type(var_att_t) :: attribs

        !--- local
        integer(kind=4) :: idx, lstr, nval, ret, xtype, idx2
        integer :: verbose=0
        character(512) :: aname, strng
        integer, allocatable      :: ivals(:)
        real(kind=4), allocatable :: rvals(:)
        real(kind=8), allocatable :: dvals(:)

        do idx = 1,attribs%nattr
          aname = " "
          aname = trim(adjustl(attribs % attr(idx) % name))
          xtype = attribs % attr(idx) % xtype
          if (verbose.gt.1) then
            write(6,*)idx,"  xtype, name: ",xtype,trim(aname)
          endif
          select case (xtype)
            case (NF_BYTE)
              write(6,*)'addattribs: BYTE attribute not supported'
              stop
            case (NF_CHAR)
              strng=" "
              strng = trim(adjustl(attribs % attr(idx) % char_vals))
              lstr= len_trim(strng)
              if (lstr.gt.0) then
                ret = nf_put_att_text(fid,vid,trim(aname),lstr,strng)
                call handle_err_nc ("addattribs:nf_put_att_text", ret, fid)
              endif
            case (NF_SHORT)
              write(6,*)'addattribs: SHORT attribute not supported'
              stop
            case (NF_INT)
              nval = attribs % attr(idx) % length
              if (nval.gt.0) then
                allocate( ivals(nval) )
                ivals(1:nval) = attribs % attr(idx) % int_vals(1:nval)
                idx2 = NF_INT
                ret = nf_put_att_int(fid, vid, trim(aname), idx2, nval, ivals)
                deallocate( ivals )
                call handle_err_nc ("addattribs:nf_put_att_int", ret, fid)
              endif
            case (NF_FLOAT)
              nval = attribs % attr(idx) % length
              if (nval.gt.0) then
                allocate( rvals(nval) )
                rvals(1:nval) = attribs % attr(idx) % float_vals(1:nval)
                idx2 = NF_FLOAT
                ret = nf_put_att_real(fid, vid, trim(aname), idx2, nval, rvals)
                deallocate( rvals )
                call handle_err_nc ("addattribs:nf_put_att_real", ret, fid)
              endif
            case (NF_DOUBLE)
              nval = attribs % attr(idx) % length
              if (nval.gt.0) then
                allocate( dvals(nval) )
                dvals(1:nval) = attribs % attr(idx) % double_vals(1:nval)
                idx2 = NF_DOUBLE
                ret = nf_put_att_double(fid, vid, trim(aname), idx2, nval, dvals)
                deallocate( dvals )
                call handle_err_nc ("addattribs:nf_put_att_double", ret, fid)
              endif
            case default
              write(6,*)"addattribs: Invalid attribute type ",xtype
              stop
          end select
        enddo
      end subroutine addattribs

  end subroutine add_var_att

  function valid_nc_name(name_in)
    implicit none
    character(*) :: name_in
    character(len=1024) :: strng, name_out, valid_nc_name
    integer :: i, ich, idx
    logical :: add_pfx

    name_out=' '
    add_pfx = .false.
    !--- Strip leading and trailing space from name_in
    name_out=trim(adjustl(name_in))
    do i=1,len_trim(name_out)
      !--- netcdf variable names can be any alphanumeric character
      !--- as well as underscore (_) or dash (-) but must start
      !--- with an [a-z][A-Z] character
      !--- ascii 48 to ascii  57 are the numbers 0-9
      !--- ascii 65 to ascii  90 are the letters A-Z
      !--- ascii 97 to ascii 122 are the letters a-z
      !--- ascii 45 is dash (-)
      !--- ascii 95 is underscore (_)
      ich = ichar(name_out(i:i))
      if (ich.eq.32) then
        !--- replace spaces with underscore
        name_out(i:i)='_'
      else if (ich.eq.34) then
        !--- replace double quote with dash
        name_out(i:i)='-'
      else if (ich.eq.39) then
        !--- replace single quote with dash
        name_out(i:i)='-'
      else if (ich.eq.46) then
        !--- replace period with dash
        name_out(i:i)='_'
      else if (ich.eq.42) then
        !--- replace star with dash
        name_out(i:i)='_'
      else if (ich.eq.45) then
        !--- replace dash with dash
        name_out(i:i)='-'
      else if (ich.lt.48 .or. ich.gt.122) then
        !--- replace all other illegal characters with underscore
        name_out(i:i)='_'
      else if (ich.gt.57 .and. ich.lt.65) then
        !--- replace all other illegal characters with underscore
        name_out(i:i)='_'
      else if (ich.gt.90 .and. ich.lt.97) then
        !--- replace all other illegal characters with underscore
        name_out(i:i)='_'
      endif
      if (i.eq.1) then
        !--- If the first character is not one of [a-z][A-Z] then
        !--- prepend a valid first character to the output name
        if ( (ich.ge.65 .and. ich.le.90) .or. (ich.ge.97 .and. ich.le.122) ) then
          !--- This is a valid first character
          add_pfx = .false.
        else
          !--- This is not a valid first character
          add_pfx = .true.
        endif
      endif
    enddo

    if ( add_pfx ) then
      !--- The first character is not valid as the first char in a netcdf variable name
      !--- Prepend a valid letter to this name
      idx = len_trim(name_out)
      strng = " "
      strng(1:1) = "n"
      strng(2:1+idx) = trim(adjustl(name_out))
      name_out = " "
      name_out = trim(strng)
    endif

    !--- Return the (possibly) modified value of name_in
    valid_nc_name=' '
    valid_nc_name=name_out

  end function valid_nc_name

END MODULE nc_subs
