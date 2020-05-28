module ccc_subs

  private
  public atm_coords, model_levels, ocn_coords, get_ocn_grid_size
  public query_file, def_modpar

contains

  subroutine def_modpar(verbose_in)
    !=======================================================================
    ! Use values found in a PARM record to define model parameters
    ! Note: variable definitions found on the command line will override
    !       definitions found in the PARM record.
    !
    ! This routine should be called after a PARM record has been read
    ! from an input file (and before any other records are read).
    ! The PARM record is passed in via the module iocom in the idat buffer
    ! This is converted to char and each line is parsed to extract variables
    !
    ! Larry Solheim 
    !=======================================================================

    use nccrip_params

    !--- iocom defines
    !---   maxx, ibuf(8), idat(2*maxx) and wrk(maxx)
    use iocom

    implicit none

    integer, intent(in), optional :: verbose_in

    !--- Input
    !--- ibuf and idat are passed via module iocom

    !--- Local
    integer :: nlines, idx1, lverbose
    character(len=128), allocatable :: lines(:)
    character(4) :: name

    integer :: i,j,k
    character(256) :: cval
    real :: rval

    integer :: nc4to8

    if (present(verbose_in) ) then
      lverbose = verbose_in
    else
      lverbose = verbose
    endif

    !--- Extract the PARM record from idat as text

    !--- ibuf(6) is the number of lines in this CHAR record
    !--- Each line is 128 chars long
    !--- either 32 4-byte words long or 16 8-byte words long
    nlines = ibuf(6)
    allocate ( lines(nlines) )
    lines(:) = " "
    !--- The transfer function will truncate if 32*nlines is too long
    !--- (e.g if we have 64 bit integers in idat) but this should be ok
    !--- ---TODO--- This needs to be tested ---TODO---
    lines(1:nlines) = transfer(idat(1:32*nlines), lines, nlines)

    if ( lverbose.gt.10 ) then
      name = transfer(ibuf(3),name)
      do idx1=1,nlines
        write(6,'(i5,1x,4a)')idx1,name,": -->",lines(idx1),"<--"
      enddo
    endif

    !--- Always return the current value of year and mon, if present
    year_from_file = .false.
    mon_from_file = .false.

    !--- Read lines one by one and extract variable values
    if (nlines .gt. 0) then
      !--- extract the first definition found for each variable
      do j=1,nlines

        if (lverbose.gt.10) then
          write(6,*)trim(lines(j))
        endif

        !--- Do not set int_ib2_year/int_ib2_mon from PARM data if this is a time series file
        !--- Setting these parameters for time series files will cause problems with YYYYMM
        !--- format ibuf2 values which get set to "100*int_ib2_year + int_ib2_mon" in the
        !--- subroutine set_time (when int_ib2_year and int_ib2_mon are > 0) resulting in
        !--- a constant value for all times in the file
        if ( .not. cccma_time_series_in ) then
          !--- year and mon are reset on every call
          if (.not.year_from_file) then
            k=shvval("year",lines(j),cval,rval)
            if (k.eq.1) then
              parm_year = nint(rval)
              if (int_ib2_year.lt.0) then
                !--- Use this value for int_ib2_year
                int_ib2_year = parm_year
              endif
              year_from_file=.true.
            endif
          endif

          if (.not.mon_from_file) then
            k=shvval("mon",lines(j),cval,rval)
            if (k.eq.1) then
              parm_mon = nint(rval)
              if (int_ib2_mon.lt.0) then
                !--- Use this value for int_ib2_mon
                int_ib2_mon = parm_mon
              endif
              mon_from_file=.true.
            endif
          endif
        endif

        !--- runid will be reset every call unless it was set on the command line
        if (.not.runid_from_cmdl) then
          k=shvval("runid",lines(j),runid,rval)
          if (k.eq.1) runid_from_file=.true.
        endif

        !--- The remaining variables will be set only once
        if (.not.delt_from_cmdl .and. .not.delt_from_file) then
          k=shvval("delt",lines(j),cval,delt)
          if (k.eq.1) delt_from_file=.true.
        endif

        if (.not.plid_from_cmdl .and. .not.plid_from_file) then
          k=shvval("plid",lines(j),cval,plid)
          if (k.eq.1) plid_from_file=.true.
        endif

        if (.not.coord_from_cmdl .and. .not.coord_from_file) then
          k=shvval("coord",lines(j),coord,rval)
          if (k.eq.1) then
            icoord = nc4to8(coord(2:5))
            coord_from_file=.true.
          endif
        endif

        if (.not.moist_from_cmdl .and. .not.moist_from_file) then
          k=shvval("moist",lines(j),moist,rval)
          if (k.eq.1) then
            imoist = nc4to8(moist(2:5))
            moist_from_file=.true.
          endif
        endif

        if (.not.sref_from_cmdl .and. .not.sref_from_file) then
          k=shvval("sref",lines(j),cval,sref)
          if (k.eq.1) sref_from_file=.true.
        endif

        if (.not.spow_from_cmdl .and. .not.spow_from_file) then
          k=shvval("spow",lines(j),cval,spow)
          if (k.eq.1) spow_from_file=.true.
        endif

!HOLD        if (.not.lay_from_cmdl .and. .not.lay_from_file) then
!HOLD          k=shvval("lay",lines(j),cval,rval)
!HOLD          if (k.eq.1) then
!HOLD            lay=nint(rval)
!HOLD            lay_from_file=.true.
!HOLD          endif
!HOLD        endif
!HOLD
!HOLD        if (.not.issp_from_cmdl .and. .not.issp_from_file) then
!HOLD          k=shvval("issp",lines(j),cval,rval)
!HOLD          if (k.eq.1) then
!HOLD            issp=nint(rval)
!HOLD            issp_from_file=.true.
!HOLD          endif
!HOLD        endif
!HOLD
!HOLD        if (.not.isgg_from_cmdl .and. .not.isgg_from_file) then
!HOLD          k=shvval("isgg",lines(j),cval,rval)
!HOLD          if (k.eq.1) then
!HOLD            isgg=nint(rval)
!HOLD            isgg_from_file=.true.
!HOLD          endif
!HOLD        endif
!HOLD
!HOLD        if (.not.israd_from_cmdl .and. .not.israd_from_file) then
!HOLD          k=shvval("israd",lines(j),cval,rval)
!HOLD          if (k.eq.1) then
!HOLD            israd=nint(rval)
!HOLD            israd_from_file=.true.
!HOLD          endif
!HOLD        endif
!HOLD
!HOLD        if (.not.isbeg_from_cmdl .and. .not.isbeg_from_file) then
!HOLD          k=shvval("isbeg",lines(j),cval,rval)
!HOLD          if (k.eq.1) then
!HOLD            isbeg=nint(rval)
!HOLD            isbeg_from_file=.true.
!HOLD          endif
!HOLD        endif
!HOLD
!HOLD        if (.not.istr_from_cmdl .and. .not.istr_from_file) then
!HOLD          k=shvval("istr",lines(j),cval,rval)
!HOLD          if (k.eq.1) then
!HOLD            istr=nint(rval)
!HOLD            istr_from_file=.true.
!HOLD          endif
!HOLD        endif

      enddo
    else
      write(6,*)'DEF_MODPAR: nlines=0'
      call xit("DEF_MODPAR",-1)
    endif

    !--- Release memory used
    deallocate ( lines )

    if (lverbose.gt.0) write(6,*)'   runid=',trim(runid)
    if (lverbose.gt.0) write(6,*)'    delt=',delt
    if (lverbose.gt.0) write(6,*)'    plid=',plid
    if (lverbose.gt.0) write(6,*)'   coord=',trim(coord)
    if (lverbose.gt.2) write(6,*)'  icoord=',icoord
    if (lverbose.gt.1) write(6,*)'   moist=',trim(moist)
    if (lverbose.gt.2) write(6,*)'  imoist=',imoist
    if (lverbose.gt.1) write(6,*)'    sref=',sref
    if (lverbose.gt.1) write(6,*)'    spow=',spow
    if (lverbose.gt.1) write(6,'(a,i4)')'     lay=',lay
