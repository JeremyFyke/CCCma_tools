subroutine proc_file(iu, infile)
  !----------------------------------------------------------------
  ! Read a single file and get information about variables
  ! Write records to output netcdf files once enough info
  ! has been gathered for each variable.
  ! A single variable is written to each output netcdf file.
  !----------------------------------------------------------------

  !--- crec_data defines types and subroutines and assoicated crec data
  use crec_data
  use crec_subs

  !--- iocom defines maxx, ibuf(8), idat(2*maxx) and wrk(maxx)
  use iocom

  use nccrip_params, only : verbose, data_in_mem
  use nccrip_params, only : include_name, n_include_name
  use nccrip_params, only : include_label, n_include_label
  use nccrip_params, only : exclude_name, n_exclude_name
  use nccrip_params, only : exclude_label, n_exclude_label
  use nccrip_params, only : start_time, stop_time
  use nccrip_params, only : file_prefix, file_suffix
  use nccrip_params, only : keep_tmp_files
  use nccrip_params, only : with_ensemble, n_ensemble
  use nccrip_params, only : psfile, require_lnsp
  use nccrip_params, only : write_ccout, convert_sp2gg
  use nccrip_params, only : var_match_label

  use time_subs, only : set_time, time_t
  use ccc_io,    only : newunit
  use ccc_subs,  only : def_modpar
  use nc_subs,   only : get_nc_vname
  use nc_subs,   only : define_var
  use nc_subs,   only : flush_var
  use file_subs, only : file_in_t
  use strings,   only : tolower
  use derived_vars, only : required_by_vdef

  implicit none

  !--- iu is the unit number attached to an input CCCma binary file
  integer :: iu
  type (file_in_t) :: infile

  !--- local
  logical :: ok, match_found, define_this_var, is3d, flush_now
  character(len=   4) :: kind, name
  character(len=  64) :: curr_label
  character(len=1024) :: strng, strng2, strng3
  logical, save :: have_parm = .false.
  logical, save :: psfile_read = .false.


  real(kind=8) :: time(1)
  real(kind=8) :: time_bnds(2,1)

  real, allocatable :: wrka(:)

  integer :: idx1, idx2, curr_vid, ios
  integer, allocatable :: iwrk(:)
  integer :: nx, ny, nz
  integer :: fid, vid
  integer :: nens, ens(50)

  !--- This will be the maximum number of levels
  !--- that can be assigned to a single variable
  integer :: nlev_max = 200

  !--- curr_rec is used in the call to crec_append
  type (crec_t), pointer :: curr_rec, current

  !--- this_time is used in the call to set_time
  type(time_t), pointer :: this_time

  !--- ib2fmt is (possibly) used in the call to set_time
  character(len=10) :: ib2fmt

  !----------------------------------------------------------------

  !--- Initialize
  curr_label = " "
  curr_rec => null()

  !--- Loop over records in the file to extract information about
  !--- variables therein and write to output files when ready

  ok = .true.
  READ_FILE: do while( ok )
    !--- Read the next field from the CCCma data file
    call getfld2(iu,wrk,-1,-1,-1,-1,ibuf,maxx,ok)
    if (.not.ok) exit

    if (verbose.gt.10) then
      write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') &
        '************************* top of READ_FILE loop ',ibuf(1:8)
      call flush(6)
    endif

    !--- Get KIND and NAME as char from the integer label
    kind = transfer(ibuf(1),kind)
    name = transfer(ibuf(3),name)

    if ( kind .eq. "LABL" ) then
      !--- Set curr_label to the value of the most recent LABL read
      curr_label=" "
      curr_label = transfer(idat(1:16), curr_label)
      if (verbose.gt.10) then
        write(6,'(3a)')"LABL: -->",curr_label,"<--"
      endif
      !--- LABL records are not written to output files
      !--- However, the label may be added as a piece of meta data
      cycle READ_FILE
    endif

    if ( kind .eq. "CHAR" ) then
      if ( name .eq. "PARM" ) then
        !--- Use info in this PARM record to set model parameters
        !--- Only the first instance of a variable found in any PARM record
        !--- will be used, all other instances are ignored by def_modpar
        call def_modpar()
        have_parm = .true.
      endif
      !--- CHAR records are not normally written to output files
      cycle READ_FILE
    endif

    if ( .not. psfile_read .and. len_trim(psfile).gt.0 ) then
      !--- If a psfile name was supplied then read it here
      if ( have_parm .or. (kind.ne."LABL" .and. kind.ne."CHAR")) then
        !--- If possible, delay the reading of the psfile until after a PARM
        !--- record has been encountered. This will allow read_psfile to use
        !--- parameters that may be set from the PARM record as well as any
        !--- that are set on the command line.
        !--- Normally psfile should be provided as "fname:ib2fmt" (ie a colon
        !--- separated pair of strings) so that the program will be able to
        !--- correctly determine times associated with the surface pressure
        !--- If only the file name is provided then the program will attempt
        !--- to guess the ib2fmt. This may or may not work as desired.
        call read_psfile(psfile)
        psfile_read = .true.
      endif
    endif

    !--- Include records by LABL
    if (n_include_label.gt.0) then
      !--- Include any labels found in include_label
      match_found = .false.
      do idx1=1,n_include_label
        if ( trim(adjustl(curr_label)) .eq. &
             trim(adjustl(include_label(idx1))) ) then
          match_found = .true.
          exit
        endif
      enddo
      !--- If this label is not in the list then ignore the record
      if ( .not.match_found ) cycle READ_FILE
    endif

    !--- Exclude records by LABL
    if (n_exclude_label.gt.0) then
      !--- Exclude any labels found in exclude_label
      do idx1=1,n_exclude_label
        if ( trim(adjustl(curr_label)) .eq. &
             trim(adjustl(exclude_label(idx1))) ) then
          cycle READ_FILE
        endif
      enddo
    endif

    !--- Include records by NAME
    if (n_include_name.gt.0) then
      !--- Include any names found in include_name
      match_found = .false.
      do idx1=1,n_include_name
        if ( trim(adjustl(name)) .eq. &
             trim(adjustl(include_name(idx1))) ) then
          match_found = .true.
          exit
        endif
      enddo
      if ( require_lnsp .and. (trim(adjustl(name)).eq."LNSP" .or. &
                               trim(adjustl(name)).eq."PSA") ) then
        !--- Always process "LNSP" and " PSA" records to ensure
        !--- surface pressure is present when required
        match_found = .true.
      endif
      !--- If this variable name is not in the list then ignore the record
      if ( .not.match_found ) cycle READ_FILE
    endif

    !--- Exclude records by NAME
    if (n_exclude_name.gt.0) then
      !--- Exclude any names found in exclude_name
      do idx1=1,n_exclude_name
        if ( trim(adjustl(name)) .eq. &
             trim(adjustl(exclude_name(idx1))) ) then
          cycle READ_FILE
        endif
      enddo
    endif

    !--- Ignore records outside the range start_time <= ibuf(2) <= stop_time
    if ( (start_time.gt.0 .and. ibuf(2).lt.start_time) .or. &
         (stop_time.gt.0  .and. ibuf(2).gt.stop_time) ) then
      cycle READ_FILE
    endif

    if ( convert_sp2gg .and. kind .eq. "SPEC" ) then
      !--- Convert any spectral field to a gaussian grid

      if ( allocated(wrka) ) deallocate( wrka )
      allocate( wrka( size(wrk) ) )
      call sp2gg(wrka,wrk,ibuf,0)
      wrk(1:ibuf(5)*ibuf(6)) = wrka(1:ibuf(5)*ibuf(6))
      deallocate( wrka )

      !--- sp2gg will modify ibuf values appropriately for the output GRID record
      !--- Also redefine kind to indicate a GRID record
      kind = "GRID"
    endif

    !--- Determine if this variable is new or has been seen before
    !--- and assign the appropriate index to curr_vid
    if (nvar.eq.0) then
      !--- This is the first variable found in any input file
      nvar = 1
      curr_vid = 1
      match_found = .false.
      if (verbose.gt.10) write(6,*)'NEW variable. index = ',curr_vid
    else
      !--- Check for a match with a variable that has already been seen
      match_found = .false.
      do idx1 = 1,nvar
        if ( interp_to_plevs( var_list(idx1) ) ) then
          !--- If this variable is to be interpolated to pressure levels
          !--- then do not attempt a match against "kind"
          !--- When interpolating to pressure levels with nosp2gg in force
          !--- the fields will be converted from SPEC to GRID, if required.
          !--- This will cause a false negative match on subsequent records
          !--- for the same variable since the previous kind will be GRID
          !--- but the current kind will be SPEC
          if (var_match_label) then
            match_found = match_var(var_list(idx1), name=name, &
                                    label=curr_label, ftype=infile%ftype)
          else
            match_found = match_var(var_list(idx1), name=name, &
                                    ftype=infile%ftype)
          endif
        else
          if (var_match_label) then
            match_found = match_var(var_list(idx1), kind=kind, name=name, &
                                      label=curr_label, ftype=infile%ftype)
          else
            match_found = match_var(var_list(idx1), kind=kind, name=name, &
                                      ftype=infile%ftype)
          endif
        endif
        if ( match_found ) then
          curr_vid = idx1
          if (verbose.gt.10) write(6,*)'OLD variable. index = ',curr_vid
          exit
        endif
      enddo
      if ( .not.match_found ) then
        !--- This variable has not yet been seen, add a new entry to var_list
        nvar = nvar+1
        if (nvar.gt.nvar_max) then
          write(6,'(a,i5,a)') &
            'proc_file: Maximum number of variables (',nvar_max,') exceeded.'
          call abort
        endif
        curr_vid = nvar
        if (verbose.gt.10) write(6,*)'NEW variable. index = ',curr_vid
      endif
    endif

    if ( .not. match_found ) then
      !--- This variable has not been seen before
      !--- initialize variable specific parameters

      !--- Assign a string that will be used to identify this variable
      !--- in certain circumstances (e.g. for derived variables)
      var_list(curr_vid)%id = " "
      var_list(curr_vid)%id = kind(1:4)//'|'//name(1:4)//'|'//trim(adjustl(curr_label))

      !--- Determine if this variable is one that is required by a variable definition
      var_list(curr_vid)%req_by_vdef = required_by_vdef(name)

      !--- Set a flag to inidcate that this variable should (or should not) be written
      !--- to a CCCma binary tmp file prior to being written to the output netcdf file
      var_list(curr_vid)%data_in_mem = data_in_mem
      if ( var_list(curr_vid)%req_by_vdef ) then
        !--- This variable should be buffered to a tmp file which will then
        !--- be read after all other variables have been processed
        var_list(curr_vid)%data_in_mem = .false.
      endif

      !--- Identify the variable specific input file type, if possible
      var_list(curr_vid)%ftype = trim(adjustl(infile%ftype))

      !--- Set a variable specific ibuf2 format
      var_list(curr_vid)%ib2_fmt = set_ib2_fmt(ibuf)

      !--- Set variable specific ib4_in values
      var_list(curr_vid)%ib4_in = set_ib4_in(kind, name, var_list(curr_vid)%ftype, curr_label)

      !--- Set variable specific ib4_out values
      var_list(curr_vid)%ib4_out = set_ib4_out( var_list(curr_vid)%ib4_in )

      !--- Define the default output file name (without the ".nc" suffix)
      strng = base_name(name, ftype=trim(infile%ftype), label=trim(curr_label), &
                        file_name=trim(infile%name))

      if (verbose.gt.10) then
        write(6,'(4a)')'proc_file: name = ',trim(name),'  fname = ',trim(strng)
        write(6,'(a,3x,a4,1x,i10,1x,a4,1x,5i8)')'proc_file: ibuf=',ibuf(1:8)
      endif

      !--- Add the ".nc" suffix to the output file name
      idx1 = len_trim(strng)
      strng(idx1+1:idx1+3) = ".nc"
      var_list(curr_vid)%file = trim(strng)

      !--- Verify that no duplicate output file names exist
      do idx1=1, nvar
        if ( idx1 .eq. curr_vid ) cycle
        if ( trim(adjustl( var_list(idx1)%file )) .eq. &
             trim(adjustl( var_list(curr_vid)%file )) ) then
          !--- This is a duplicate output file name
          write(6,'(3a)')"Encountered duplicate output file name --> ", &
                          trim(var_list(idx1)%file)," <-- "
          do idx2=1,nvar
            write(6,'(a,i3,a,$)')' file ',idx2,' --- '
            if ( associated(var_list(idx2)%rec) ) then
              write(6,'(a,3x,a4,1x,i10,1x,a4,1x,5i8)') &
                trim(var_list(idx2)%file), var_list(idx2)%rec%ibuf(1:8)
            else
              write(6,'(a)')trim(var_list(idx2)%file)
            endif
          enddo
          call abort
        endif
      enddo

      !--- Define a temporary file name that has almost the same name as the
      !--- output netcdf file, except the trailing ".nc" is replaced with "_1_"
      strng = " "
      strng = trim(adjustl( var_list(curr_vid)%file ))
      idx1 = len_trim(strng)
      strng(idx1-2:idx1) = "_1_"
      var_list(curr_vid)%ftmp = trim(strng)

      !--- Define an alternate temporary file name that has almost the same name as
      !--- the output netcdf file, except the trailing ".nc" is replaced with "_2_"
      strng = " "
      strng = trim(adjustl( var_list(curr_vid)%file ))
      idx1 = len_trim(strng)
      strng(idx1-2:idx1) = "_2_"
      var_list(curr_vid)%alt_ftmp = trim(strng)

      !--- Define a ccout file name that has almost the same name as the
      !--- output netcdf file, except the trailing ".nc" is replaced with "_ts"
      strng = " "
      strng = trim(adjustl( var_list(curr_vid)%file ))
      idx1 = len_trim(strng)
      strng(idx1-2:idx1) = "_ts"
      var_list(curr_vid)%ccout = trim(strng)

      if (verbose.gt.10) then
        write(6,'(2a)')" Using output file name: ",trim(var_list(curr_vid)%file)
        write(6,'(2a)')"    temporary file name: ",trim(var_list(curr_vid)%ftmp)
        write(6,'(2a)')"alt temporary file name: ",trim(var_list(curr_vid)%alt_ftmp)
        write(6,'(2a)')"        ccout file name: ",trim(var_list(curr_vid)%ccout)
      endif

      if (verbose.gt.10) then
        call print_cvar_t( var_list(curr_vid) )
      endif
    endif

    !--- Count the number of levels in the current variable and set define_this_var true
    !--- on the first READ_FILE loop iteration that the total number of levels is known
    define_this_var = .false.
    if ( .not.match_found ) then
      !--- This variable has not yet been seen
      var_list(curr_vid)%nlev = 1
      !--- Allocate enough space in lev to hold all anticipated levels
      if ( associated( var_list(curr_vid)%lev )) then
        deallocate( var_list(curr_vid)%lev )
        nullify(    var_list(curr_vid)%lev )
      endif
      allocate( var_list(curr_vid)%lev(nlev_max) )
      var_list(curr_vid)%lev(1) = ibuf(4)
    else
      !--- This variable has been seen before
      if ( .not.var_list(curr_vid)%know_levs ) then
        !--- We don't yet know the total number of levels
        if ( var_list(curr_vid)%lev(1) .eq. ibuf(4) ) then
          !--- The levels have begun to repeat
          var_list(curr_vid)%know_levs = .true.
          define_this_var = .true.
        else
          !--- Increment the level count for this variable
          var_list(curr_vid)%nlev = var_list(curr_vid)%nlev + 1
          !--- Assign the current level value to the lev array
          var_list(curr_vid)%lev( var_list(curr_vid)%nlev ) = ibuf(4)
        endif
      endif
    endif

    !--- Once all levels are known, reallocate the lev array, if required
    if ( var_list(curr_vid)%know_levs ) then
      !--- All levels for this variable are known
      if ( size(var_list(curr_vid)%lev) .ne. var_list(curr_vid)%nlev ) then
        !--- Reallocate the space used by lev to be exactly what is required
        !--- to hold the nlev known levels
        allocate ( iwrk(var_list(curr_vid)%nlev) )
        iwrk(1:var_list(curr_vid)%nlev) = var_list(curr_vid)%lev(1:var_list(curr_vid)%nlev)
        deallocate( var_list(curr_vid)%lev )
        nullify(    var_list(curr_vid)%lev )
        allocate( var_list(curr_vid)%lev(1:var_list(curr_vid)%nlev) )
        var_list(curr_vid)%lev(1:var_list(curr_vid)%nlev) = iwrk(1:var_list(curr_vid)%nlev)
        deallocate( iwrk)
      endif
    endif

    if (verbose.gt.10) then
      call print_cvar_t( var_list(curr_vid) )
    endif

    if (.false.) then
      !--- Assume that a variable may be defined as soon as the ibuf3 value
      !--- changes from one record to the next
      if ( associated(curr_rec) ) then
        !--- This is not the first record read, so we can compare ibuf3 values
        if (name .ne. curr_rec%name) then
          !--- The name has changed between this record and the previous record
          define_this_var = .true.
        endif
      endif
    endif

    if ( with_ensemble ) then
      !--- The input data contains ensemble members
      if (  n_ensemble.le.0 ) then
        !--- We do not know the number of ensemble members at this point, therefore we
        !--- do not want to create the output netcdf file (ie define_this_var = T)
        !--- until all input records have been read from the file.
        !--- This program will determine the number of ensemble members for each variable
        !--- after the READ_FILE loop finishes.
        !--- 
        !--- Note that this implies that no data will be written to any output file until
        !--- all records have been read from the input file. This may cause problems if the
        !--- input file is large (e.g. not enough memory). In this case the "-disk" command
        !--- line option should be used to force the use of temporary files.
        define_this_var = .false.
      else
        !--- We do know the number of ensemble members at this point
        if ( .not.match_found ) then
          !--- This variable has not yet been seen
          !--- Assign ensemble related elements of the current variable
          var_list(curr_vid)%nens = n_ensemble
          var_list(curr_vid)%use_E = .true.
          if ( associated( var_list(curr_vid)%ens ) ) then
            deallocate( var_list(curr_vid)%ens )
            nullify(var_list(curr_vid)%ens )
          endif
          allocate( var_list(curr_vid)%ens(n_ensemble) )
          var_list(curr_vid)%ens(1:n_ensemble) = (/ (idx1,idx1=1,n_ensemble) /)
        endif
      endif
    endif

    !--- Determine the current time from the ibuf2 value
    ib2fmt = trim(var_list(curr_vid)%ib2_fmt)
    if (len_trim(ib2fmt).gt.0) then
      !--- The current variable is assigned a specific ibuf2 format
      call set_time(this_time, ibuf, verbose=0, var_ib2_fmt=trim(ib2fmt))
    else
      call set_time(this_time, ibuf, verbose=0)
    endif
    if ( .not.associated(this_time) ) then
      !--- this_time must always point to a valid time_t record
      write(6,'(a)')'proc_file: Unable to determine the current time.'
      write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)')'RECORD: ',ibuf(1:8)
      call abort
    endif

    !--- Define certain internal records that may be required later
    !--- (e.g. ocean lat/lon/depth/mask, lnsp_grid, lnpsa_grid, etc)
    call define_internal_recs(kind, name, curr_label, time=this_time)

    !--- Append this record to the record list for this variable
    if (var_list(curr_vid)%data_in_mem) then
      !--- Store the data record in memory
      call crec_append(var_list(curr_vid)%rec, curr_rec, &
                  ibuf=ibuf, data=wrk, label=trim(adjustl(curr_label)), time=this_time)
    else
      !--- Do not store the data record in memory
      call crec_append(var_list(curr_vid)%rec, curr_rec, &
                  ibuf=ibuf, label=trim(adjustl(curr_label)), time=this_time)

      !--- Write all records to temporary files
      if ( var_list(curr_vid)%iutmp .lt. 0 ) then
        !--- This file is not been attached to a unit number, attach it
        var_list(curr_vid)%iutmp = newunit(200)
        open( var_list(curr_vid)%iutmp, file=trim(var_list(curr_vid)%ftmp), &
              form='unformatted', iostat=ios)
        if (ios.ne.0) then
          write(6,'(2a)')'Error opening ',trim(var_list(curr_vid)%ftmp)
          call abort
        endif
        !--- Overwrite any existing data in this file
        rewind( var_list(curr_vid)%iutmp )
      endif
      call putfld2(var_list(curr_vid)%iutmp,wrk,ibuf,maxx)

      if ( var_list(curr_vid)%use_alt_rec ) then
        !--- Also write the alternate record to a tmp file
        if ( var_list(curr_vid)%alt_iutmp .lt. 0 ) then
          !--- This file is not been attached to a unit number, attach it
          var_list(curr_vid)%alt_iutmp = newunit(200)
          open( var_list(curr_vid)%alt_iutmp, file=trim(var_list(curr_vid)%alt_ftmp), &
                form='unformatted', iostat=ios)
          if (ios.ne.0) then
            write(6,'(2a)')'Error opening ',trim(var_list(curr_vid)%alt_ftmp)
            call abort
          endif
          !--- Overwrite any existing data in this file
          rewind( var_list(curr_vid)%alt_iutmp )
        endif
        call putfld2(var_list(curr_vid)%alt_iutmp,wrk,ibuf,maxx)
      endif

    endif

    if (verbose.gt.10) call crec_print(curr_rec,1)

    if (define_this_var) then
      if ( var_list(curr_vid)%defined ) then
        !--- This variable is already defined
        write(6,'(a)') &
          'proc_file: *** ERROR *** Attempting to recreate netcdf file for variable'
        call print_cvar_t( var_list(curr_vid) )
        call abort
      else
        !--- Define the X,Y,Z grid and create the output netcdf file for this variable
        call define_var( var_list(curr_vid) )
      endif
    endif

    !--- This is only done when data records are kept in memory, otherwise
    !--- output netcdf files are populated after the READ_FILE loop finishes
    if ( var_list(curr_vid)%data_in_mem .and. var_list(curr_vid)%defined ) then
      !--- This variable has an open netcdf file on disk ready to accept data
      !--- Write each record directly to its netcdf file, then free up the memory
      !--- that was used to hold the data part of the record

      if ( interp_to_plevs( var_list(curr_vid) ) ) then
        !--- This is a 3D field that needs to be interpolated to pressure levels
        !--- Keep levels in memory until a complete set of levels has been read
        !--- from the input file, then interpolate and store the interpolated fields
        !--- in the alt_rec list associated with the current variable
        if ( curr_rec%ibuf(4) .eq. var_list(curr_vid)%lev( var_list(curr_vid)%nlev ) ) then
          !--- This is the last level in the current set of levels
          call interp_var( var_list(curr_vid) )
          flush_now = .true.
        else
          flush_now = .false.
        endif
      else
        flush_now = .true.
      endif

      if ( flush_now ) then
        !--- Dump any new data currently ready to be written
        call flush_var( var_list(curr_vid) )
      endif

    endif

    if (verbose.gt.10) then
      write(6,'(2a)')'************************* end of READ_FILE loop ',name
      call flush(6)
    endif

  enddo READ_FILE

  !--- Loop over all variables and write any remaining records to output
  !--- netcdf files after (possibly) creating the output files
  do curr_vid=1,nvar

    if (with_ensemble .and. n_ensemble.le.0) then
      !--- The user has indicated that input files contain ensemble members but
      !--- has not indicated the number of ensemble members. This is allowed
      !--- as long as all ensemble members are present in a single file.
      !---
      !--- Count the number of ensemble members present for this variable
      !--- and assign ensemble index values to ens(:)
      nens = count_ensemble(var_list(curr_vid), ens)
      if ( verbose.gt.10 ) then
        write(6,'(a,i3,a,50i3)')'proc_file: nens = ',nens,'  ens: ',ens(1:nens)
      endif
      if ( nens.le.0 ) then
        write(6,'(a,i3,a)')'proc_file: No records found in variable'
        call print_cvar_t( var_list(curr_vid) )
        call abort
      endif
      if ( nens.gt.1 ) then
        !--- This variable has multiple ensemble members defined
        !--- Set elements of the current variable appropriately
        var_list(curr_vid)%nens = nens
        var_list(curr_vid)%use_E = .true.
        if ( associated( var_list(curr_vid)%ens ) ) then
          deallocate( var_list(curr_vid)%ens )
          nullify(var_list(curr_vid)%ens )
        endif
        allocate( var_list(curr_vid)%ens(nens) )
        var_list(curr_vid)%ens(1:nens) = ens(1:nens)
        var_list(curr_vid)%ens(1:nens) = (/ (idx1,idx1=1,nens) /)
      endif
    endif

    if ( .not.var_list(curr_vid)%defined ) then
      !--- The output netcdf file for this variable has not yet been created
      !--- Assume we have enough info about the current variable to create it
      call define_var( var_list(curr_vid) )
    endif

    if ( var_list(curr_vid)%iutmp .gt. 0 ) then
      !--- A temporary file containing the data for this variable is attached
      !--- The file pointer will be at the end of the file so we need to rewind
      rewind( var_list(curr_vid)%iutmp )
    endif

    if ( interp_to_plevs( var_list(curr_vid) ) ) then
      !--- This is a 3D field that needs to be interpolated to pressure levels
      !--- Interpoalte any remaining record
      call interp_var( var_list(curr_vid) )
    endif

    if ( var_list(curr_vid)%iutmp .gt. 0 ) then
      !--- A temporary file containing the data for this variable is attached
      !--- The file pointer will be at the end of the file so we need to rewind
      rewind( var_list(curr_vid)%iutmp )
    endif

    if ( var_list(curr_vid)%alt_iutmp .gt. 0 ) then
      !--- An alternate temporary file containing the data for this variable is attached
      !--- The file pointer will be at the end of the file so we need to rewind
      rewind( var_list(curr_vid)%alt_iutmp )
    endif

    !--- Write any remaining records
    call flush_var( var_list(curr_vid) )

    if ( var_list(curr_vid)%req_by_vdef ) then
      !--- Do not close tmp files containing variables required by a variable def
      !--- Simply rewind them
      if ( var_list(curr_vid)%iutmp .gt. 0 ) then
        rewind(var_list(curr_vid)%iutmp)
      else
        write(6,'(a)')'proc_file: Missing tmp file for ', &
          trim(var_list(curr_vid)%rec%name),', required by a variable definition.'
        call abort
      endif
    else
      !--- Otherwise close tmp files now
      if ( var_list(curr_vid)%iutmp .gt. 0 ) then
        if ( keep_tmp_files ) then
          !--- Just close the temp file
          close( var_list(curr_vid)%iutmp )
        else
          !--- Close and delete the temp file
          close( var_list(curr_vid)%iutmp, status='DELETE' )
        endif
        !--- Reset iutmp to -1 to indicate the file is not attached
        var_list(curr_vid)%iutmp = -1
      endif
      if ( var_list(curr_vid)%alt_iutmp .gt. 0 ) then
        if ( keep_tmp_files ) then
          !--- Just close the temp file
          close( var_list(curr_vid)%alt_iutmp )
        else
          !--- Close and delete the temp file
          close( var_list(curr_vid)%alt_iutmp, status='DELETE' )
        endif
        !--- Reset iutmp to -1 to indicate the file is not attached
        var_list(curr_vid)%alt_iutmp = -1
      endif
    endif

  enddo

  !--- Process any variable definitions
  !--- These are derived variables which are functions of other variables
  !--- that appear in the input files
  call proc_var_def()

  contains

  character(32) function set_ib4_in(kind, name, ftype, label) result(ib4_in_value)
    !--- Determine the type of levels associated with this variable name and kind
    !--- ftype, if non blank, is used to refine the the 
    use nccrip_params, only : ib4_in
    use nccrip_params, only : ib4_in_from_cmdl

    !--- variable kind (ibuf1 value as char)
    character(*), intent(in) :: kind

    !--- variable name (ibuf3 value as char)
    character(*), intent(in) :: name

    !--- file type (e.g. gs, ss, gp, ...)
    character(*), intent(in) :: ftype

    !--- Superlabel that is associated with this variable
    character(*), intent(in) :: label

    !--- Local
    character(128) :: strng

    if ( ib4_in_from_cmdl ) then
      !--- Use the value of ib4_in that was supplied on the command line
      ib4_in_value = trim(adjustl(ib4_in))

    else
      !--- Guess at the value for ib4_in
      if ( len_trim(ftype) .le. 0 ) then
        !--- If the file type is unknown then default to rlev unless this is
        !--- a ZONL field (if so, chances are it came from an "xp" file)
        !--- Note that this can always be overriden by a command line arg.
        if ( kind .eq. "ZONL" ) then
          ib4_in_value = "plev"
        else
          ib4_in_value = "rlev"
        endif
      else
        !--- Use the file type to determine the input level type
        select case ( trim(adjustl(ftype)) )
          case ("ss", "gs", "td", "rs")
            ib4_in_value = "mlev"
          case ("gp")
            !--- Determine if this variable is on model levels or pressure levels
            !--- using the combination of ibuf3 value and superlabel as a guide
            strng = trim(adjustl(name))//"-"//trim(adjustl(label))
            select case ( trim(strng) )
              case ("SCLD-SCLD")
                ib4_in_value = "mlev"
              case ("RHC-RHC")
                ib4_in_value = "mlev"
              case ("TACN-TACN")
                ib4_in_value = "mlev"
              case ("CLW-CLW")
                ib4_in_value = "mlev"
              case ("CIC-CIC")
                ib4_in_value = "mlev"
              case ("LWC-LWC_MC")
                ib4_in_value = "mlev"
              case ("IWC-IWC_MC")
                ib4_in_value = "mlev"
              case ("BCO-BCO_MC")
                ib4_in_value = "mlev"
              case ("BCY-BCY_MC")
                ib4_in_value = "mlev"
              case ("OCO-OCO_MC")
                ib4_in_value = "mlev"
              case ("OCY-OCY_MC")
                ib4_in_value = "mlev"
              case ("SSA-SSA_MC")
                ib4_in_value = "mlev"
              case ("SSC-SSC_MC")
                ib4_in_value = "mlev"
              case ("DUA-DUA_MC")
                ib4_in_value = "mlev"
              case ("DUC-DUC_MC")
                ib4_in_value = "mlev"
              case ("DMS-DMS_MC")
                ib4_in_value = "mlev"
              case ("SO2-SO2_MC")
                ib4_in_value = "mlev"
              case ("SO4-SO4_MC")
                ib4_in_value = "mlev"
              case ("HPO-HPO_MC")
                ib4_in_value = "mlev"
              case ("H2O-H2O_MC")
                ib4_in_value = "mlev"
              case ("CO2-CO2_MC")
                ib4_in_value = "mlev"
              case ("TDMC-TDMC")
                ib4_in_value = "mlev"
              case ("DMCD-TDMCD")
                ib4_in_value = "mlev"
              case ("DMCU-TDMCU")
                ib4_in_value = "mlev"
              case ("TSMC-TSMC")
                ib4_in_value = "mlev"
              case default
                !--- All other "gp" variables are assumed to be on pressure levels
                ib4_in_value = "plev"
            end select
          case ("xp")
            !--- Determine if this variable is on model levels or pressure levels
            !--- using the combination of ibuf3 value and superlabel as a guide
            strng = trim(adjustl(name))//"-"//trim(adjustl(label))
            select case ( trim(strng) )
              case ("SCLD-(SCLD)")
                ib4_in_value = "mlev"
              case ("RHC-(RHC)")
                ib4_in_value = "mlev"
              case ("TACN-(TACN)")
                ib4_in_value = "mlev"
              case ("CLW-(CLW)")
                ib4_in_value = "mlev"
              case ("CIC-(CIC)")
                ib4_in_value = "mlev"
              case ("LWC-(LWC_MC)R")
                ib4_in_value = "mlev"
              case ("IWC-(IWC_MC)R")
                ib4_in_value = "mlev"
              case ("BCO-(BCO_MC)R")
                ib4_in_value = "mlev"
              case ("BCY-(BCY_MC)R")
                ib4_in_value = "mlev"
              case ("OCO-(OCO_MC)R")
                ib4_in_value = "mlev"
              case ("OCY-(OCY_MC)R")
                ib4_in_value = "mlev"
              case ("SSA-(SSA_MC)R")
                ib4_in_value = "mlev"
              case ("SSC-(SSC_MC)R")
                ib4_in_value = "mlev"
              case ("DUA-(DUA_MC)R")
                ib4_in_value = "mlev"
              case ("DUC-(DUC_MC)R")
                ib4_in_value = "mlev"
              case ("DMS-(DMS_MC)R")
                ib4_in_value = "mlev"
              case ("SO2-(SO2_MC)R")
                ib4_in_value = "mlev"
              case ("SO4-(SO4_MC)R")
                ib4_in_value = "mlev"
              case ("HPO-(HPO_MC)R")
                ib4_in_value = "mlev"
              case ("H2O-(H2O_MC)R")
                ib4_in_value = "mlev"
              case ("CO2-(CO2_MC)R")
                ib4_in_value = "mlev"
              case ("TDMC-(TDMC)")
                ib4_in_value = "mlev"
              case ("DMCD-(TDMCD)")
                ib4_in_value = "mlev"
              case ("DMCU-(TDMCU)")
                ib4_in_value = "mlev"
              case ("TSMC-(TSMC)")
                ib4_in_value = "mlev"
              case default
                !--- All other "gp" variables are assumed to be on pressure levels
                ib4_in_value = "plev"
            end select
          case ("gp6")
            !--- Determine if this variable is on model levels or pressure levels
            !--- using the combination of ibuf3 value and superlabel as a guide
            strng = trim(adjustl(name))//"-"//trim(adjustl(label))
            select case ( trim(strng) )
              case ("SCLD-SCLD")
                ib4_in_value = "mlev"
              case ("RHC-RHC")
                ib4_in_value = "mlev"
              case ("CLW-CLW")
                ib4_in_value = "mlev"
              case ("CIC-CIC")
                ib4_in_value = "mlev"
              case default
                !--- All other "gp6" variables are assumed to be on pressure levels
                ib4_in_value = "plev"
            end select
          case ("gz", "os")
            ib4_in_value = "olev"
          case default
            ib4_in_value = "rlev"
        end select
      endif
    endif

  end function set_ib4_in

  character(32) function set_ib4_out(ib4_in_value) result(ib4_out_value)
    !--- Determine the type of levels to be output
    use nccrip_params, only : ib4_out
    use nccrip_params, only : ib4_out_from_cmdl

    !--- Local
    character(*), intent(in) :: ib4_in_value

    if ( ib4_out_from_cmdl ) then
      !--- Use the value of ib4_out that was supplied on the command line
      ib4_out_value = trim(adjustl(ib4_out))
    else
      !--- Use whatever ib4_in was set to
      !--- Typically set_ib4_in is called prior to set_ib4_out to get the
      !--- input value (ib4_in_value) that is used here
      ib4_out_value = trim(adjustl(ib4_in_value))
    endif

  end function set_ib4_out

  logical function interp_to_plevs(var) result(yes)
    !--- Is this variable to be interpolated to pressure levels
    use crec_subs,     only : cvar_t
    use nccrip_params, only : verbose

    implicit none

    type (cvar_t), intent(in) :: var

    if ( var%nlev .gt. 4 .and. &
         trim(adjustl(var%ib4_in )) .eq. "mlev" .and. &
         trim(adjustl(var%ib4_out)) .eq. "plev" ) then
      yes = .true.
    else
      yes = .false.
    endif

  end function interp_to_plevs

  integer function count_ensemble(var, ens) result(nens)
    !--- Count the number of ensembles present in the set of
    !--- internal records associated with this variable
    use crec_subs,    only : cvar_t, crec_t
    use nccrip_params, only : verbose

    implicit none

    type (cvar_t), intent(in)  :: var
    integer,       intent(out) :: ens(:)

    !--- Local
    type (crec_t), pointer :: current
    integer :: first_ibuf(8), max_nens

    if ( .not.associated(var%rec) ) then
      write(6,'(a)')'count_ensemble: No associated internal record for this variable.'
      call print_cvar_t( var )
      call abort
    endif

    first_ibuf(1:8) = -1
    nens = 0
    max_nens = size( ens )

    current => var%rec
    do while ( associated(current) )
      if ( .not.associated(current%ibuf) ) then
        write(6,'(3a)')'count_ensemble: The internal ibuf label for --> ', &
          current%name,' <-- is not defined.'
        call print_cvar_t( var )
        call abort
      endif

      if (verbose.gt.10) then
        write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8,a,i3)') &
          'count_ensemble: ',current%ibuf(1:8),'   nens = ',nens
      endif

      if ( all( first_ibuf .eq. -1 ) ) then
        !--- This is the first time through the loop
        first_ibuf(1:8) = current%ibuf(1:8)
        nens = 1
        ens(nens) = nens
        current => current%next
        cycle
      endif

      if ( all( first_ibuf(1:6) .eq. current%ibuf(1:6) ) ) then
        !--- The current record (actually just ibuf(1:6)) is identical to that
        !--- of the first record found for this variable
        !--- Assume this implies another ensemble member
        nens = nens + 1
        if (nens.gt.max_nens) then
          write(6,'(a)')'count_ensemble: Maximum number of ensemble members exceeded.'
          call print_cvar_t( var )
          call abort
        endif
        ens(nens) = nens
      endif

      current => current%next
    enddo

  end function count_ensemble

  character(len=512) function base_name(vname,ftype,label,file_name) result (fname)
    !----------------------------------------------------------------------
    !--- Return a character string containing a variable specific file name
    !--- without any file name extention such as ".nc" or "___"
    !----------------------------------------------------------------------
    use nccrip_params, only : runid
    use nccrip_params, only : file_prefix, file_suffix
    use nccrip_params, only : file_prefix_from_cmdl, with_file_prefix
    use nc_subs,       only : get_nc_vname, valid_nc_name
    use strings,       only : tolower, valid_file_name
    use strings,       only : split_on_delim

    implicit none

    character(*), intent(in) :: vname
    character(*), intent(in), optional :: ftype
    character(*), intent(in), optional :: label
    character(*), intent(in), optional :: file_name

    !--- Local
    character(len=512) :: strng
    character(len= 64) :: curr_label
    character(len= 10) :: curr_ftype
    character(len= 32) :: flds(20)
    integer :: idx1, idx2
    logical :: add_label

    !--- Put the current netcdf variable name into fname
    fname = " "
    if ( present(ftype) .and. present(label) ) then
      fname = get_nc_vname(vname, 1, label=label, ftype=ftype)
    else
      fname = get_nc_vname(vname, 1)
    endif
    fname = adjustl(fname)

    !--- Only append the label in certain circumstances
    add_label = .false.

    if ( present(label) ) then
      curr_label = trim(adjustl(label))
      if ( trim(adjustl(curr_label)) .eq. "DATA DESCRIPTION" ) then
        !--- Abbreviate this label for use in the file name
        curr_label = "data_desc"
        add_label = .true.
      else if ( trim(adjustl(curr_label)) .eq. "OCEAN MODEL PHYSICAL PARAMETERS" ) then
        !--- Abbreviate this label for use in the file name
        curr_label = "ocn_phys_parm"
        add_label = .true.
      else if ( trim(adjustl(curr_label)) .eq. "OCEAN MODEL NUMERICAL PARAMETERS" ) then
        !--- Abbreviate this label for use in the file name
        curr_label = "ocn_num_parm"
        add_label = .true.
      else if ( trim(adjustl(curr_label)) .eq. "OCEAN MODEL CARBON PARAMETERS" ) then
        !--- Abbreviate this label for use in the file name
        curr_label = "ocn_carb_parm"
        add_label = .true.
      else if ( trim(adjustl(curr_label)) .eq. "OCEAN MODEL TIME" ) then
        !--- Abbreviate this label for use in the file name
        curr_label = "ocn_time"
        add_label = .true.
      endif

      if ( present(ftype) ) then
        if ( trim(adjustl(ftype)) .eq. "rtd" ) then
          add_label = .true.
        endif
        if ( trim(adjustl(ftype)) .eq. "gp" ) then
          add_label = .true.
        endif
        if ( trim(adjustl(ftype)) .eq. "xp" ) then
          add_label = .true.
        endif
      endif

      !--- Ensure that curr_label will only contain valid file name characters
      strng = " "
      strng = valid_file_name(trim(curr_label))
      curr_label = trim(strng)

    else
      curr_label = " "
    endif

    if ( present(ftype) ) then
      curr_ftype = trim(adjustl(ftype))
    else
      curr_ftype = " "
    endif

    if ( len_trim(curr_ftype) .gt. 0 ) then
      !--- Append file type to the output file name
      idx1 = len_trim(fname)
      idx2 = len_trim(curr_ftype)
      fname(idx1+1:idx1+1) = "_"
      fname(idx1+2:idx1+1+idx2) = trim(curr_ftype)
    endif

    if ( add_label .and. len_trim(curr_label).gt.0 ) then
      !--- Append the label to the variable name
      idx1 = len_trim(fname)
      idx2 = len_trim(curr_label)
      fname(idx1+1:idx1+1) = "_"
      fname(idx1+2:idx1+1+idx2) = trim(adjustl(curr_label))
    endif

    if ( len_trim(runid).gt.0 ) then
      !--- Prepend runid followed by underscore to the name so far
      runid = adjustl(runid)
      idx1 = len_trim(runid)
      idx2 = len_trim(fname)
      strng = " "
      strng(1:idx1) = trim(runid)
      strng(idx1+1:idx1+1) = "_"
      strng(idx1+2:idx1+1+idx2) = trim(adjustl(fname))
      fname = " "
      fname = trim(strng)
    else
      !--- Prepend "x_" to indicate a missing runid
      idx2 = len_trim(fname)
      strng = " "
      strng(1:2) = "x_"
      strng(3:2+idx2) = trim(adjustl(fname))
      fname = " "
      fname = trim(strng)
    endif

    if ( with_file_prefix ) then
      !--- Add a prefix to the file name
      if ( len_trim(file_prefix).gt.0 .and. file_prefix_from_cmdl ) then
        !--- Add a user supplied prefix to the output file name
        file_prefix = adjustl(file_prefix)
        file_prefix = valid_file_name(file_prefix)
        idx1 = len_trim(file_prefix)
        idx2 = len_trim(fname)
        strng = " "
        strng(1:idx1) = trim(file_prefix)
        strng(idx1+1:idx1+1) = "_"
        strng(idx1+2:idx1+1+idx2) = trim(adjustl(fname))
        fname = " "
        fname = trim(strng)
      else
        !--- Define a prefix using info from the input file name
        if ( present(file_name) ) then
          call split_on_delim(flds,idx1,trim(adjustl(file_name)),"_")
          if (idx1.gt.0) then
            if ( len_trim(flds(1)).eq.2 ) then
              flds(1)(1:1) = 's'
            endif
          else
            flds(1) = ' '
            flds(1) = 'sx'
          endif
        else
          flds(1) = ' '
          flds(1) = 'sx'
        endif
        idx1 = len_trim(flds(1))
        idx2 = len_trim(fname)
        strng = " "
        strng(1:idx1) = trim(flds(1))
        strng(idx1+1:idx1+1) = "_"
        strng(idx1+2:idx1+1+idx2) = trim(adjustl(fname))
        fname = " "
        fname = trim(strng)
      endif
    endif

    if ( len_trim(file_suffix).gt.0 ) then
      !--- Add a user supplied suffix to the output file name
      file_suffix = adjustl(file_suffix)
      file_suffix = valid_file_name(file_suffix)
      idx1 = len_trim(fname)
      idx2 = len_trim(file_suffix)
      strng = " "
      strng(1:idx1) = trim(fname)
      strng(idx1+1:idx1+1) = "_"
      strng(idx1+2:idx1+1+idx2) = trim(file_suffix)
      fname = " "
      fname = trim(strng)
    endif

    !--- Ensure the file name is all lower case
    strng = " "
    call tolower(fname, strng)
    fname = trim( adjustl(strng) )

    if (verbose.gt.10) then
      write(6,'(4a)')'base_name: vname = ',trim(vname),'  fname = ',trim(fname)
    endif

  end function base_name

  subroutine proc_var_def()
    !--------------------------------
    !--- Process variable definitions
    !--------------------------------
    use crec_data,     only : var_list, nvar
    use crec_subs,     only : crec_print_list
    use derived_vars,  only : vdef_req_vid
    use derived_vars,  only : var_defs, nvar_defs
    use derived_vars,  only : vdef_req_names, nvdef_req_names
    use derived_vars,  only : print_var_def_t
    use nccrip_params, only : verbose, data_in_mem

    implicit none

    !--- local
    integer :: idx1, idx2, idx3
    real(kind=8) :: const
    character(64) :: dname = " "
    character(len=512) :: strng
    logical :: ok, recheck
    integer :: xbuf(8), nwrds, vid, dvid, ncheck
    real, allocatable :: wrka(:)
    type(time_t), pointer :: this_time

    !--- Do nothing if there are no variable definitions
    if (nvar_defs.le.0) return

    !--- Ensure that every variable that is required by a variable definition
    !--- is associated with an element in the master variable list, var_list
    if (nvdef_req_names.gt.0) then
      do idx1=1,nvdef_req_names
        !--- Skip if vid is already defined
        if ( vdef_req_names(idx1)%vid .gt. 0 ) cycle

        if (nvar.le.0) then
          write(6,'(a)')'proc_var_def: nvar=0, no variables have been defined.'
          call abort
        endif

        do idx2=1,nvar
          if ( .not.associated(var_list(idx2)%rec) ) then
            write(6,'(a)')'proc_var_def: No associated internal record for this variable.'
            call abort
          endif
          if (trim(adjustl(var_list(idx2)%rec%name)) .eq. &
              trim(adjustl(vdef_req_names(idx1)%name))) then
            !--- The name of this variable matches the name of the current required variable
            vdef_req_names(idx1)%vid = idx2
            !--- Accept the first match
            exit
          endif
        enddo

        if (vdef_req_names(idx1)%vid .le. 0) then
          !--- If vid is still not set then we have a problem
          write(6,'(3a)')'proc_var_def: Unable to find a match for ', &
            trim(vdef_req_names(idx1)%name),' in var_list.'
          call abort
        endif

        if (verbose.gt.10) then
          write(6,'(4a)')'proc_var_def: ',trim(vdef_req_names(idx1)%name), &
            ' is variable ',vdef_req_names(idx1)%vid
        endif
      enddo
    endif

    !--- Process each variable definition in the order they were defined
    do idx1=1,nvar_defs

      if (var_defs(idx1)%nterms .le. 0) then
        write(6,'(a)')'proc_var_def: There are no terms defined in the variable def:'
        call print_var_def_t(var_defs(idx1),1)
        call abort
      endif

      !--- Rewind all tmp files containing independent variables to ensure that
      !--- these files are all positioned at the start prior to the READ_VDEF loop
      !--- below. If the same independent variable is used by more than one def
      !--- then the file it is in will be at end of file for the second def unless
      !--- it is rewound here
      if (nvdef_req_names.gt.0) then
        do idx2=1,nvdef_req_names
          vid = vdef_req_names(idx2)%vid

          if ( vid .le. 0 ) then
            !--- All vids should be defined by this point
            write(6,'(2a)') &
              'proc_var_def: vid is not defined for independent variable ', &
              trim(vdef_req_names(idx2)%name)
            call abort
          endif

          if (var_list(vid)%iutmp.le.0) then
            write(6,'(2a)') &
              'proc_var_def: tmp file is not attached for independent variable ', &
              trim(vdef_req_names(idx2)%name)
            call abort
          endif

          rewind( var_list(vid)%iutmp )

          if ( var_list(vid)%use_alt_rec ) then
            if (var_list(vid)%alt_iutmp.le.0) then
              write(6,'(2a)') &
                'proc_var_def: Alternate tmp file is not attached for independent variable ', &
                trim(vdef_req_names(idx2)%name)
              call abort
            endif

            rewind( var_list(vid)%alt_iutmp )
          endif

        enddo
      endif

      !--- Look for an existing entry in var_list for the current derived variable
      dvid = -1
      if (nvar.gt.0) then
        do idx2=1,nvar
          !--- Skip any var_list entries that are not derived variables
          if ( .not. var_list(idx2)%is_vdef ) cycle
          !--- The defined variable "name" will be assigned to var_list "id"
          !--- below, if not present here
          if (verbose.gt.10) then
            write(6,'(a,2i3,4a)')'proc_var_def: idx1,idx2 = ',idx1,idx2, &
              ' var_list(idx2)%id = ',trim(adjustl(var_list(idx2)%id)), &
              ' var_defs(idx1)%name = ',trim(adjustl(var_defs(idx1)%name))
          endif
          if ( trim(adjustl(var_list(idx2)%id)) .eq. &
               trim(adjustl(var_defs(idx1)%name)) ) then
            dvid = idx2
            exit
          endif
        enddo
      endif

      !--- If not already present, add an entry for this derived variable
      !--- to var_list and create the associated netcdf output file
      if (dvid.eq.-1) then
        !--- This derived variable has not been assigned to var_list
        nvar = nvar + 1
        if (nvar.gt.nvar_max) then
          write(6,'(a,i5,a)') &
            'proc_var_def: Maximum number of variables (',nvar_max,') exceeded.'
          call abort
        endif
        dvid = nvar

        var_list(dvid)%id = " "
        var_list(dvid)%id = trim(adjustl( var_defs(idx1)%name ))
        var_list(dvid)%data_in_mem = data_in_mem
        var_list(dvid)%req_by_vdef = .false.
        var_list(dvid)%is_vdef     = .true.

        !--- Use info from the first independent variable used in this def
        !--- to assign elements of the new var_list variable
        do idx2=1,var_defs(idx1)%nterms
          if ( len_trim(var_defs(idx1)%vars(idx2)) .le. 0 ) cycle
          !--- Determine the index in var_list for the current independent variable
          vid = vdef_req_vid(var_defs(idx1)%vars(idx2))
          exit
        enddo
        if (vid.le.0) then
          write(6,'(2a)')'proc_var_def: Unable to determine index into var_list array for ', &
            trim(adjustl(var_defs(idx1)%ncname))
          call abort
        endif

        !--- Define levels
        if ( var_list(vid)%use_alt_rec ) then
          !--- The independent variable uses lev_out rather than lev
          var_list(dvid)%nlev = var_list(vid)%nlev_out
          if (var_list(dvid)%nlev.le.0) then
            write(6,'(2a)')'proc_var_def: nlev = 0 for ',trim(adjustl(var_defs(idx1)%ncname))
            call abort
          endif
          if ( associated(var_list(vid)%lev_out) ) then
            allocate( var_list(dvid)%lev( size(var_list(vid)%lev_out) ) )
            var_list(dvid)%lev(:) = var_list(vid)%lev_out(:)
          endif
        else
          !--- The independent variable uses lev
          var_list(dvid)%nlev = var_list(vid)%nlev
          if (var_list(dvid)%nlev.le.0) then
            write(6,'(2a)')'proc_var_def: nlev = 0 for ',trim(adjustl(var_defs(idx1)%ncname))
            call abort
          endif
          allocate( var_list(dvid)%lev(var_list(dvid)%nlev) )
          var_list(dvid)%lev(:) = var_list(vid)%lev(:)
        endif
        var_list(dvid)%know_levs = .true.

        !--- var_list(dvid)%nlev_out = var_list(vid)%nlev_out
        !--- if ( associated(var_list(vid)%lev_out) ) then
        !---   allocate( var_list(dvid)%lev_out( size(var_list(vid)%lev_out) ) )
        !---   var_list(dvid)%lev_out(:) = var_list(vid)%lev_out(:)
        !--- endif

        !--- Define input and output level types
        var_list(dvid)%ib4_in  = var_list(vid)%ib4_in
        var_list(dvid)%ib4_out = var_list(vid)%ib4_out

        !--- Define number of ensembles
        var_list(dvid)%nens = var_list(vid)%nens
        if ( associated( var_list(vid)%ens ) ) then
          allocate( var_list(dvid)%ens( size(var_list(vid)%ens) ) )
          var_list(dvid)%ens(:) = var_list(vid)%ens(:)
        endif

        !--- Use alt_rec or do not use alt_rec
        !--- var_list(dvid)%use_alt_rec = var_list(vid)%use_alt_rec

        !--- Define output and tmp file names
        strng = base_name( trim(var_defs(idx1)%ncname), &
                           ftype=trim(var_list(vid)%ftype) )
        var_list(dvid)%file = trim(adjustl(strng))//".nc"

        !--- Ensure no duplicate output file names exist
        recheck = .true.
        ncheck = 0
        do while ( recheck .and. ncheck.lt.2 )
          recheck = .false.
          ncheck = ncheck + 1
          CHECK: do idx3=1, nvar
            if ( idx3 .eq. dvid ) cycle
            if ( trim(adjustl( var_list(idx3)%file )) .eq. &
                 trim(adjustl( var_list(dvid)%file )) ) then
              !--- This is a duplicate output file name
              if ( ncheck.lt.2 ) then
                !--- Rename this file and check again
                strng = base_name( "def_"//trim(var_defs(idx1)%ncname), &
                                   ftype=trim(var_list(vid)%ftype) )
                var_list(dvid)%file = trim(adjustl(strng))//".nc"
                recheck = .true.
                exit CHECK
              endif
            
              write(6,'(3a)')"Encountered duplicate output file name --> ", &
                              trim(var_list(idx3)%file)," <-- "
              do idx2=1,nvar
                write(6,'(a,i3,a,$)')' file ',idx2,' --- '
                if ( associated(var_list(idx2)%rec) ) then
                  write(6,'(a,3x,a4,1x,i10,1x,a4,1x,5i8)') &
                    trim(var_list(idx2)%file), var_list(idx2)%rec%ibuf(1:8)
                else
                  write(6,'(a)')trim(var_list(idx2)%file)
                endif
              enddo
              call abort
            endif
          enddo CHECK
        enddo

        !--- Set auxillary file names
        var_list(dvid)%ftmp     = trim(adjustl(strng))//"_1_"
        var_list(dvid)%alt_ftmp = trim(adjustl(strng))//"_2_"
        var_list(dvid)%ccout    = trim(adjustl(strng))//"_ts"

        !--- Define ib2fmt, if any
        var_list(dvid)%ib2_fmt = " "
        var_list(dvid)%ib2_fmt = var_list(vid)%ib2_fmt

        if (verbose.gt.10) then
          write(6,'(a,i3)')'proc_var_def: Defining new variable ',dvid
          call print_cvar_t( var_list(dvid) )
        endif

      else

        if (verbose.gt.10) then
          write(6,'(a,i3)')'proc_var_def: Using previously defined variable ',dvid
          call print_cvar_t( var_list(dvid) )
        endif

      endif

      !--- Read files containing independent variables and use the
      !--- values read to define the new dependent variable
      ok = .true.
      READ_VDEF: do while(ok)
        xbuf(:) = -1
        ib2fmt = " "
        nwrds = 0
        const = 0.d0
        this_time => null()
        do idx2=1,var_defs(idx1)%nterms
          if ( len_trim(var_defs(idx1)%vars(idx2)) .le. 0 ) then
            !--- This is a scalar constant
            const = var_defs(idx1)%coef(idx2)
            cycle
          endif

          !--- Determine the index in var_list for the current independent variable
          !--- var_defs(idx1)%vars(idx2) is the name of this variable
          vid = vdef_req_vid(var_defs(idx1)%vars(idx2))

          if (vid .le. 0) then
            !--- vid should be defined by now, but...
            write(6,'(4a)') &
              'proc_var_def: Unable to find a vid (index in var_list) for independent variable ', &
              trim(var_defs(idx1)%vars(idx2)),' of derived quantity ',trim(var_defs(idx1)%ncname)
            call abort
          endif

          !--- Read the next record from the tmp file containing this independent variable
          if ( var_list(vid)%use_alt_rec ) then
            if (var_list(vid)%alt_iutmp.le.0) then
              write(6,'(2a)')'proc_var_def: Alternate tmp file is not attached. var = ', &
                trim(adjustl(var_list(vid)%rec%name))
              call abort
            endif
            call getfld2(var_list(vid)%alt_iutmp,wrk,-1,-1,-1,-1,ibuf,maxx,ok)
          else
            if (var_list(vid)%iutmp.le.0) then
              write(6,'(2a)')'proc_var_def: tmp file is not attached. var = ', &
                trim(adjustl(var_list(vid)%rec%name))
              call abort
            endif
            call getfld2(var_list(vid)%iutmp,wrk,-1,-1,-1,-1,ibuf,maxx,ok)
          endif
          if (verbose.gt.10) then
            write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)')'  READ: ',ibuf(1:8)
          endif
          if (.not.ok) exit READ_VDEF

          !--- Save a copy of ibuf for the first independent
          !--- variable found and allocate wrka space
          if ( all(xbuf.eq.-1) ) then
            !--- Save a copy of ibuf
            xbuf(1:8) = ibuf(1:8)
            !--- Reset the ibuf3 value to something other than the input variable name
            write(dname,'(a,i3.3)')'_',idx1
            xbuf(3) = transfer(dname(1:4), idx1)
            !--- Save the ibuf2 format string
            ib2fmt = trim(var_list(vid)%ib2_fmt)
            !--- Determine horizontal grid size
            nwrds = xbuf(5)*xbuf(6)
            if (nwrds.eq.0) then
              if (xbuf(5).ne.0) then
                nwrds = xbuf(5)
              else if (xbuf(6).ne.0) then
                nwrds = xbuf(6)
              else
                write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') &
                  'proc_var_def: Zero length data record found in ',xbuf(1:8)
                call abort
              endif
            endif
            !--- Allocate and initialize work space
            if ( allocated(wrka) ) deallocate(wrka)
            allocate( wrka(nwrds) )
            wrka(:) = 0.0
            if (verbose.gt.10) then
              write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8,a)') &
                '  XBUF: ',xbuf(1:8),'  Initialize wrka'
            endif
          endif

          !--- Ensure all independent variables have the same time
          if ( ibuf(2) .ne. xbuf(2) ) then
            write(6,'(4a)')'proc_var_def: A time does not match on independent variable ', &
              trim(adjustl(var_list(vid)%rec%name)),' used to define ',trim(var_defs(idx1)%ncname)
            write(6,'(2(a,i10))')'  Expecting time ',xbuf(2),' but found ',ibuf(2)
            call abort
          endif

          !--- Ensure all independent variables have the same set of levels
          if ( ibuf(4) .ne. xbuf(4) ) then
            write(6,'(4a)')'proc_var_def: A level does not match on independent variable ', &
              trim(adjustl(var_list(vid)%rec%name)),' used to  define ',trim(var_defs(idx1)%ncname)
            write(6,'(2(a,i6))')'  Expecting level ',xbuf(4),' but found ',ibuf(4)
            call abort
          endif

          !--- Ensure all independent variables are of the same size and shape
          if ( (ibuf(5) .ne. xbuf(5)) .or.  (ibuf(6) .ne. xbuf(6)) ) then
            write(6,'(4a)')'proc_var_def: Array size mismatch for independent variable ', &
              trim(adjustl(var_list(vid)%rec%name)),' used to  define ',trim(var_defs(idx1)%ncname)
            write(6,'(2(a,i8))')'  Expected ibuf(5)=',xbuf(5),'  ibuf(6)=',xbuf(6)
            write(6,'(2(a,i8))')'     Found ibuf(5)=',ibuf(5),'  ibuf(6)=',ibuf(6)
            call abort
          endif

          !--- Ensure all independent variables have the same ibuf7 value
          if ( ibuf(7) .ne. xbuf(7) ) then
            write(6,'(4a)')'proc_var_def: ibuf(7) does not match on independent variable ', &
              trim(adjustl(var_list(vid)%rec%name)),' used to  define ',trim(var_defs(idx1)%ncname)
            write(6,'(2(a,i6))')'  Expecting ibuf(7) = ',xbuf(7),' but found ibuf(7) = ',ibuf(7)
            call abort
          endif

          !--- Accumulate terms in the current definition
          wrka(1:nwrds) = var_defs(idx1)%coef(idx2) * wrk(1:nwrds)

        enddo

        !--- Add the constant term (which may be zero)
        wrka(1:nwrds) = wrka(1:nwrds) + const

        !--- Set a pointer to the current time record for this independent var
        if (len_trim(ib2fmt).gt.0) then
          !--- The current variable should be assigned a specific ibuf2 format
          call set_time(this_time, xbuf, verbose=0, var_ib2_fmt=ib2fmt)
        else
          call set_time(this_time, xbuf, verbose=0)
        endif
        if ( .not.associated(this_time) ) then
          !--- this_time must always point to a valid time_t record
          write(6,'(a)')'proc_var_def: Unable to determine the current time.'
          write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)')'RECORD: ',xbuf(1:8)
          call abort
        endif
        if (verbose.gt.10) then
          write(6,'(a4,1x,i10,1x,a4,1x,5i8,a,$)')xbuf(1:8),'  '
          call time_print(this_time)
        endif

        if (verbose.gt.10) then
          write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)')'*** XBUF: ',xbuf(1:8)
          write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)')'*** IBUF: ',ibuf(1:8)
          call time_print(this_time)
        endif

        if (var_list(dvid)%data_in_mem) then
          !--- Store the data record in memory
          call crec_append(var_list(dvid)%rec, curr_rec, ibuf=xbuf, data=wrka, time=this_time)
        else
          !--- Do not store the data record in memory
          call crec_append(var_list(dvid)%rec, curr_rec, ibuf=xbuf, time=this_time)

          !--- Write all records to temporary files
          if ( var_list(dvid)%iutmp .lt. 0 ) then
            !--- This file is not been attached to a unit number, attach it
            var_list(dvid)%iutmp = newunit(200)
            open( var_list(dvid)%iutmp, file=trim(var_list(dvid)%ftmp), &
                  form='unformatted', iostat=ios)
            if (ios.ne.0) then
              write(6,'(2a)')'proc_var_def: Error opening ',trim(var_list(dvid)%ftmp)
              call abort
            endif
          endif
          !--- Reassign ibuf so we can use the iocom buffer
          !--- in the call to putfld2
          ibuf(1:8) = xbuf(1:8)
          call putfld2(var_list(dvid)%iutmp,wrka,ibuf,maxx)