!HOLD    if (lverbose.gt.0) write(6,'(a,i4)')'    issp=',issp
!HOLD    if (lverbose.gt.0) write(6,'(a,i4)')'    isgg=',isgg
!HOLD    if (lverbose.gt.0) write(6,'(a,i4)')'   israd=',israd
!HOLD    if (lverbose.gt.0) write(6,'(a,i4)')'   isbeg=',isbeg
!HOLD    if (lverbose.gt.0) write(6,'(a,i4)')'    istr=',istr

    contains

    integer function shvval(vname,strng,cval,rval)
    !***********************************************************************
    ! Return the value of a shell variable named vname that is embedded in a
    ! character string.
    ! Output:
    !   cval ...the character value of the variable vname after leading and
    !           trailing single or double quotes are removed
    !   rval ...real value represented by cval or 0 if cval is not numeric
    !
    ! If the string "vname=" is not found in strng then neither cval nor rval
    ! will be altered
    !
    ! Larry Solheim
    ! $Id: modpar.f 648 2011-04-22 03:42:40Z acrnrls $
    !***********************************************************************
    implicit none

    !--- I/O
    character(*) :: vname, strng, cval
    real :: rval

    !--- local
    integer :: n,k,ios
    character(1024) :: stra,strb

    stra=trim(adjustl(vname))//'='
    k=index(strng,trim(adjustl(stra)))
    if (k.gt.0) then
      stra=trim(adjustl(strng(k:)))
      k=index(stra,'=')
      !--- strb is the value of vname with leading space preserved
      strb=" "
      if (k.gt.0) then
        strb=trim(stra(k+1:))
        stra=trim(adjustl(stra(k+1:)))
      endif
      k=index(stra,';')
      if (k.gt.0) stra=trim(adjustl(stra(1:k-1)))
      !--- replace leading and trailing quotes with a space
      !--- ascii 34 is double quote
      !--- ascii 39 is single quote
      if (ichar(stra(1:1)) .eq. 34) stra(1:1)=" " 
      if (ichar(stra(1:1)) .eq. 39) stra(1:1)=" "
      k=len_trim(stra)
      if (ichar(stra(k:k)) .eq. 34) stra(k:k)=" "
      if (ichar(stra(k:k)) .eq. 39) stra(k:k)=" "

      k=index(strb,';')
      if (k.gt.0) strb=trim(strb(1:k-1))
      if (ichar(strb(1:1)) .eq. 34 .or. &
          ichar(strb(1:1)) .eq. 39) then
        n=len_trim(strb)
        strb(1:n-1)=strb(2:n)
        strb(n:n)=" "
      endif
      k=len_trim(strb)
      if (ichar(strb(k:k)) .eq. 34 .or. &
          ichar(strb(k:k)) .eq. 39) then
        strb(k:k)=" "
      endif

      cval = trim(adjustl(stra))
      if (verify(trim(cval),'+-.0123456789eEdD') .ne. 0) then
        !--- The value is not numeric
        rval=0.0
        !--- return a char value with leading space preserved
        cval=trim(strb)
      else
        read(cval,*,iostat=ios)rval
        if (ios.ne.0) then
          !--- Abort on error
          write(6,*)"def_modpar:shvval: Internal read error", &
            " on --> ",trim(cval)," <-- in script line"
          write(6,*)trim(strng)
          call abort
        endif
      endif
      shvval = 1
    else
      shvval = 0
    endif
    end function shvval

  end subroutine def_modpar

  subroutine query_file(iu, xbuf, nx, ny, nz, rawlev, for_this)
    !=====================================================================
    ! Read the first few records of a CCCma binary file to extract info
    ! about the first variable found in that file.
    !=====================================================================

    use nccrip_params, only : verbose
    use nccrip_params, only : set_dim_time_interval, dim_time_interval

    !--- iocom defines
    !---   maxx, ibuf(8), idat(2*maxx) and wrk(maxx)
    use iocom

    !--- time related stuff
    use time_subs

    use strings, only : tolower

    implicit none

    integer, intent(in)  :: iu
    integer, intent(out) :: xbuf(8), nx, ny, nz
    integer, intent(out) :: rawlev(*)
    character(len=10), intent(in) :: for_this

    !--- local
    logical :: ok, get_time_interval
    integer :: nc4to8
    character(256) :: strng = ' '
    integer :: ibuf2_start(8), ibuf2_next(8), ibuf4_start
    integer :: nlines, idx1
    real(kind=8) :: curr_time, prev_time
    type (time_t), pointer :: this_time

    character(4)   :: kind, name
    character(64)  :: curr_label

    !--- Always set this false for now. It may be used in the future.
    get_time_interval = .false.

    !--- Read the first few records in the input file to determine if it
    !--- contains 2d or 3d data and to determine the horizontal resolution.
    !--- Note: only one variable allowed per file and all levels for a given
    !--- time must appear as a single contiguous block in the input file.
    !--- Also, no duplicate levels are allowed.

    call getfld2(iu,wrk,-1,-1,-1,-1,ibuf,maxx,ok)
    if (.not.ok) then
      inquire(iu,name=strng)
      write(6,*)"query_file: Unable to read ",trim(strng)
      call xit("QUERY_FILE",-1)
    endif

    kind = transfer(ibuf(1),kind)
    if ( kind .eq. "LABL" ) then
      !--- Set curr_label to the value of the most recent LABL read
      curr_label=" "
      curr_label = transfer(idat(1:16), curr_label)
      if (verbose.gt.10) then
        write(6,'(3a)')"LABL: -->",curr_label,"<--"
      endif
    endif
    if ( kind .eq. "CHAR" ) then
      name = transfer(ibuf(3),name)
      if ( name .eq. "PARM" ) then
        !--- Use info in this PARM record to set model parameters
        call def_modpar()
      endif
    endif

    !--- Process LABL and CHAR records separatey
    do while ( (ibuf(1).eq.nc4to8("LABL")) .or. (ibuf(1).eq.nc4to8("CHAR")) )

      call getfld2(iu,wrk,-1,-1,-1,-1,ibuf,maxx,ok)
      if (.not.ok) then
        inquire(iu,name=strng)
        write(6,*)"query_file: Only CHAR and/or LABL records found in ",trim(strng)
        call xit("QUERY_FILE",-2)
      endif

      kind = transfer(ibuf(1),kind)
      if ( kind .eq. "LABL" ) then
        !--- Set curr_label to the value of the most recent LABL read
        curr_label=" "
        curr_label = transfer(idat(1:16), curr_label)
        if (verbose.gt.10) then
          write(6,'(3a)')"LABL: -->",curr_label,"<--"
        endif
      endif
      if ( kind .eq. "CHAR" ) then
        name = transfer(ibuf(3),name)
        if ( name .eq. "PARM" ) then
          !--- Use info in this PARM record to set model parameters
          call def_modpar()
        endif
      endif

    enddo

    !--- Assign the first non LABL non CHAR record to xbuf
    xbuf(1:8) = ibuf(1:8)

    !--- When the only output is the variable name, write it and stop here
    call tolower(for_this,strng)
    if ( trim(adjustl(strng)) .eq. "name" ) then
      write(6,'(a4)')xbuf(3)
      return
    endif

    if (verbose.gt.0) then
      write(6,'(a,1x,a4,1x,i10,1x,a4,5i8)')"QUERY_FILE ibuf4:",ibuf(1:8)
    endif

    !--- Assign horizontal dimension lengths from the first record in the file
    kind = transfer(ibuf(1),kind)
    if (kind.eq."ZONL") then
      nx = ibuf(6)
      ny = ibuf(5)
    else
      nx = ibuf(5)
      ny = ibuf(6)
    endif

    !--- Determine vertical dimension length by reading records until ibuf4 changes
    nz = 1
    rawlev(1) = ibuf(4)

    !--- Read records until the level (ibuf4) repeats
    ibuf2_start(1:8) = ibuf(1:8)
    ibuf2_next(1:8)  = ibuf(1:8)
    ibuf(2) = 1+ibuf(2)   !--- avoid a false positive on the first iteration
    ibuf4_start = ibuf(4)
    ibuf(4) = 1+ibuf(4)   !--- avoid a false positive on the first iteration
    ok = .true.
    do while (ok .and. ibuf(4).ne.ibuf4_start)
      call getfld2(iu,wrk,-1,-1,-1,-1,ibuf,maxx,ok)
      if ( .not.ok ) exit

      !--- Skip all LABL and CHAR records
      if ( ibuf(1).eq.nc4to8("LABL") ) then
        !--- Set curr_label to the value of the most recent LABL read
        curr_label=" "
        curr_label = transfer(idat(1:16), curr_label)
        if (verbose.gt.10) then
          write(6,'(3a)')"LABL: -->",curr_label,"<--"
        endif
        cycle
      endif

      if ( ibuf(1).eq.nc4to8("CHAR") ) then
        name = transfer(ibuf(3),name)
        if ( name .eq. "PARM" ) then
          !--- Use info in this PARM record to set model parameters
          call def_modpar()
        endif
        cycle
      endif

      ibuf2_next(1:8)  = ibuf(1:8)

      if (verbose.gt.0) then
        write(6,'(a,1x,a4,1x,i10,1x,a4,5i8)')"QUERY_FILE ibuf4:",ibuf(1:8)
      endif
      if (ibuf(4).ne.ibuf4_start) then
        nz=nz+1
        if (nz.gt.1000) then
          write(6,*)"query_file: Number of levels exceeds 1000"
          call xit("QUERY_FILE",-3)
        endif
        rawlev(nz) = ibuf(4)
      endif
    enddo

    rewind(iu)
  
    if ( set_dim_time_interval ) then
      !--- Ensure we get 2 distinct time values
      ok = .true.
      ibuf(2) = ibuf2_next(2)
      do while ( ok .and. ibuf(2).eq.ibuf2_start(2) )
        call getfld2(iu,wrk,-1,-1,-1,-1,ibuf,maxx,ok)
        if ( .not.ok ) exit

        !--- Skip all LABL and CHAR records
        if ( ibuf(1).eq.nc4to8("LABL") .or. ibuf(1).eq.nc4to8("CHAR") ) cycle

        if (verbose.gt.0) then
          write(6,'(a,1x,a4,1x,i10,1x,a4,5i8)')"QUERY_FILE ibuf2:",ibuf(1:8)
        endif

        ibuf2_next(1:8) = ibuf(1:8)
      enddo

      rewind(iu)

      if ( get_time_interval ) then
        !--- Determine the time interval between the first 2 records that differ in time
        if (verbose.gt.0) then
          write(6,'(a,1x,a4,1x,i10,1x,a4,5i8)')"QUERY_FILE: ibuf2_start ",ibuf2_start(1:8)
        endif
        call set_time(this_time, ibuf2_start, verbose=0)
        if ( associated(this_time) ) then
          prev_time = this_time%time
        else
          prev_time = 0.d0
        endif

        if (verbose.gt.0) then
          write(6,'(a,1x,a4,1x,i10,1x,a4,5i8)')"QUERY_FILE: ibuf2_next  ",ibuf2_next(1:8)
        endif
        call set_time(this_time, ibuf2_next, verbose=0)
        if ( associated(this_time) ) then
          curr_time = this_time%time
        else
          curr_time = prev_time
        endif

        dim_time_interval = curr_time - prev_time

        !--- Destroy the temporary time records just created by the calls to set_time
        if ( associated(master_time) ) call time_free(master_time)

        if (verbose.gt.10) then
          write(6,*)'  time 1: ',prev_time
          write(6,*)'  time 2: ',curr_time
          write(6,*)'interval: ',dim_time_interval
        endif
      else
        dim_time_interval = -1.d0
      endif
    endif

    !--- Write all info
    write(6,'(a,a4,1x,i10,1x,a4,5i8)')"  ibuf: ",xbuf(1:8)
    write(6,'(a,i10)')"  nlev: ",nz
    write(6,'(a,200i10)')"levels: ",rawlev(1:nz)

  end subroutine query_file

  subroutine atm_coords(lon, lat, lon_bnds, lat_bnds, nlon, nlat, hgid, &
                        usr_lon, usr_lat, usr_lon_bnds, usr_lat_bnds)
    !=====================================================================
    ! Define longitude and gaussian latitude for a given resolution
    !=====================================================================

    use nccrip_params, only : remove_cyclic_lon, verbose

    implicit none

    real(kind=8), intent(out), dimension(:) :: lon, lat
    real(kind=8), intent(out), dimension(:) :: lon_bnds, lat_bnds
    integer, intent(in) :: nlat, nlon, hgid
    real(kind=8), intent(in), dimension(:), optional :: usr_lon, usr_lat
    real(kind=8), intent(in), dimension(:), optional :: usr_lon_bnds, usr_lat_bnds

    !--- local
    integer :: idx

    !-- arrays used by gaussg and trigl to get gaussian info
    integer, parameter :: nlat_max=1025
    real(kind=8) :: sinl(nlat_max),wgt(nlat_max),cosl(nlat_max)
    real(kind=8) :: rad(nlat_max),wocs(nlat_max)

    real(kind=8) :: dx, dy, xoffset, yoffset, cfac, dx1, dx2

    select case (hgid)
      case (0)
        !--- This is a gaussian grid

        if (remove_cyclic_lon) then
          !--- longitude in degrees for a gaussian grid with no overlap lon
          dx=360.d0/dble(nlon)
          do idx=1,nlon
            lon(idx) = dx*(idx-1)
          enddo
        else
          !--- longitude in degrees for a gaussian grid with overlap lon
          dx=360.d0/dble(nlon-1)
          do idx=1,nlon-1
            lon(idx) = dx*(idx-1)
          enddo
          lon(nlon) = 360.d0      
        endif

        xoffset=dx/2.d0
        lon_bnds(1)      = lon(1)    - xoffset
        lon_bnds(nlon+1) = lon(nlon) + xoffset
        do idx=2,nlon
          lon_bnds(idx) = lon(idx-1) + xoffset
        enddo

        if (nlat.lt.2) then
          write(6,'(a,i6,a)')'atm_coords: Invalid nlat = ',nlat,' for gaussian grid.'
          call xit("atm_coords",-1)
        endif

        !--- gaussian latitude in degrees
        call gaussg(nlat/2,sinl,wgt,cosl,rad,wocs)
        call trigl (nlat/2,sinl,wgt,cosl,rad,wocs)
        cfac=180.d0/3.14159265358979323846d0
        do idx=1,nlat/2
          lat(idx)=rad(idx)*cfac
          lat(nlat-idx+1)=rad(nlat-idx+1)*cfac
        enddo
        if (mod(nlat,2).ne.0) then
          lat(nlat/2+1) = 0.d0
        endif

        lat_bnds(1)      = -90.d0
        lat_bnds(nlat+1) =  90.d0
        do idx=2,nlat
          lat_bnds(idx) = lat(idx-1) + 0.5d0*(lat(idx)-lat(idx-1))
        enddo

      case (1,2)
        !--- This is a regular lat-lon grid

        if (hgid .eq. 1) then
          !--- The grid read from the input file does not contain a cyclic longitude
          !--- lon ranges from 0 to 360-dx
          if (remove_cyclic_lon) then
            !--- The value of nlon passed into this routine is 1 less than the
            !--- number of longitudes read from the input file
            dx=360.d0/dble(nlon+1)
          else
            !--- The value of nlon passed into this routine is identical to the
            !--- number of longitudes read from the input file
            dx=360.d0/dble(nlon)
          endif
        else
          !--- The grid read from the input file contains a cyclic longitude
          !--- lon ranges from 0 to 360
          if (remove_cyclic_lon) then
            !--- The value of nlon passed into this routine is 1 less than the
            !--- number of longitudes read from the input file
            dx=360.d0/dble(nlon)
          else
            !--- The value of nlon passed into this routine is identical to the
            !--- number of longitudes read from the input file
            dx=360.d0/dble(nlon-1)
          endif
        endif
        xoffset=dx/2.d0
        do idx=1,nlon
          lon(idx) = dx*(idx-1)
        enddo

        lon_bnds(1)      = lon(1)    - xoffset
        lon_bnds(nlon+1) = lon(nlon) + xoffset
        do idx=2,nlon
          lon_bnds(idx) = lon(idx-1) + xoffset
        enddo

        !--- lat ranges from -90 to 90
        dy=180.d0/dble(nlat-1)
        yoffset=dy/2.d0
        do idx=1,nlat
          lat(idx) = -90.d0 + dy*(idx-1)
        enddo

        lat_bnds(1)      = -90.d0
        lat_bnds(nlat+1) =  90.d0
        do idx=2,nlat
          lat_bnds(idx) = lat(idx-1) + yoffset
        enddo

      case (3,4)
        !--- This is an offset regular lat-lon grid

        if (hgid .eq. 3) then
          !--- The grid read from the input file does not contain a cyclic longitude
          !--- lon ranges from 0+dx/2 to 360-dx/2
          if (remove_cyclic_lon) then
            !--- The value of nlon passed into this routine is 1 less than the
            !--- number of longitudes read from the input file
            dx=360.d0/dble(nlon+1)
          else
            !--- The value of nlon passed into this routine is identical to the
            !--- number of longitudes read from the input file
            dx=360.d0/dble(nlon)
          endif
        else
          !--- The grid read from the input file contains a cyclic longitude
          !--- lon ranges from 0+dx/2 to 360+dx/2
          if (remove_cyclic_lon) then
            !--- The value of nlon passed into this routine is 1 less than the
            !--- number of longitudes read from the input file
            dx=360.d0/dble(nlon)
          else
            !--- The value of nlon passed into this routine is identical to the
            !--- number of longitudes read from the input file
            dx=360.d0/dble(nlon-1)
          endif
        endif
        xoffset=dx/2.d0
        do idx=1,nlon
          lon(idx) = dx*(idx-1) + xoffset
        enddo

        lon_bnds(1)      = lon(1)    - xoffset
        lon_bnds(nlon+1) = lon(nlon) + xoffset
        do idx=2,nlon
          lon_bnds(idx) = lon(idx-1) + xoffset
        enddo

        !--- lat ranges from -90+dy/2 to 90-dy/2
        dy=180.d0/dble(nlat)
        yoffset=dy/2.d0
        do idx=1,nlat
          lat(idx) = yoffset - 90.d0 + dy*(idx-1)
        enddo

        lat_bnds(1)      = -90.d0
        lat_bnds(nlat+1) =  90.d0
        do idx=2,nlat
          lat_bnds(idx) = lat(idx-1) + yoffset
        enddo

      case (5)
        !--- This is a ZONL grid --- level vs gaussian latitude

        if (nlon.ge.1) then
          !--- Return a single longitude with a value 0
          lon(1) = 0.d0
          lon_bnds(1) = -1.d0
          lon_bnds(2) =  1.d0
        endif

        !--- gaussian latitude in degrees
        call gaussg(nlat/2,sinl,wgt,cosl,rad,wocs)
        call trigl (nlat/2,sinl,wgt,cosl,rad,wocs)
        cfac=180.d0/3.14159265358979323846d0
        do idx=1,nlat/2
          lat(idx)=rad(idx)*cfac
          lat(nlat-idx+1)=rad(nlat-idx+1)*cfac
        enddo
        if (mod(nlat,2).ne.0) then
          lat(nlat/2+1) = 0.d0
        endif

        lat_bnds(1)      = -90.d0
        lat_bnds(nlat+1) =  90.d0
        do idx=2,nlat
          lat_bnds(idx) = lat(idx-1) + 0.5d0*(lat(idx)-lat(idx-1))
        enddo

      case (6)
        !--- This is a ZONL grid --- level vs regular latitude

        if (nlon.ge.1) then
          !--- Return a single longitude with a value 0
          lon(1) = 0.d0
          lon_bnds(1) = -1.d0
          lon_bnds(2) =  1.d0
        endif

        !--- lat ranges from -90 to 90
        dy=180.d0/dble(nlat-1)
        yoffset=dy/2.d0
        do idx=1,nlat
          lat(idx) = -90.d0 + dy*(idx-1)
        enddo

        lat_bnds(1)      = -90.d0
        lat_bnds(nlat+1) =  90.d0
        do idx=2,nlat
          lat_bnds(idx) = lat(idx-1) + yoffset
        enddo

      case (7)
        !--- This is a ZONL grid --- level vs offset regular latitude

        if (nlon.ge.1) then
          !--- Return a single longitude with a value 0
          lon(1) = 0.d0
          lon_bnds(1) = -1.d0
          lon_bnds(2) =  1.d0
        endif

      case (10)
        !--- This is a SPEC grid
        do idx=1,nlon
          lon(idx)=idx
        enddo
        lon_bnds(1) = 0.d0
        lon_bnds(2:nlon+1) = lon(1:nlon)

        if (nlat.ge.1) then
          !--- Return a single latitude with a value 0
          lat(1) = 0.d0
          lat_bnds(1) = -1.d0
          lat_bnds(2) =  1.d0
        endif

      case (15)
        !--- This grid is regular in longitude but has a user supplied set of latitudes

        !--- latitude is supplied by the user
        if ( .not. present(usr_lat) ) then
          write(6,'(a)')'atm_coords: User supplied latitude values are missing.'
          call xit("atm_coords",-2)
        endif

        if ( nlat .ne. size(usr_lat) ) then
          write(6,'(a)')'atm_coords: User supplied latitude size mismatch.'
          write(6,'(2(a,i8))')'    nlat=',nlat,'  size(usr_lat)=',size(usr_lat)
          call xit("atm_coords",-2)
        endif

        if ( present(usr_lat_bnds) ) then
          if ( size(usr_lat_bnds) .ne. nlat+1 ) then
            write(6,'(a)')'atm_coords: User supplied latitude bounds size mismatch.'
            write(6,'(2(a,i8))')'    nlat+1=',nlat+1, &
                                '  size(usr_lat_bnds)=',size(usr_lat_bnds)
            call xit("atm_coords",-2)
          endif
        endif

        if (remove_cyclic_lon) then
          !--- longitude in degrees for a regular grid with no overlap lon
          dx=360.d0/dble(nlon)
          do idx=1,nlon
            lon(idx) = dx*(idx-1)
          enddo
        else
          !--- longitude in degrees for a regular grid with overlap lon
          dx=360.d0/dble(nlon-1)
          do idx=1,nlon-1
            lon(idx) = dx*(idx-1)
          enddo
          lon(nlon) = 360.d0      
        endif

        xoffset=dx/2.d0
        lon_bnds(1)      = lon(1)    - xoffset
        lon_bnds(nlon+1) = lon(nlon) + xoffset
        do idx=2,nlon
          lon_bnds(idx) = lon(idx-1) + xoffset
        enddo

        if ( nlat == 1 ) then
          lat(1) = usr_lat(1)
          if ( present(usr_lat_bnds) ) then
            lat_bnds(1) = usr_lat_bnds(1)
            lat_bnds(2) = usr_lat_bnds(2)
          else
            lat_bnds(1) = -90.0
            lat_bnds(2) =  90.0
          endif
        else
          do idx=1,nlat
            lat(idx) = usr_lat(idx)
          enddo
          if ( present(usr_lat_bnds) ) then
            do idx=1,nlat+1
              lat_bnds(idx) = usr_lat_bnds(idx)
            enddo
          else
            do idx=1,nlat
              if (idx == 1) then
                dx1 = 0.5*(usr_lat(idx+1) - usr_lat(idx))
                dx2 = 0.5*(usr_lat(idx+1) - usr_lat(idx))
              else if (idx == nlat) then
                dx1 = 0.5*(usr_lat(idx) - usr_lat(idx-1))
                dx2 = 0.5*(usr_lat(idx) - usr_lat(idx-1))
              else
                dx1 = 0.5*(usr_lat(idx) - usr_lat(idx-1))
                dx2 = 0.5*(usr_lat(idx+1) - usr_lat(idx))
              endif
              lat_bnds(idx)   = usr_lat(idx) - dx1
              lat_bnds(idx+1) = usr_lat(idx) + dx2
            enddo
          endif
        endif

      case (16)
        !--- This grid has a user supplied set of longitudes and gaussian latitudes

        !--- longitude is supplied by the user
        if ( .not. present(usr_lon) ) then
          write(6,'(a)')'atm_coords: User supplied longitude values are missing.'
          call xit("atm_coords",-2)
        endif

        if ( nlon .ne. size(usr_lon) ) then
          write(6,'(a)')'atm_coords: User supplied longitude size mismatch.'
          write(6,'(2(a,i8))')'    nlon=',nlon,'  size(usr_lon)=',size(usr_lon)
          call xit("atm_coords",-2)
        endif

        if ( present(usr_lon_bnds) ) then
          if ( size(usr_lon_bnds) .ne. nlon+1 ) then
            write(6,'(a)')'atm_coords: User supplied longitude bounds size mismatch.'
            write(6,'(2(a,i8))')'    nlon+1=',nlon+1, &
                                '  size(usr_lon_bnds)=',size(usr_lon_bnds)
            call xit("atm_coords",-2)
          endif
        endif

        if ( nlon == 1 ) then
          lon(1) = usr_lon(1)
          if ( present(usr_lon_bnds) ) then
            lon_bnds(1) = usr_lon_bnds(1)
            lon_bnds(2) = usr_lon_bnds(2)
          else
            lon_bnds(1) =   0.0
            lon_bnds(2) = 360.0
          endif
        else
          do idx=1,nlon
            lon(idx) = usr_lon(idx)
          enddo
          if ( present(usr_lon_bnds) ) then
            do idx=1,nlon+1
              lon_bnds(idx) = usr_lon_bnds(idx)
            enddo
          else
            do idx=1,nlon
              if (idx == 1) then
                dx1 = 0.5*(usr_lon(idx+1) - usr_lon(idx))
                dx2 = 0.5*(usr_lon(idx+1) - usr_lon(idx))
              else if (idx == nlon) then
                dx1 = 0.5*(usr_lon(idx) - usr_lon(idx-1))
                dx2 = 0.5*(usr_lon(idx) - usr_lon(idx-1))
              else
                dx1 = 0.5*(usr_lon(idx) - usr_lon(idx-1))
                dx2 = 0.5*(usr_lon(idx+1) - usr_lon(idx))
              endif
              lon_bnds(idx)   = usr_lon(idx) - dx1
              lon_bnds(idx+1) = usr_lon(idx) + dx2
            enddo
          endif
        endif

        if (nlat.lt.2) then
          write(6,'(a,i6,a)')'atm_coords: Invalid nlat = ',nlat,' for gaussian grid.'
          call xit("atm_coords",-1)
        endif

        !--- gaussian latitude in degrees
        call gaussg(nlat/2,sinl,wgt,cosl,rad,wocs)
        call trigl (nlat/2,sinl,wgt,cosl,rad,wocs)
        cfac=180.d0/3.14159265358979323846d0
        do idx=1,nlat/2
          lat(idx)=rad(idx)*cfac
          lat(nlat-idx+1)=rad(nlat-idx+1)*cfac
        enddo
        if (mod(nlat,2).ne.0) then
          lat(nlat/2+1) = 0.d0
        endif

        lat_bnds(1)      = -90.d0
        lat_bnds(nlat+1) =  90.d0
        do idx=2,nlat
          lat_bnds(idx) = lat(idx-1) + 0.5d0*(lat(idx)-lat(idx-1))
        enddo

      case (17)
        !--- This grid has a user supplied set of latitudes and longitudes

        !--- latitude is supplied by the user
        if ( .not. present(usr_lat) ) then
          write(6,'(a)')'atm_coords: User supplied latitude values are missing.'
          call xit("atm_coords",-2)
        endif

        if ( nlat .ne. size(usr_lat) ) then
          write(6,'(a)')'atm_coords: User supplied latitude size mismatch.'
          write(6,'(2(a,i8))')'    nlat=',nlat,'  size(usr_lat)=',size(usr_lat)
          call xit("atm_coords",-2)
        endif

        if ( present(usr_lat_bnds) ) then
          if ( size(usr_lat_bnds) .ne. nlat+1 ) then
            write(6,'(a)')'atm_coords: User supplied latitude bounds size mismatch.'
            write(6,'(2(a,i8))')'    nlat+1=',nlat+1, &
                                '  size(usr_lat_bnds)=',size(usr_lat_bnds)
            call xit("atm_coords",-2)
          endif
        endif

        !--- longitude is supplied by the user
        if ( .not. present(usr_lon) ) then
          write(6,'(a)')'atm_coords: User supplied longitude values are missing.'
          call xit("atm_coords",-2)
        endif

        if ( nlon .ne. size(usr_lon) ) then
          write(6,'(a)')'atm_coords: User supplied longitude size mismatch.'
          write(6,'(2(a,i8))')'    nlon=',nlon,'  size(usr_lon)=',size(usr_lon)
          call xit("atm_coords",-2)
        endif

        if ( present(usr_lon_bnds) ) then
          if ( size(usr_lon_bnds) .ne. nlon+1 ) then
            write(6,'(a)')'atm_coords: User supplied longitude bounds size mismatch.'
            write(6,'(2(a,i8))')'    nlon+1=',nlon+1, &
                                '  size(usr_lon_bnds)=',size(usr_lon_bnds)
            call xit("atm_coords",-2)
          endif
        endif

        if ( nlon == 1 ) then
          lon(1) = usr_lon(1)
          lon_bnds(1) =   0.0
          lon_bnds(2) = 360.0
        else
          do idx=1,nlon
            lon(idx) = usr_lon(idx)
          enddo
          if ( present(usr_lon_bnds) ) then
            do idx=1,nlon+1
              lon_bnds(idx) = usr_lon_bnds(idx)
            enddo
          else
            do idx=1,nlon
              if (idx == 1) then
                dx1 = 0.5*(usr_lon(idx+1) - usr_lon(idx))
                dx2 = 0.5*(usr_lon(idx+1) - usr_lon(idx))
              else if (idx == nlon) then
                dx1 = 0.5*(usr_lon(idx) - usr_lon(idx-1))
                dx2 = 0.5*(usr_lon(idx) - usr_lon(idx-1))
              else
                dx1 = 0.5*(usr_lon(idx) - usr_lon(idx-1))
                dx2 = 0.5*(usr_lon(idx+1) - usr_lon(idx))
              endif
              lon_bnds(idx)   = usr_lon(idx) - dx1
              lon_bnds(idx+1) = usr_lon(idx) + dx2
            enddo
          endif
        endif

        if ( nlat == 1 ) then
          lat(1) = usr_lat(1)
          lat_bnds(1) = -90.0
          lat_bnds(2) =  90.0
        else
          do idx=1,nlat
            lat(idx) = usr_lat(idx)
          enddo
          if ( present(usr_lat_bnds) ) then
            do idx=1,nlat+1
              lat_bnds(idx) = usr_lat_bnds(idx)
            enddo
          else
            do idx=1,nlat
              if (idx == 1) then
                dx1 = 0.5*(usr_lat(idx+1) - usr_lat(idx))
                dx2 = 0.5*(usr_lat(idx+1) - usr_lat(idx))
              else if (idx == nlat) then
                dx1 = 0.5*(usr_lat(idx) - usr_lat(idx-1))
                dx2 = 0.5*(usr_lat(idx) - usr_lat(idx-1))
              else
                dx1 = 0.5*(usr_lat(idx) - usr_lat(idx-1))
                dx2 = 0.5*(usr_lat(idx+1) - usr_lat(idx))
              endif
              lat_bnds(idx)   = usr_lat(idx) - dx1
              lat_bnds(idx+1) = usr_lat(idx) + dx2
            enddo
          endif
        endif

      case default
        !--- Unrecongnized grid type
        write(6,'(a,i5)')'atm_coords: Invalid grid type ',hgid
        call xit("atm_coords",-2)

        !--- lat ranges from -90+dy/2 to 90-dy/2
        dy=180.d0/dble(nlat)
        yoffset=dy/2.d0
        do idx=1,nlat
          lat(idx) = yoffset - 90.d0 + dy*(idx-1)
        enddo

        lat_bnds(1)      = -90.d0
        lat_bnds(nlat+1) =  90.d0
        do idx=2,nlat
          lat_bnds(idx) = lat(idx-1) + yoffset
        enddo

    end select

    if (verbose.gt.10) then
      write(6,*)"lon: "
      write(6,'(10g14.6)')lon(1:nlon)
      write(6,*)"lon_bnds: "
      write(6,'(10g14.6)')lon_bnds(1:nlon+1)
      write(6,*)"lat: "
      write(6,'(10g14.6)')lat(1:nlat)
      write(6,*)"lat_bnds: "
      write(6,'(10g14.6)')lat_bnds(1:nlat+1)
    endif

    return
  end subroutine atm_coords

  subroutine model_levels(nlev, clev, interface_lev, etad, etad_bnds, &
                          alev, alev_bnds, blev, blev_bnds)
  !=====================================================================
  ! Determine model levels and coordinate factors a and b given a set of
  ! coded pressure levels.
  !
  ! The values in clev(nlev) are the coded pressure levels, ordered top to
  ! bottom and at cell centers, that will be used to determine eta values.
  !
  ! The pressure will be determined from
  !    p(i,j,k,n) = alev(k) + blev(k)*ps(i,j,n)
  ! where ps(i,j,n) is the time dependent surface pressure (in Pa)
  !
  ! alev_bnds and blev_bnds are the a and b coefficients corresponding to
  ! the layer interface levels, including both the surface and the top
  ! of model levels.
  !=====================================================================
    use nccrip_params, only : plid, coord, verbose

    implicit none

    integer, intent(in) :: nlev

    !--- clev is an array of coded pressure levels used by the atm
    !--- These should be "mid cell" values
    integer, intent(in), dimension(nlev) :: clev

    !--- interface_lev=.true. means return values for "top of cell".
    !--- Regardless of interface_lev's value, it is assumed that the coded level
    !--- values input via clev correspond to the middle of the vertical cells
    logical, intent(in) :: interface_lev

    real(8), intent(out), dimension(nlev) :: etad, alev, blev
    real(8), intent(out), dimension(nlev+1) :: &
        etad_bnds, alev_bnds, blev_bnds

    !--- Local
    integer :: icoord, nc4to8
    integer, parameter :: lay=2
    logical :: top_to_bottom = .true.
    external nc4to8
    real(8), allocatable, dimension(:) :: &
        eta, eta_bnd, dum, dum_bnd, a, b, a_bnd, b_bnd
    real(8) :: plidd
    real(8), allocatable :: ddum(:)

    allocate(eta(nlev),eta_bnd(nlev),dum(nlev),dum_bnd(nlev))
    allocate(a(nlev),b(nlev),a_bnd(nlev),b_bnd(nlev))
    allocate ( ddum(nlev+1) )

    !--- convert coded pressure levels to eta values
    call lvdcode_8(eta,clev,nlev)
    eta(1:nlev) = 0.001d0*eta(1:nlev)

    !--- determine eta base levels
    dum(1:nlev)=eta(1:nlev)
    call bascal_8 (eta_bnd, dum_bnd, eta, dum, nlev, lay)

    !--- determine a and b coordinates
    !--- plid and coord are passed in through the usr_input module
    if (plid.lt.0.0 .or. len_trim(coord).le.0) then
      write(6,*)"Model levels are requested but one (or both) of coord or plid is not set."
      call xit("model_levels",-1)
    endif
    plidd=dble(plid)
    icoord=nc4to8(coord(2:5))
    call coordab_8 (a, b, nlev, eta ,icoord, plidd)
    call coordab_8 (a_bnd, b_bnd, nlev, eta_bnd ,icoord, plidd)

    !--- assign these values to the output arrays
    if (interface_lev) then
      !--- Return values at interface levels (top of cell)
      !--- Assume the input clev values are at mid cell levels
      etad(1) = plidd/101320.D0   ! factor used in coordab
      etad(2:nlev+1) = eta_bnd(1:nlev)
      alev(1) = plidd
      alev(2:nlev+1) = a_bnd(1:nlev)
      blev(1) = 0.d0
      blev(2:nlev+1) = b_bnd(1:nlev)
      etad_bnds(1) = 0.d0
      etad_bnds(2:nlev+1) = eta(1:nlev)
      alev_bnds(1)=0.d0
      alev_bnds(2:nlev+1)=a(1:nlev)
      blev_bnds(1)=-b(1)
      blev_bnds(2:nlev+1)=b(1:nlev)
    else
      !--- Return values at mid cell levels
      !--- Assume the input clev values are at mid cell levels
      etad(1:nlev) = eta(1:nlev)
      alev(1:nlev) = a(1:nlev)
      blev(1:nlev) = b(1:nlev)
      etad_bnds(2:nlev+1) = eta_bnd(1:nlev)
      etad_bnds(1) = plidd/101320.D0   ! factor used in coordab
      alev_bnds(2:nlev+1)=a_bnd(1:nlev)
      alev_bnds(1)=plidd
      blev_bnds(2:nlev+1)=b_bnd(1:nlev)
      blev_bnds(1)=0.0
    endif

    if (.not.top_to_bottom) then
      !--- output should be ordered bottom to top
      ddum(1:nlev) = etad(1:nlev)
      etad(1:nlev) = ddum(nlev:1:-1)
      ddum(1:nlev) = alev(1:nlev)
      alev(1:nlev) = ddum(nlev:1:-1)
      ddum(1:nlev) = blev(1:nlev)
      blev(1:nlev) = ddum(nlev:1:-1)
      ddum(1:nlev+1)      = etad_bnds(1:nlev+1)
      etad_bnds(1:nlev+1) = ddum(nlev+1:1:-1)
      ddum(1:nlev+1)      = alev_bnds(1:nlev+1)
      alev_bnds(1:nlev+1) = ddum(nlev+1:1:-1)
      ddum(1:nlev+1)      = blev_bnds(1:nlev+1)
      blev_bnds(1:nlev+1) = ddum(nlev+1:1:-1)
    endif

    if (verbose.gt.10) then
      write(6,*)'ETA: '
      write(6,'(8g22.14)')etad(1:nlev)
      write(6,*)'ETA_bnds: '
      write(6,'(8g22.14)')etad_bnds(1:nlev+1)
      write(6,*)'A: '
      write(6,'(8g22.14)')alev(1:nlev)
      write(6,*)'A_bnds: '
      write(6,'(8g22.14)')alev_bnds(1:nlev+1)
      write(6,*)'B: '
      write(6,'(8g22.14)')blev(1:nlev)
      write(6,*)'B_bnds: '
      write(6,'(8g22.14)')blev_bnds(1:nlev+1)
      write(6,*)'PLID = ',plidd,'   COORD = ',coord
    endif

    !--- clean up
    deallocate(eta,eta_bnd,dum,dum_bnd,a,b,a_bnd,b_bnd,ddum)

    return
  end subroutine model_levels

  subroutine lvdcode_8 (vc,ibuf4,nlev)
    !=====================================================================
    ! 8 byte version of lvdcode
    !
    ! Determine levels values from coded level values 
    !=====================================================================
    !--- * VC = VERTICAL COORDINATE: PRESSURE IN MB OR (ETA*1000)
    !--- * IBUF4 = CODED LABEL FOR LEVEL IN THE FOLLOWING FORMS: 
    !--- *   1)  -XAAA = A.AA E-X     IF VC <  1 
    !--- *   2)   AAAA = AAAA         IF VC >= 1 

    implicit real*8 (a-h,o-z), integer (i-n)
    integer nlev, ibuf4(nlev)
    real*8 vc(nlev)
 
    character string*8
    !-----------------------------------------------------------------------
  
    !--- * RECONSTITUTE THE REAL NUMBER VC FROM THE INTEGER EXPONENT IX AND
    !--- * MANTISSA IAAA BY FIRST WRITING IX AND IAAA INTO STRING AS CHARACTER 
    !--- * DATA. THE NUMBER IS THEN READ BACK INTO VC IN E-FORMAT. 
  
    do l = 1, nlev
      if (ibuf4(l) .lt. 0) then 
        ix = ibuf4(l) / 1000
        iaaa = 1000*ix - ibuf4(l) 
        write (string,'(i3,".d",i3.2)') iaaa, ix-2
        read  (string,'(d8.0)') vc(l) 
      else if (ibuf4(l) .ge. 99101 .and. ibuf4(l) .le. 99999) then
        !--- This is non-standard but will decode data that was written
        !--- to use a higher precision for levels between 10 and 100 HPa
        !--- This only affects coded levels from 99101 to 99999 which
        !--- are unlikely to appear in normal data. Therefore it should
        !--- be relatively safe to use for all cases. ---USER CAVE---
        iaaa  = (ibuf4(l)-99000)
        vc(l) = real(iaaa,kind=8)/10.0_8
      else
        vc(l) = float(ibuf4(l)) 
      endif
    enddo
  end subroutine lvdcode_8

  SUBROUTINE BASCAL_8 (SGB,SHB,SG,SH,NK,LAY)
    !=====================================================================
    ! 8 byte version of bascal
    !
    ! Define model base layers
    !=====================================================================

      IMPLICIT REAL*8 (A-H,O-Z), INTEGER (I-N)
      REAL*8 SGB(NK), SHB(NK) 
      REAL*8  SG(NK),  SH(NK) 
      !-------------------------------------------------------------------- 

      IF(LAY.EQ.0) THEN 
         SGB(NK)=1.D0 
         SHB(NK)=1.D0 
         DO K=NK-1,1,-1 
            SGB(K) = SQRT(SG(K)*SG(K+1))
            SHB(K) = SH(K+1)**2/SHB(K+1)
         enddo

      ELSEIF(LAY.EQ.1) THEN 
         DO K=1,NK-1
            SGB(K)=0.5D0*(SG(K)+SG(K+1))
            SHB(K)=0.5D0*(SH(K)+SH(K+1))
         enddo
         SGB(NK)=1.0D0
         SHB(NK)=1.0D0

      ELSEIF(LAY.EQ.2) THEN 
         DO K=1,NK-1
            SGB(K)=SQRT(SG(K)*SG(K+1))
            SHB(K)=SQRT(SH(K)*SH(K+1))
         enddo
         SGB(NK)=1.0D0
         SHB(NK)=1.0D0

      ELSEIF(LAY.EQ.3) THEN 
         SGB(NK)=1.0D0
         SHB(NK)=1.0D0
         DO K=NK-1,1,-1 
            SGB(K)=2.D0*SG(K+1)-SGB(K+1)
            SHB(K)=2.D0*SH(K+1)-SHB(K+1)
         enddo

      ELSEIF(LAY.EQ.4) THEN 
         SGB(NK)=1.0D0
         SHB(NK)=1.0D0
         DO K=NK-1,1,-1 
            SGB(K)=SG(K+1)**2/SGB(K+1)
            SHB(K)=SH(K+1)**2/SHB(K+1)
         enddo

      ELSE
         CALL XIT('BASCAL_8',-1) 
      ENDIF 

  END SUBROUTINE BASCAL_8

  SUBROUTINE COORDAB_8 (A,B,NK,ETA,ICOORD,PTOIT) 
    !=====================================================================
    ! 8 byte version of coordab
    !
    ! Define model level formula terms A and B used in the formula
    !   p(i,j,k) = A(k) + B(k)*ps(i,j)
    !=====================================================================

      IMPLICIT REAL*8 (A-H,O-Z), INTEGER (I-N)
      REAL*8   A(NK), B(NK)
      REAL*8 ETA(NK)

      PARAMETER(P0=101320.D0) 
      !---------------------------------------------------------------------
      ETOIT=PTOIT/P0

      !--- * SIGMA * 

      IF(ICOORD.EQ.NC4TO8(" SIG") ) THEN
        ETOIT=0.D0
        DO K=1,NK
          B(K)=ETA(K)
          A(K)=0.D0
        enddo

      !--- * NON-HYBRID * 

      ELSEIF(ICOORD.EQ.NC4TO8("ET10")) THEN
        DO K=1,NK
          B(K)=(ETA(K)-ETOIT)/(1.D0-ETOIT)
          A(K)=P0*(ETA(K)-B(K))
        enddo

      !--- * HYBRID (ETA) *

      ELSEIF(ICOORD.EQ.NC4TO8(" ETA")) THEN
        DO K=1,NK
          B(K)=((ETA(K)-ETOIT)/(1.D0-ETOIT))**2 
          A(K)=P0*(ETA(K)-B(K))
        enddo

      !--- * HALF-HYBRID (ET15) *

      ELSEIF(ICOORD.EQ.NC4TO8("ET15")) THEN
        DO K=1,NK
          B(K)=((ETA(K)-ETOIT)/(1.D0-ETOIT))**1.5D0 
          A(K)=P0*(ETA(K)-B(K))
        enddo

      !--- * "0.6" HYBRID (ET16) *

      ELSEIF(ICOORD.EQ.NC4TO8("ET16")) THEN
         DO K=1,NK
            B(K)=((ETA(K)-ETOIT)/(1.D0-ETOIT))**1.6D0 
            A(K)=P0*(ETA(K)-B(K))
         enddo

      ELSE
         CALL XIT('COORDAB_8',-1) 
      ENDIF 

  END SUBROUTINE COORDAB_8

  subroutine get_ocn_grid_size(nlon, nlat)
    !=====================================================================
    ! Return the number of lons and lats in the ocean as determined from
    ! an ocean data description file
    !=====================================================================

    !--- crec_data defines lon_ocn and lonh_ocn
    use crec_data

    use nccrip_params, only : remove_cyclic_lon
    use nccrip_params, only : ocn_vel_grid

    implicit none

    !--- Output
    integer, intent(out) :: nlon, nlat

    !--- Initialize a default return value
    nlon=0
    nlat=0

    !--- Ensure that all the nessecary ocean coordinate data is present
    if ( .not.associated(lon_ocn) .or. .not.associated(lonh_ocn) ) then
      write(6,*)"ocn_coords: Ocean lon is not defined."
      !--- Do not abort but issue a warning
      write(6,'(a)')'** WW **  get_ocn_grid_size: No data description available.'
      return
    endif
    if ( .not.associated(lon_ocn%ibuf) .or. .not.associated(lonh_ocn%ibuf) ) then
      write(6,*)"ocn_coords: lon_ocn%ibuf is not defined."
      !--- Do not abort but issue a warning
      write(6,'(a)')'** WW **  get_ocn_grid_size: No data description available.'
      return
    endif

    !--- Define ocean horizontal grid size according to the data desciption
    if ( ocn_vel_grid ) then
      nlon = lonh_ocn%ibuf(5)
      nlat = lonh_ocn%ibuf(6)
    else
      nlon = lon_ocn%ibuf(5)
      nlat = lon_ocn%ibuf(6)
    endif
    if (remove_cyclic_lon) nlon = nlon - 1

  end subroutine get_ocn_grid_size
  !***********************************************************************

  subroutine ocn_coords(lon, lat, lon_bnds, lat_bnds, nlon, nlat)
    !=====================================================================
    ! Define longitude and latitude for ocean data using info that
    ! is read from an ocean data description file.
    !=====================================================================

    !--- crec_data defines the crec_t records for lon_ocn, lonh_on, lat_ocn, lath_on
    use crec_data

    use nccrip_params, only : verbose
    use nccrip_params, only : remove_cyclic_lon
    use nccrip_params, only : ocn_vel_grid

    implicit none

    !--- Input/Output
    real(kind=8), intent(out), dimension(:) :: lon, lat
    real(kind=8), intent(out), dimension(:) :: lon_bnds, lat_bnds
    integer, intent(in) :: nlon, nlat

    !--- local
    integer :: nxdim, nx, ny

    !--- Space for coordinates read from the data description file
    real, allocatable :: dd_xy(:,:), dd_xyh(:,:)

    !-----------------------------------------------------------------------
    !-----------------------------------------------------------------------

    !--- Ensure that all the nessecary ocean coordinate data is present
    if ( .not.associated(lon_ocn) .or. .not.associated(lonh_ocn) ) then
      write(6,*)"ocn_coords: Ocean lon is not defined."
      call abort
    endif
    if ( .not.associated(lon_ocn%ibuf) .or. .not.associated(lonh_ocn%ibuf) ) then
      write(6,*)"ocn_coords: lon_ocn%ibuf is not defined."
      call abort
    endif
    if ( .not.associated(lon_ocn%data) .or. .not.associated(lonh_ocn%data) ) then
      write(6,*)"ocn_coords: lon_ocn%data is not defined."
      call abort
    endif

    if ( .not.associated(lat_ocn) .or. .not.associated(lath_ocn) ) then
      write(6,*)"ocn_coords: Ocean lat is not defined."
      call abort
    endif
    if ( .not.associated(lat_ocn%ibuf) .or. .not.associated(lath_ocn%ibuf) ) then
      write(6,*)"ocn_coords: lat_ocn%ibuf is not defined."
      call abort
    endif
    if ( .not.associated(lat_ocn%data) .or. .not.associated(lath_ocn%data) ) then
      write(6,*)"ocn_coords: lat_ocn%data is not defined."
      call abort
    endif

    !--- Define ocean grid size
    nx = lon_ocn%ibuf(5)
    ny = lon_ocn%ibuf(6)
    if (remove_cyclic_lon) nx=nx-1

    !--- Ensure that corresponding input arrays have the correct size
    if ( nx.ne.nlon .or. ny.ne.nlat ) then
      write(6,*)'ocn_coords: Horizontal grid size mismatch.'
      write(6,*)'             input nx,ny: ',nlon,nlat
      write(6,*)'  data description nx,ny: ',nx,ny
      call abort
    endif

    if (size(lon_bnds) .lt. nx+1) then
      write(6,*)'ocn_coords: Dimension size of lon_bnds must be at least ',nx+1
      call abort
    endif
    if (size(lat_bnds) .lt. ny+1) then
      write(6,*)'ocn_coords: Dimension size of lat_bnds must be at least ',ny+1
      call abort
    endif

    !--- Allocate space for coordinates read from the data description file
    !--- Dimension the 2d arrays as (ibuf5,ibuf6) so that no index
    !--- manipulation is required to get (ix,iy) values.
    !--- nxdim is set to the ibuf(5) value so that the correct dimension
    !--- is used whether or not the cyclic lon is included in the output
    nxdim = lon_ocn%ibuf(5)
    allocate( dd_xy(nxdim,ny), dd_xyh(nxdim,ny) )

    !--- Latitude

    dd_xy  = reshape( lat_ocn%data,  (/nxdim,ny/) )
    dd_xyh = reshape( lath_ocn%data, (/nxdim,ny/) )

    if (ocn_vel_grid) then
      !--- Return lat for velocity grid
      lat(1:ny) = dble(dd_xyh(1,1:ny))
      lat_bnds(1:ny) = dble(dd_xy(1,1:ny))
      lat_bnds(ny+1) = 90.d0
    else
      !--- Return lat for tracer grid
      lat(1:ny) = dble(dd_xy(1,1:ny))
      lat_bnds(1) = -90.d0
      lat_bnds(2:ny+1) = dble(dd_xyh(1,1:ny))
    endif

    !--- Longitude

    if (ocn_vel_grid) then
      !--- Return lon for velocity grid
      lon(1:nx) = lonh_ocn%data(1:nx)
      lon_bnds(1:nx) = lon_ocn%data(1:nx)
      lon_bnds(nx+1) = lon_bnds(nx) + (lon_bnds(nx) - lon_bnds(nx-1))
    else
      !--- Return lon for tracer grid
      lon(1:nx) = lon_ocn%data(1:nx)
      lon_bnds(1) = lonh_ocn%data(nx) - 360.d0
      lon_bnds(2:nx+1) = lonh_ocn%data(1:nx)
    endif

    !--- Clean up temporary memory used
    deallocate( dd_xy, dd_xyh )

  end subroutine ocn_coords

  subroutine ocn_beta(iuodd, nx, ny, nz, beta3d)
    !***********************************************************************
    ! Read an ocean data description file then calculate and return a
    ! 3d version of the ocean land mask in beta3d.
    ! beta3d is 0 for land, 1 for ocean, 0 < beta3d < 1 for bottom shaved cell
    !
    ! Modified from the program grido.
    ! Larry Solheim ...July, 2010
    !
    ! COMPUTE BETA, DA, DX, DY AND DZ FOR FULL INDEX GRID CELL (TRACER CELL)
    
    !  iuodd is a unit attached to the GRID INFORMATION FILE CONTAINING:
    !
    !  DSRC = DATA SOURCE  (CURRENTLY MODEL TYPE OGCM1,2,3)
    !  GTYP = GRID TYPE (CURRENTLY ONLY LL)
    !  RADO = RADIUS OF THE EARTH (DEPENDS ON MODEL)
    !  LAT  = LATITUDE OF FULL INDEX (J) POINTS (CURRENTLY T, S, UI)
    !  LATH = LATITUDE OF HALF INDEX (J+1/2) POINTS (CURRENTLY U, V, VI)
    !  LON  = LONGITUDE OF FULL INDEX (I) POINTS (CURRENTLY T, S, VI)
    !  LONH = LONGITUDE OF HALF INDEX (I+1/2) POINTS (U, V, UI)
    !  Z    = DEPTH OF FULL LEVEL (K) POINTS (CURRENTLY T,S,U,V,UI,VI)
    !  ZH   = DEPTH OF HELP LEVEL (K+1/2) POINTS (CURRENTLY  W)
    !  ZBOT = DEPTH OF BOTTOM OF OCEAN
    !  BASN = BASIN NUMBER ASSIGNED TO EACH OCEAN GRID
    !
    ! OUTPUT
    !
    !  BETA = BETA (0 FOR LAND, 1 FOR OCEAN, FRACTION FOR BOTTOM SHAVED CELL)
    !  DA   = AREA OF FULL INDEX (J) GRID CELL, 2-D
    !  DX   = EAST-WEST EXTENT OF FULL INDEX (J) GRID CELL, 2-D
    !  DY   = NORTH-SOUTH EXTENT OF FULL INDEX (J) GRID CELL, 2-D
    !  DZ   = VERTICAL EXTENT OF FULL INDEX (J) GRID CELL, 3-D
    !***********************************************************************

    !--- iocom defines maxx, ibuf(8), idat(2*maxx) and wrk(maxx)
    use iocom

    implicit none

    !--- Input/Output
    integer :: iuodd  !--- unit number of ocean data descripton file
    integer :: nx, ny, nz   !--- Input array dimensions
    real, intent(out), dimension(nx,ny,nz) :: beta3d

    !      Do not return da,dx,dy,dz because these will be different depending
    !      on whether 32 or 64 bit words are used. If these quantities are
    !      require in the future then this subroutine should be modified
    !      to always use 64 bit reals in the calculations below.
    !      Note that beta, being only 0 or 1, is not constrained this way.
    !-TODO-real, intent(out), dimension(nx,ny)    :: da_o, dx_o, dy_o
    !-TODO-real, intent(out), dimension(nz)       :: dz_o

    !--- Local
    integer, parameter :: im=771,jm=386,ijm=im*jm,km=200
    real, allocatable :: beta2d(:,:)

    logical :: ok,spec

    integer :: nlon,nlat,nlev,k,ij,ilon,ilat
    integer :: nc4to8
    real :: radius, zhm, zhp

    REAL LAT(IJM), LATH(IJM), Z(KM), ZH(KM), ZB(IJM)
    REAL BETA(IJM), DA(IJM), DX(IJM), DY(IJM), DZ(IJM)
    REAL LON(IJM), LONH(IJM), BASN(IJM), DZ3D(IJM)
    INTEGER IBASIN(IJM)
    CHARACTER*8 DSOURCE,GTYPE