!???          if ( var_list(dvid)%use_alt_rec ) then
!???            !--- Also write the alternate record to disk
!???            if ( var_list(dvid)%alt_iutmp .lt. 0 ) then
!???              !--- This file is not been attached to a unit number, attach it
!???              var_list(dvid)%alt_iutmp = newunit(200)
!???              open( var_list(dvid)%alt_iutmp, file=trim(var_list(dvid)%alt_ftmp), &
!???                    form='unformatted', iostat=ios)
!???              if (ios.ne.0) then
!???                write(6,'(2a)')'proc_var_def: Error opening ',trim(var_list(dvid)%alt_ftmp)
!???                call abort
!???              endif
!???            endif
!???            !--- Reassign ibuf so we can use the iocom buffer
!???            !--- in the call to putfld2
!???            ibuf(1:8) = xbuf(1:8)
!???!--- TODO ---
!???!--- use a different array than wrka of populate wrka with the desired data
!???!--- if this ever gets used. Currently alt_rec is not used here
!???!--- TODO ---
!???            call putfld2(var_list(dvid)%alt_iutmp,wrka,ibuf,maxx)
!???          endif

        endif

      enddo READ_VDEF

      if ( allocated(wrka) ) deallocate(wrka)

      if ( .not. associated( var_list(dvid)%rec ) ) then
        write(6,'(a,i3)')'proc_var_def: No associated internal record for variable ',dvid
        write(6,*)'nvar = ',nvar
        call print_cvar_t( var_list(dvid) )
        call abort
      endif
      if (verbose.gt.10) call crec_print_list(var_list(dvid)%rec)

      if ( .not.var_list(dvid)%defined ) then
        !--- The output netcdf file for this variable has not yet been created
        !--- Assume we have enough info about the current variable to create it
        if (verbose.gt.10) then
          write(6,'(a,i3)')'proc_var_def: Creating netcdf file for variable ',dvid
          call print_cvar_t( var_list(dvid) )
        endif
        call define_var( var_list(dvid) )
      endif

      if ( var_list(dvid)%iutmp .gt. 0 ) then
        !--- A temporary file containing the data for this variable is attached
        !--- The file pointer will be at the end of the file so we need to rewind
        rewind( var_list(dvid)%iutmp )
      endif

      if ( var_list(dvid)%alt_iutmp .gt. 0 ) then
        !--- An alternate temporary file containing the data for this variable is attached
        !--- The file pointer will be at the end of the file so we need to rewind
        rewind( var_list(dvid)%alt_iutmp )
      endif

      !--- Write any remaining records
      call flush_var( var_list(dvid) )

      !--- Close tmp files
      if ( var_list(dvid)%iutmp .gt. 0 ) then
        if ( keep_tmp_files ) then
          !--- Just close the temp file
          close( var_list(dvid)%iutmp )
        else
          !--- Close and delete the temp file
          close( var_list(dvid)%iutmp, status='DELETE' )
        endif
        !--- Reset iutmp to -1 to indicate the file is not attached
        var_list(dvid)%iutmp = -1
      endif

    enddo

    !--- Close any tmp files containing independent variables
    if (nvdef_req_names.gt.0) then
      do idx1=1,nvdef_req_names
        vid = vdef_req_names(idx1)%vid

        if ( vid .le. 0 ) then
          !--- All vids should be defined by this point
          write(6,'(3a)') &
            'proc_var_def: vid is not defined for independent variable ', &
            trim(vdef_req_names(idx1)%name),' Attempting to close tmp file.'
          call abort
        endif

        if ( var_list(vid)%iutmp.gt.0 ) then
          if ( keep_tmp_files ) then
            !--- Just close the temp file
            close( var_list(vid)%iutmp )
          else
            !--- Close and delete the temp file
            close( var_list(vid)%iutmp, status='DELETE' )
          endif
          !--- Reset iutmp to -1 to indicate the file is not attached
          var_list(vid)%iutmp = -1
        endif

        if ( var_list(vid)%alt_iutmp.gt.0 ) then
          if ( keep_tmp_files ) then
            !--- Just close the temp file
            close( var_list(vid)%alt_iutmp )
          else
            !--- Close and delete the temp file
            close( var_list(vid)%alt_iutmp, status='DELETE' )
          endif
          !--- Reset alt_iutmp to -1 to indicate the file is not attached
          var_list(vid)%alt_iutmp = -1
        endif

      enddo
    endif

  end subroutine proc_var_def

  character(len=10) function set_ib2_fmt(ibuf) result (ib2fmt)
    !--------------------------------------------------------------------
    !--- Return a character string indicating the required ibuf2 format
    !--- for the variable name found in the input ibuf(3) element, if any
    !--------------------------------------------------------------------
    use nccrip_params, only : var_ib2fmt_model,      n_var_ib2fmt_model
    use nccrip_params, only : var_ib2fmt_omodel,     n_var_ib2fmt_omodel
    use nccrip_params, only : var_ib2fmt_raw,        n_var_ib2fmt_raw
    use nccrip_params, only : var_ib2fmt_yyyymmddhh, n_var_ib2fmt_yyyymmddhh
    use nccrip_params, only : var_ib2fmt_yyyymmdd,   n_var_ib2fmt_yyyymmdd
    use nccrip_params, only : var_ib2fmt_yyyymm,     n_var_ib2fmt_yyyymm
    use nccrip_params, only : var_ib2fmt_yyyy,       n_var_ib2fmt_yyyy

    implicit none
    integer, intent(in) :: ibuf(8)

    !--- local
    character(len=4) :: vname
    integer :: idx
    logical :: found

    !--- An empty string will be returned if no variable name matches
    ib2fmt = " "

    !--- Determine the CCCma variable name as char
    vname = transfer(ibuf(3),vname)

    found = .false.

    if (n_var_ib2fmt_model.gt.0) then
      !--- Look for variable names that require MODEL ibuf2 format
      do idx=1,n_var_ib2fmt_model
        if ( trim(adjustl(vname)) .eq. trim(adjustl(var_ib2fmt_model(idx))) ) then
          !--- This variable name matches, assume MODEL format
          ib2fmt = "MODEL"
          found = .true.
          exit
        endif
      enddo
    endif
    if (found) then
      call check_ib2fmt(ib2fmt)
      return
    endif

    if (n_var_ib2fmt_omodel.gt.0) then
      !--- Look for variable names that require OMODEL ibuf2 format
      do idx=1,n_var_ib2fmt_omodel
        if ( trim(adjustl(vname)) .eq. trim(adjustl(var_ib2fmt_omodel(idx))) ) then
          !--- This variable name matches, assume OMODEL format
          ib2fmt = "OMODEL"
          found = .true.
          exit
        endif
      enddo
    endif
    if (found) then
      call check_ib2fmt(ib2fmt)
      return
    endif

    if (n_var_ib2fmt_raw.gt.0) then
      !--- Look for variable names that require RAW ibuf2 format
      do idx=1,n_var_ib2fmt_raw
        if ( trim(adjustl(vname)) .eq. trim(adjustl(var_ib2fmt_raw(idx))) ) then
          !--- This variable name matches, assume RAW format
          ib2fmt = "RAW"
          found = .true.
          exit
        endif
      enddo
    endif
    if (found) then
      call check_ib2fmt(ib2fmt)
      return
    endif

    if (n_var_ib2fmt_yyyymmddhh.gt.0) then
      !--- Look for variable names that require YYYYMMDDHH ibuf2 format
      do idx=1,n_var_ib2fmt_yyyymmddhh
        if ( trim(adjustl(vname)) .eq. trim(adjustl(var_ib2fmt_yyyymmddhh(idx))) ) then
          !--- This variable name matches, assume YYYYMMDDHH format
          ib2fmt = "YYYYMMDDHH"
          found = .true.
          exit
        endif
      enddo
    endif
    if (found) then
      call check_ib2fmt(ib2fmt)
      return
    endif

    if (n_var_ib2fmt_yyyymmdd.gt.0) then
      !--- Look for variable names that require YYYYMMDD ibuf2 format
      do idx=1,n_var_ib2fmt_yyyymmdd
        if ( trim(adjustl(vname)) .eq. trim(adjustl(var_ib2fmt_yyyymmdd(idx))) ) then
          !--- This variable name matches, assume YYYYMMDD format
          ib2fmt = "YYYYMMDD"
          found = .true.
          exit
        endif
      enddo
    endif
    if (found) then
      call check_ib2fmt(ib2fmt)
      return
    endif

    if (n_var_ib2fmt_yyyymm.gt.0) then
      !--- Look for variable names that require YYYYMM ibuf2 format
      do idx=1,n_var_ib2fmt_yyyymm
        if ( trim(adjustl(vname)) .eq. trim(adjustl(var_ib2fmt_yyyymm(idx))) ) then
          !--- This variable name matches, assume YYYYMM format
          ib2fmt = "YYYYMM"
          found = .true.
          exit
        endif
      enddo
    endif
    if (found) then
      call check_ib2fmt(ib2fmt)
      return
    endif

    if (n_var_ib2fmt_yyyy.gt.0) then
      !--- Look for variable names that require YYYY ibuf2 format
      do idx=1,n_var_ib2fmt_yyyy
        if ( trim(adjustl(vname)) .eq. trim(adjustl(var_ib2fmt_yyyy(idx))) ) then
          !--- This variable name matches, assume YYYY format
          ib2fmt = "YYYY"
          found = .true.
          exit
        endif
      enddo
    endif
    if (found) then
      call check_ib2fmt(ib2fmt)
      return
    endif

  end function set_ib2_fmt

  subroutine check_ib2fmt(ib2fmt)
    use nccrip_params, only : usr_ib2_fmt, int_ib2_fmt
    character(*) :: ib2fmt
    if (len_trim(ib2fmt).le.0) then
      if ( len_trim(usr_ib2_fmt).gt.0 ) then
        !--- Assume the user knows what they want
        ib2fmt = trim(adjustl(usr_ib2_fmt))
      else if ( len_trim(int_ib2_fmt).gt.0 ) then
        !--- The ibuf2 value has been set elsewhere
        ib2fmt = trim(adjustl(int_ib2_fmt))
      else
        !--- If the user has not explicitly supplied a format
        !--- and the format has not been defined elsewhere then
        !--- default to "RAW" format
        ib2fmt = 'RAW'
      endif
    endif
    ib2fmt = trim(adjustl(ib2fmt))
  end subroutine check_ib2fmt