!---------------------------------------------------------------------
!
!     * read the ocean data description file
!
!xxx      rewind iuodd
!xxx      call readogi(iuodd,im,jm,ijm,km,ibuf,maxx,dsource,gtype,radius, &
!xxx                  lat,lath,lon,lonh,z,zh,zb,basn,ibasin,nlon,nlat,nlev)

    write(6,6001) dsource, nlon, nlat, nlev
    call flush(6)
 6001 format(' Ocean data source: ',a8,'  nlon: ',i5,'  nlat: ',i5, &
            '  nlev: ',i5)

    !--- Check on dimension sizes
    if ( nlon.ne.nx .or. nlat.ne.ny ) then
      write(6,*)'ocn_beta: Horizontal grid size mismatch.'
      write(6,*)'             input nx,ny: ', nx,ny
      write(6,*)'  data description nx,ny: ',nlon,nlat
      call xit("OCN_BETA",-1)
    endif
    if ( nlev.ne.nz ) then
      write(6,*)'ocn_beta: Vertical grid size mismatch.'
      write(6,*)'             input nz: ',nz
      write(6,*)'  data description nz: ',nlev
      call xit("OCN_BETA",-2)
    endif

    !--- calculate grid geometry

    !--- GRIDINF parameter list
    !---  input: RADIUS, NLON, NLAT
    !---  input: LAT(nlon,nlat), LATH(nlon,nlat), LONH(nlon,nlat)
    !--- output: DA(nlon,nlat), DX(nlon,nlat), DY(nlon,nlat)

    call gridinf(radius,nlon,nlat,lat,lath,lonh,da,dx,dy)

    !--- Calculate DZ
    !--- In the program GRIDO this quantity is written to a file as a
    !--- 3D variable (nlon,nlat,nlev) but is constant at each vertical level
    dz(1)=zh(1)  !--- zh(:)*10 is depth in meters
    do k = 2,nlev
       dz(k) = zh(k) - zh(k-1)
    enddo

    !-TODO-!--- Assign versions of DA,DX,DY,DZ to be returned
    !-TODO-do ilat=1,nlat
    !-TODO-  do ilon=1,nlon
    !-TODO-    ij = ilon + nlon*(ilat-1)
    !-TODO-    da_o(ilon,ilat) = da(ij)
    !-TODO-    dx_o(ilon,ilat) = dx(ij)
    !-TODO-    dy_o(ilon,ilat) = dy(ij)
    !-TODO-  enddo
    !-TODO-enddo
    !-TODO-dz_o(1:nlev) = dz(1:nlev)

    allocate( beta2d(nlon,nlat) )

    !--- Determine values for the 3d ocean beta
    zhm = 0.0e0
    do k = 1,nlev
      zhp = zh(k)
      if(zhp.eq.zhm) then
         write(6,'(a,e12.5,a,e12.5)')'Previous level: ' &
             ,zhm,' equals current level: ',zhp
         call xit('OCN_BETA',-1)
      endif

      call betainf(nlon,nlat,zhp,zhm,zb,beta2d)

      !--- BETAINF returns beta2d which is 0 for land, 1 for ocean
      !--- and 0 < beta < 1 for shaved bottom cells
      !---
      !---    -------------------- ZH(K-1)=ZHM
      !---
      !---    ____________________ ZB(I,J) -> BOTTOM DEPTH
      !---    ////////////////////
      !---   ////////////////////
      !---    -------------------- ZH(K)=ZHP

      beta3d(1:nlon,1:nlat,k) = beta2d(1:nlon,1:nlat)
      zhm = zhp
    enddo

    deallocate( beta2d )
  end subroutine ocn_beta

  subroutine ocn_betau(beta,betau,imc,jmc)

    implicit none

    real :: beta(*), betau(*)
    integer :: imc,jmc,imcm1,jmcm1,ij,i,j,j1,jm1 

    !       WGL July 14, 2010
    !       B2BUV takes 1D version of OGCM beta mask (1=ocean,0=land)
    !       and returns the beta mask for the UV grid.


    !   Figure 1: Assumed below is that FORTRAN variable BETA(IJ) =  B(IJ)
    !             and output BETAU(IJ) = BUV(IJ) in this figure, where
    !             IJ = I+(J-1)*IMC
                                                                      
    !              |              |              |              | 
    !          ----+--------------+--------------+--------------+-----------
    !              |              |              |              | 
    !              |              |              |              | 
    !              |              |              |              | 
    !              |              |              |              | 
    !              |              |              |              | 
    !              |              |              |              | 
    !              |                                            | 
    !          ----+--------  BUV(IJ-1) ----  BUV(IJ)  ---------+-----------
    !              |                                            | 
    !              |              |              |              | 
    !              |              |              |              | 
    !              |              |    B(IJ)     |   B(IJ+1)    | 
    !              |              |              |              | 
    !              |              |              |              | 
    !              |                                            | 
    !          ----+-------  BUV(IJ-IMC-1)   BUV(IJ-IMC)   -----+-----------
    !              |                                            | 
    !              |              |              |              | 
    !              |              |              |              | 
    !              |              |  B(IJ-IMC)   | B(IJ-IMC+1)  | 
    !              |              |              |              | 
    !              |              |              |              | 
    !              |              |              |              | 
    !          ----+--------------+--------------+--------------+-----------

    imcm1 = imc - 1
    jmcm1 = jmc - 1

    !--- first do all latitudes except for the north pole

    do ij = 1,imc*jmc
       betau(ij) = 2
    enddo

    do j = 1, jmcm1
       jm1 = j - 1
       do i = 1, imcm1
          ij = jm1*imc + i
          betau(ij) = beta(ij)*beta(ij+1)*beta(ij+imc)*beta(ij+imc+1)
       enddo
       betau(jm1*imc+imc) = betau(jm1*imc+1)
    enddo

    !--- ensure all north pole points are considered ocean
    do i = 1,imc
       betau(jmcm1*imc+i) = 1.0
    enddo

  end subroutine ocn_betau

end module ccc_subs