!xxx  subroutine define_var(var)
!xxx    !--------------------------------------------------
!xxx    !--- Create the output netdf file for this variable
!xxx    !--------------------------------------------------
!xxx    use crec_subs,     only : cvar_t
!xxx    use var_meta_data, only : var_att_t
!xxx    use var_meta_data, only : destroy_var_att_t, init_cdf_att_t, append_usr_meta
!xxx    use grid_info,     only : define_grid
!xxx    use nc_subs,       only : define_ncout
!xxx    use nccrip_params, only : verbose
!xxx    use nccrip_params, only : ib4_in_from_cmdl
!xxx    use nccrip_params, only : add_label_attr
!xxx
!xxx    implicit none
!xxx
!xxx    type(cvar_t) :: var
!xxx
!xxx    !--- Local
!xxx    type (var_att_t) :: var_att
!xxx
!xxx    if ( .not.associated(var%rec) ) then
!xxx      write(6,'(a)')'define_var: No associated internal record for this variable.'
!xxx      call print_cvar_t( var )
!xxx      call abort
!xxx    endif
!xxx
!xxx    if ( var%defined ) then
!xxx      write(6,'(3a)')'define_var: The variable --> ', &
!xxx        var%rec%name,' <-- is already defined.'
!xxx      call print_cvar_t( var )
!xxx      call abort
!xxx    endif
!xxx
!xxx    if ( .not.associated(var%lev) ) then
!xxx      write(6,'(3a)')'define_var: Level array for the variable --> ', &
!xxx        var%rec%name,' <-- is not defined.'
!xxx      call print_cvar_t( var )
!xxx      call abort
!xxx    endif
!xxx
!xxx    if ( .not.associated(var%rec%ibuf) ) then
!xxx      write(6,'(a)')'define_var: Internal ibuf for this variable is not associated.'
!xxx      call print_cvar_t( var )
!xxx      call abort
!xxx    endif
!xxx
!xxx    !--- Tweaks to ib4(in|out) can be made here, after the number of levels
!xxx    !--- is known and before the variable is defined
!xxx    if ( .not. ib4_in_from_cmdl ) then
!xxx      if ( var%nlev .le.5 ) then
!xxx        !--- These should always be raw levels
!xxx        var%ib4_in  = "rlev"
!xxx        var%ib4_out = "rlev"
!xxx      endif
!xxx    endif
!xxx
!xxx    !--- Add "label" meta data, if available and requested
!xxx    if ( add_label_attr .and. len_trim(var%rec%label).gt.0 ) then
!xxx      !--- Initialize and assign a var_att_t variable that will contain
!xxx      !--- the label meta data for the current variable
!xxx      call destroy_var_att_t(var_att)
!xxx      var_att%vname  = trim(adjustl(var%rec%name))
!xxx      var_att%ncname = " "
!xxx      var_att%label  = trim(adjustl(var%rec%label))
!xxx      var_att%nattr  = 1
!xxx      allocate( var_att%attr(1) )
!xxx      call init_cdf_att_t( var_att%attr(1) )
!xxx      var_att%attr(1) % name = "label"
!xxx      var_att%attr(1) % char_vals = trim(adjustl(var%rec%label))
!xxx      var_att%attr(1) % length = len_trim(adjustl(var%rec%label))
!xxx      var_att%attr(1) % xtype = 2  !--- xtype=2 means char
!xxx      var_att%attr(1) % type = "char"
!xxx
!xxx      !--- Append this to the internal meta data array, any existing label
!xxx      !--- attribute will not be changed by this call (dispose=0)
!xxx      call append_usr_meta(var_att, dispose=0)
!xxx
!xxx      !--- Clean up
!xxx      call destroy_var_att_t(var_att)
!xxx    endif
!xxx
!xxx    if (verbose.gt.10) then
!xxx      write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)')'define_var: ',var%rec%ibuf(1:8)
!xxx    endif
!xxx
!xxx    !--- Define lon, lat and lev in grid_info
!xxx    call define_grid(var)
!xxx
!xxx    !--- Create and initialize the output netcdf file for this variable
!xxx    !--- The netcdf file id (var%fid) and variable ids (var%vids) are returned
!xxx    call define_ncout(var)
!xxx
!xxx    var%defined = .true.
!xxx    var%know_levs = .true.
!xxx
!xxx  end subroutine define_var

  subroutine interp_var(var)
    !----------------------------------------------------------------------------
    !--- Interpolate data in the "rec" list that is associated with this var
    !--- to pressure levels and store these pressure levels in the "alt_rec" list
    !--- If tmp files are being used then the input data is read from a tmp file
    !--- and the interpolated field are written to another tmp file
    !----------------------------------------------------------------------------

    !--- iocom defines maxx, ibuf(8), idat(2*maxx) and wrk(maxx)
    use iocom

    use crec_subs,     only : cvar_t, crec_print, print_cvar_t
    use crec_data,     only : lnsp_grid
    use nccrip_params, only : verbose
    use nccrip_params, only : coord, plid

    implicit none

    type(cvar_t) :: var

    !--- Local
    type (crec_t), pointer :: curr_lnsp, curr_rec, curr_alt_rec, tmp_rec
    integer :: nwrds, nplev, nlev, icoord, n_matches, idx, lev_idx
    integer :: ens_idx, first_ibuf(8), xbuf(8), nlat, nlon, nwrds_spec
    real, allocatable :: plev_hPa(:), lnsp(:), data_lev(:,:), data_plev(:,:)
    real, allocatable :: wrka(:)
    integer, allocatable :: coded_lev(:), coded_plev(:)
    integer, parameter :: max_matches = 20
    type (crec_array_t) :: matches(max_matches)
    logical :: ok
    integer, allocatable :: spdim_lsr(:,:)
    integer :: spdim_la, spdim_lr, spdim_lm, spdim_ktr

    if ( .not.associated(var%rec) ) then
      write(6,'(a)')'interp_var: No associated internal record for this variable.'
      call print_cvar_t( var )
      call abort
    endif

    if ( .not.associated(var%lev) ) then
      write(6,'(3a)')'interp_var: Input level array for the variable --> ', &
        var%rec%name,' <-- is not defined.'
      call print_cvar_t( var )
      call abort
    endif

    if ( .not.associated(var%lev_out) ) then
      write(6,'(3a)')'interp_var: Output level array for the variable --> ', &
        var%rec%name,' <-- is not defined.'
      call print_cvar_t( var )
      call abort
    endif

    if ( .not.associated(var%rec%ibuf) ) then
      write(6,'(3a)')'interp_var: No associated input ibuf for the variable --> ', &
        var%rec%name,' <--'
      call print_cvar_t( var )
      call abort
    endif

    if ( .not.associated(lnsp_grid) ) then
      write(6,'(3a)')'interp_var: LNSP is not defined. Unable to interpolate to pressure levels.'
      call abort
    endif

    if ( plid.lt.0.0 ) then
      write(6,'(a)')"interp_var: plid is undefined. You may define it on the command line."
      write(6,'(a)')"interp_var: plid is atm model lid pressure in Pa"
      call abort
    endif

    if ( len_trim(coord).le.0 ) then
      write(6,'(a)')"interp_var: coord is undefined. You may define it on the command line."
      write(6,'(a)')'interp_var: coord is typically one of "ET15" or "ET16"'
      call abort
    endif
    icoord = transfer(coord(2:5), 1)

    if (verbose.gt.10) then
      write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)')'interp_var: ',var%rec%ibuf(1:8)
    endif

    !--- Allocate tmp arrays to hold data and coded level info on both
    !--- atm model levels and pressure levels

    if ( var%rec%kind .eq. "SPEC" ) then
      !--- For SPEC records set nwrds equal to the size of the GRID record that
      !--- will be created when this SPEC record is interpolated to a gaussian grid
      !--- Determine grid size from the input ibuf(7) value

      if ( allocated( spdim_lsr ) ) deallocate( spdim_lsr )
      allocate( spdim_lsr(2,500) )
      !--- dimgt will calculate lsr, la, lr, lm and ktr given lrlmt=ibuf7
      call dimgt(spdim_lsr, spdim_la, spdim_lr, spdim_lm, spdim_ktr, var%rec%ibuf(7))
      deallocate( spdim_lsr )

      nlat = spdim_lr
      nlon = 2*nlat + 1
      !--- Word size required for GRID record
      nwrds = nlon * nlat

      !--- Also define the size of the SPEC record for use in checks below
      nwrds_spec = 2 * spdim_la

    else
      nlon = var%rec%ibuf(5)
      nlat = var%rec%ibuf(6)
      !--- Word size required for GRID record
      nwrds = nlon * nlat

      !--- Also define the size of the SPEC record for use in checks below
      nwrds_spec = nlat * (nlat+1)
    endif
    if (verbose.gt.10) then
      write(6,'(2(a,i8))')'interp_var: nwrds = ',nwrds,'  nwrds_spec = ',nwrds_spec
    endif
    if ( nwrds.le.0) then
      write(6,'(a,i8)')'interp_var: Invalid data record length ',nwrds
      call abort
    endif

    nplev = var%nlev_out
    if ( nplev.le.0) then
      write(6,'(a,i3)')'interp_var: Invalid number of pressure levels ',nplev
      call abort
    endif

    nlev = var%nlev
    if ( nlev.le.0) then
      write(6,'(a,i3)')'interp_var: Invalid number of atm model levels ',nlev
      call abort
    endif

    if ( allocated( data_lev ) )  deallocate( data_lev )
    if ( allocated( data_plev ) ) deallocate( data_plev )
    if ( allocated( coded_lev ) )   deallocate( coded_lev )
    if ( allocated( coded_plev ) )  deallocate( coded_plev )
    allocate( data_lev(nwrds,nlev), data_plev(nwrds,nplev) )
    allocate( plev_hPa(nplev), coded_lev(nlev), coded_plev(nplev) )

    !--- Space for a single grid of LNSP (log of surface pressure)
    if ( allocated( lnsp ) )  deallocate( lnsp )
    allocate( lnsp(nwrds) )

    !--- Populate the coordinate level arrays
    coded_lev (1:nlev)  = var%lev    (1:nlev)
    coded_plev(1:nplev) = var%lev_out(1:nplev)

    !--- Set use_alt_rec for the current variable true each time this routine is called
    var%use_alt_rec = .true.

    !--- Loop through all input records, starting from the first record
    !--- Each time the level reaches lev(nlev), interpolate
    curr_rec => var%rec
    lev_idx = 0
    ens_idx = 0
    first_ibuf(1:8) = -1
    READ_INPUT: do while ( associated(curr_rec) )
      if ( .not.associated(curr_rec%ibuf) ) then
        write(6,'(3a)')'interp_var: The internal ibuf label for --> ', &
          curr_rec%name,' <-- is not defined.'
        call print_cvar_t( var )
        call abort
      endif

      if (verbose.gt.10) then
        write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8,a,i5,3x,$)') &
          'interp_var: Reading  record ',curr_rec%ibuf(1:8),'  ndata=',curr_rec%ndata
        call time_print( curr_rec%time )
      endif

      !--- Count ensemble members (even if there is only one)
      if ( all( first_ibuf .eq. -1 ) ) then
        !--- This is the first time through the loop
        first_ibuf(1:8) = curr_rec%ibuf(1:8)
        ens_idx = 1
      else
        if ( all( first_ibuf(1:6) .eq. curr_rec%ibuf(1:6) ) ) then
          !--- The current record (actually just ibuf(1:6)) is identical to that
          !--- of the first record found for this variable
          !--- Assume this implies multiple ensemble members
          ens_idx = ens_idx + 1
        endif
      endif
      if (verbose.gt.10) write(6,'(a,i8)')'  ens_idx = ',ens_idx

      if ( curr_rec%ibuf(4) .eq. var%lev(1) ) then
        !--- This is the first record in the current set of levels
        lev_idx = 1
      else
        lev_idx = lev_idx + 1
      endif
      if (verbose.gt.10) write(6,'(a,i8)')'  lev_idx = ',lev_idx

      if ( curr_rec%interp_done ) then
        !--- This record has already been used for interpolation, skip
        curr_rec => curr_rec%next
        if (verbose.gt.10) then
          write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') &
            'interp_var: Skipping record ',curr_rec%ibuf(1:8)
        endif
        cycle READ_INPUT
      endif

      !--- Assign model level data to data_lev
      !--- First store the current level data in wrk, then assign this to data_lev
      !--- after the following conditional
      if ( var%data_in_mem ) then
        !--- Use data stored in memory
        if ( .not. associated( curr_rec%data ) ) then
          write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') &
            'interp_var: Missing data in record: ',curr_rec%ibuf(1:8)
          call print_cvar_t( var )
          write(6,'(a)')'Current record:'
          call crec_print( curr_rec )
          call abort
        endif
        ok = .true.
        if ( curr_rec%kind .eq. "SPEC" ) then
          if ( curr_rec%ndata .ne. nwrds_spec ) then
            ok = .false.
          endif
        else
          if ( curr_rec%ndata .ne. nwrds ) then
            ok = .false.
          endif
        endif
        if ( .not. ok ) then
          write(6,'(a)')'interp_var: Data record length mismatch.'
          write(6,'(2(a,i8))')'  Expected ',nwrds,' but found ',curr_rec%ndata
          call print_cvar_t( var )
          write(6,'(a)')'Current record:'
          call crec_print( curr_rec )
          call abort
        endif

        !--- Store the current level in wrk to be processed below
        if ( curr_rec%kind .eq. "SPEC" ) then
          !--- Store spectral coefficients
          wrk(1:nwrds_spec) = curr_rec%data(1:nwrds_spec)
        else
          !--- Store gridded values
          wrk(1:nwrds) = curr_rec%data(1:nwrds)
        endif

      else
        !--- Read the data from iutmp
        if ( var%iutmp .lt. 0 ) then
          !--- The tmp file containing the data is not attached
          write(6,'(3a)') &
            'interp_var: Temporary file for ',curr_rec%name,' is not attached.'
          call print_cvar_t( var )
          write(6,'(a)')'Current record:'
          call crec_print( curr_rec )
          call abort
        endif
        !--- Read the next record from the tmp file into the wrk array
        call getfld2(var%iutmp,wrk,-1,-1,-1,-1,ibuf,maxx,ok)
        if (.not.ok) then
          write(6,'(2a)') &
            'interp_var: Error reading temporary file ',trim(var%ftmp)
          call print_cvar_t( var )
          write(6,'(a)')'Current record:'
          call crec_print( curr_rec )
          call abort
        endif
        !--- Verify that we have the correct record
        if ( any(curr_rec%ibuf(1:8) .ne. ibuf(1:8)) ) then
          !--- The record read from the tmp file does not match the one in memory
          write(6,'(2a)')'Unexpected record read from tmp file ',trim(var%ftmp)
          write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') 'EXPECTED: ',curr_rec%ibuf(1:8)
          write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8)') '   FOUND: ',ibuf(1:8)
          call print_cvar_t( var )
          write(6,'(a)')'Current record:'
          call crec_print( curr_rec )
          call abort
        endif

      endif

      if (verbose.gt.10) then
        write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8,a,i3)') &
          'Assigning data_lev: ',curr_rec%ibuf(1:8),'  lev_idx = ',lev_idx
      endif

      if ( curr_rec%kind .eq. "SPEC" ) then
        !--- Convert the current level to a gaussian grid
        if ( allocated(wrka) ) deallocate( wrka )
        allocate( wrka( size(wrk) ) )
        call sp2gg(wrka, wrk, curr_rec%ibuf, 0)
        data_lev(1:nwrds,lev_idx) = wrka(1:nwrds)
        deallocate( wrka )

        !--- sp2gg will modify ibuf values appropriately for the output GRID record
        !--- Redefine kind for the current record to indicate a GRID record
        curr_rec%kind = "GRID"
      else
        data_lev(1:nwrds,lev_idx) = wrk(1:nwrds)
      endif

      !--- Interpolate when the last level in each set of levels is encountered
      if ( curr_rec%ibuf(4) .eq. var%lev(var%nlev) ) then
        !--- This is the last record in the current set of levels

        if (verbose.gt.10) then
          write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8,3x,$)') &
            'Interpolating: ',curr_rec%ibuf(1:8)
          call time_print( curr_rec%time )
        endif

        !--- Look for a surface pressure record that matches the
        !--- kind, size and time of that found in the data record
        n_matches = crec_find( lnsp_grid, matches, kind = curr_rec%ibuf(1), &
                                                   time = curr_rec%time, &
                                                  xsize = curr_rec%ibuf(5), &
                                                  ysize = curr_rec%ibuf(6) )
        if (n_matches.eq.1) then
          !--- A single surface pressure record matches
          curr_lnsp => matches(1)%rec
        else if (n_matches.gt.1) then
          !--- More than 1 surface pressure record matches
          !--- This can happen when multiple ensembles are processed
          if ( var%use_E ) then
            !--- There are multiple ensembles present
            !--- Assume the nth match corresponds with the nth ensemble member
            curr_lnsp => matches(ens_idx)%rec
          else
            !--- Otherwise use the first match
            curr_lnsp => matches(1)%rec
          endif
        else
          !--- No surface pressure record matches
          write(6,'(a)')'interp_var: Unable to find surface pressure for variable'
          call print_cvar_t( var )
          write(6,'(a)')'Current record:'
          call crec_print( curr_rec )
          call abort
        endif

        if ( .not. associated( curr_lnsp%data ) ) then
          write(6,'(a)')'interp_var: Missing lnsp data record for variable'
          call print_cvar_t( var )
          write(6,'(a)')'Current record:'
          call crec_print( curr_rec )
          write(6,'(a)')'Current lnsp:'
          call crec_print( curr_lnsp )
          call abort
        endif

        !--- Interpolate to pressure levels
        call et2pl(data_plev, curr_lnsp%data, data_lev, coded_plev, coded_lev, &
                    nplev, nlev, icoord, plid, nwrds)

        if ( var%data_in_mem ) then
          !--- Store the interpolate field in the alt_rec list
          xbuf(1:8) = curr_rec%ibuf(1:8)
          do idx=1,nplev
            xbuf(4) = coded_plev(idx)
            if (verbose.gt.10) then
              write(6,'(a,1x,a4,1x,i10,1x,a4,1x,5i8,3x,$)') &
                'Writing: ',xbuf(1:8)
              call time_print( curr_rec%time )
            endif
            call crec_append( var%alt_rec, curr_alt_rec, ibuf=xbuf, &
                              data=data_plev(:,idx), time=curr_rec%time )
            if (verbose.gt.10) then
              write(6,'(a,$)')'interp_var: Interpolated record '
              call crec_print( curr_alt_rec, 0 )
            endif
          enddo
        else
          !--- Otherwise write the interpolated field to alt_iutmp
          if ( var%alt_iutmp .lt. 0 ) then
            !--- This file is not been attached to a unit number, attach it
            var%alt_iutmp = newunit(200)
            open( var%alt_iutmp, file=trim(var%alt_ftmp), &
                  form='unformatted', iostat=ios)
            if (ios.ne.0) then
              write(6,'(2a)')'Error opening ',trim(var%alt_ftmp)
              call abort
            endif
            !--- Overwrite any existing data in this file
            rewind( var%alt_iutmp )
          endif
          ibuf(1:8) = curr_rec%ibuf(1:8)
          do idx=1,nplev
            ibuf(4) = coded_plev(idx)
            !--- Append to the internal alt_rec list but do not store data
            call crec_append(var%alt_rec, curr_alt_rec, ibuf=ibuf, time=curr_rec%time)
            call putfld2(var%alt_iutmp, data_plev(1,idx), ibuf, maxx)
            if (verbose.gt.10) then
              write(6,'(a,$)')'interp_var: Interpolated record '
              call crec_print( curr_alt_rec, 0 )
            endif
          enddo
        endif

        !--- Set the interp_done flag on all input data records from the current record
        !--- to the start of the list to indicate that they have all been used for
        !--- interpolation. This flag is used above to skip records and avoid
        !--- interpolating each set of levels more than once
        tmp_rec => curr_rec
        do while ( associated(tmp_rec) )
          if ( verbose.gt. 10) then
            write(6,'(a,$)')'interp_var: +++++ Marked as interpolated input data record'
            call crec_print(tmp_rec, 0)
          endif
          tmp_rec%interp_done = .true.
          tmp_rec => tmp_rec%prev
        enddo

      endif

      !--- The next record becomes the current record
      curr_rec => curr_rec%next

    enddo READ_INPUT

    !--- Clean up
    deallocate( lnsp, data_lev, data_plev )
    deallocate( plev_hPa, coded_lev, coded_plev )

  end subroutine interp_var

end subroutine proc_file

