module file_subs
  !--------------------------------------------------------------------------------
  ! File name related variables and subroutines.
  !
  ! Larry Solheim ...July 4, 2012
  !--------------------------------------------------------------------------------

  use strings, only : split_on_delim, tolower, toupper

  implicit none

  private
  public :: fin, nfin, parse_file_name
  public :: file_in_t

  !--- Derived type to hold info about input files
  type file_in_t
    character(len=256) :: name   !--- input file name
    integer :: unit              !--- unit number associated with this file
    logical :: remote            !--- file is local to cwd if remote=F
    character(len=10) :: ftype   !--- input file type (e.g. gs|ss|gz|gp|...)
    character(len=10) :: ib2_fmt !--- ibuf2 format (e.g. YYYYMM|YYYYMMDDHH|...)
    character(len=64) :: prefix  !--- the first underscore separated field in file name
    character(len=64) :: runid   !--- runid (determined from file name if possible)
    integer :: year=-1
    integer :: mon=-1
  end type file_in_t

  !--- Space for a list of input file names
  integer, parameter :: maxifile=2000
  type (file_in_t), save, dimension(maxifile) :: fin

  !--- The current number of files defined in fin
  integer :: nfin = 0

  contains

    subroutine parse_file_name(name_string, fin)
      !--- name_string will contain a file name, possibly followed
      !--- by a colon separated list of optional parameters

      use nccrip_params, only : runid, runid_from_file, runid_from_cmdl
      use nccrip_params, only : ftype, ftype_from_cmdl

      implicit none
      character*(*), intent(in)  :: name_string
      type (file_in_t), intent(out) :: fin

      !--- Local
      logical :: ok
      integer :: idx1, idx2, ios, ifld, nflds
      character(len=512) :: fname,strng, fld, flds(40)
      character(len=64)  :: prefix, file_runid
      character(len=10)  :: yfld, mfld
      character(len=512) :: local_ftype
      character(len=10)  :: ib2_fmt
      integer :: year, mon, yidx
      integer :: verbose = 0

      !--- Initialize
      year = -1
      mon  = -1
      local_ftype   = " "
      ib2_fmt = " "
      prefix  = " "
      file_runid   = " "

      !--- Ensure the input string is not blank
      if ( len_trim(name_string).le.0 ) then
        write(6,*)'parse_file_name: Empty input file name string.'
        call abort
      endif

      !--- Ensure the first colon separated field (if any) is not blank
      strng=" "
      strng=trim(adjustl(name_string))
      if (index(strng,':').eq.1) then
        !--- The string starts with a colon. No file name was provided.
        write(6,'(a,$)')"parse_file_name: Input file name is missing"
        if (len_trim(name_string).gt.0) then
          write(6,'(2a)')" from file name string: ",trim(name_string)
        else
          write(6,*)
        endif
        call abort
      endif

      if (verbose.gt.10) then
        write(6,*)'name_string = ',trim(name_string)
      endif

      !--- Break the input file name string into colon (:) separated fields
      flds(:) = " "
      call split_on_delim(flds,nflds,name_string,":")

      !--- The file name is always the first colon separated field
      fname = trim(adjustl(flds(1)))
      if ( len_trim(fname).le.0 ) then
        write(6,'(2a)')'parse_file_name: Missing file name.'
        call abort
      endif

      if (nflds.gt.1) then
        !--- Auxillary info is provided in colon separated fields
        do idx1=2,nflds
          fld = " "
          fld = adjustl(flds(idx1))
          if (verify(trim(fld),'0123456789') .eq. 0) then
            !--- This is a positive integer. Assume it is year or mon
            !--- Year must always come before mon
            if (year.lt.0) then
              !--- Assign year
              read(fld,*,iostat=ios)year
              if (year.lt.1) then
                write(6,'(a,i6,a)')" Invalid year = ",year, &
                  " supplied with input file name."
                write(6,'(2a)')"    ",trim(name_string)
                call xit("INIT_FILE_IN",-5)
              endif
            else if (mon.lt.0) then
              !--- Assign mon
              read(fld,*,iostat=ios)mon
              if (mon.lt.1 .or. mon.gt.12) then
                write(6,'(a,i5,a)')" Invalid month = ",mon, &
                  " supplied with input file name."
                write(6,'(2a)')"    ",trim(name_string)
                call xit("INIT_FILE_IN",-6)
              endif
            endif
            if (ios.ne.0) then
              write(6,*)"Error ",ios, &
                " reading internal file ",trim(fld)
              write(6,'(2a)')"    ",trim(name_string)
              call xit("INIT_FILE_IN",-7)
            endif
          else
            !--- This is not an integer. Assume it is ib2_fmt
            if (len_trim(ib2_fmt).le.0) then
              !--- Assign ib2_fmt
              !--- Ensure upper case for ib2_fmt
              call toupper(trim(fld),ib2_fmt)
              if ( (trim(adjustl(ib2_fmt)) .ne. "YYYY")       .and. &
                   (trim(adjustl(ib2_fmt)) .ne. "YYYYMM")     .and. &
                   (trim(adjustl(ib2_fmt)) .ne. "YYYYMMDD")   .and. &
                   (trim(adjustl(ib2_fmt)) .ne. "YYYYMMDDHH") .and. &
                   (trim(adjustl(ib2_fmt)) .ne. "MODEL")      .and. &
                   (trim(adjustl(ib2_fmt)) .ne. "OMODEL")     .and. &
                   (trim(adjustl(ib2_fmt)) .ne. "DOY")        .and. &
                   (trim(adjustl(ib2_fmt)) .ne. "RAW") ) then
                write(6,'(3a)')"Invalid ib2_fmt = ",trim(ib2_fmt), &
                  " supplied with input file name."
                write(6,'(2a)')"    ",trim(name_string)
                call xit("INIT_FILE_IN",-8)
              endif
            endif
          endif

        enddo
        if (year.ge.0 .and. mon.lt.0) then
          write(6,'(a,i6,a)')" year = ",year, &
            " was supplied with an input file name but not month"
          write(6,'(2a)')"    ",trim(name_string)
          mon = 1
        endif
      endif

      !--- Break the input file name into underscore separated fields
      flds(:) = " "
      call split_on_delim(flds,nflds,fname,"_")

      !--- The prefix is always field number 1
      prefix = trim(adjustl(flds(1)))

      !--- Determine file type from the file name, if possible
      if (nflds.gt.1) then
        !--- The input file name contains at least 1 underscore
        !--- Assume the last underscore separated field is the file type
        !--- but only if it is a known file type
        strng = " "
        strng = adjustl(flds(nflds))
        if (verbose.gt.10) then
          write(6,*)'parse_file_name: file_type ',trim(strng)
        endif
        if (len_trim(strng).gt.0) then
          call tolower(trim(strng),local_ftype)
        endif
        select case (local_ftype)
          !--- The following are all recognized file types
          case ("gs")
          case ("ss")
          case ("rs")
          case ("cp")
          case ("cm")
          case ("cs")
          case ("gz")
          case ("os")
          case ("gp")
          case ("xp")
          case ("dp")
          case ("ds")
          case ("dsd")
          case ("gp6")
          case ("an")
          case ("td")
          case ("ts")
          case default
            !--- rtd file types must be handled separately since they can have
            !--- various forms (e.g. rtd, rtd067, rtd068, ...)
            if ( local_ftype(1:3) .eq. "rtd" .and. &
                 len_trim(local_ftype) .le. 6 ) then
              !--- Assume this is a valid rtd file type
              !--- Note that the internal name for this file type is "rtd" regardless
              !--- of any additional suffix characters found in the input file name
              local_ftype = "rtd"
            else
              !--- Anything else is ignored
              local_ftype = " "
            endif
        end select
      endif

      !--- Extract year and mon from the input file name, if possible
      yidx = -1
      if (nflds.gt.1) then
        !--- We are looking for 2 adjacent fields of the form "1984_m06"
        !--- Search from the end of the string backward, accepting the first match
        do idx1=nflds,2,-1
          mfld = " "
          mfld = adjustl(flds(idx1))

          !--- The mon field must be exactly 3 chars long
          if (len_trim(mfld).ne.3) cycle

          yfld = " "
          yfld = adjustl(flds(idx1-1))

          !--- The year field must be no more than 6 chars long
          if (len_trim(yfld).gt.6) cycle

          !--- look for a field of the form m02 or M02
          if ( mfld(1:1).eq."m" .or. mfld(1:1).eq."M" ) then
            if (verify(mfld(2:3),'0123456789') .eq. 0) then
              !--- This is a match for the month field
              if (verify(trim(yfld),'0123456789') .eq. 0) then
                !--- The year field is an integer
                if (year.lt.0) then
                  !--- Assign year
                  read(yfld,*,iostat=ios)year
                  if (year.lt.0) then
                    write(6,'(a,i5,3a)') &
                      "parse_file_name: *** WARNING *** Invalid year = ",year, &
                      " found in input file name ",trim(fname),"   ...ignored"
                    mon  = -1
                    year = -1
                    cycle
                  endif
                  !--- Store the number of the field that contains the year
                  yidx = idx1-1
                endif
                if (mon.lt.0) then
                  !--- Assign mon
                  read(mfld(2:3),*,iostat=ios)mon
                  if (mon.lt.1 .or. mon.gt.12) then
                    write(6,'(a,i5,3a)') &
                      "parse_file_name: *** WARNING *** Invalid month = ",mon, &
                      " found in input file name ",trim(fname),"   ...ignored"
                    mon  = -1
                    year = -1
                    cycle
                  endif
                endif
              endif
            endif
          endif
        enddo
      endif

      !--- Assign file_runid, if possible
      if (mon.gt.0 .and. year.gt.0) then
        !--- An adjacent pair of fields of the form "YYYY_mMM" were found in the file name
        !--- Assume that the file_runid appears in the file name between the first field
        !--- and the field containing the year
        if (yidx.gt.0) then
          !--- yidx will be the field index of the field containing the year
          if (yidx.gt.2) then
            !--- There is at least 1 field between the first field
            !--- and the field containing the year
            file_runid = trim(adjustl(flds(2)))
            if (yidx.gt.3) then
              !--- More than 1 underscore separated field constitutes the file_runid
              do idx1=3,yidx-1
                file_runid = trim(file_runid)//"_"//trim(adjustl(flds(idx1)))
              enddo
            endif
          endif
        endif
      endif

      !--- Assign fin
      fin%name    = " "
      fin%name    = trim(fname)
      fin%unit    = -1
      fin%remote  = .false.
      if ( ftype_from_cmdl .and. len_trim(ftype).gt.0 ) then
        !--- Use the global value for ftype
        fin%ftype   = trim(ftype)
      else
        !--- Use the value determined from the file name, if any
        fin%ftype   = trim(local_ftype)
      endif
      fin%ib2_fmt = trim(ib2_fmt)
      fin%prefix  = trim(prefix)
      if (runid_from_cmdl) then
        !--- Use a user supplied value, if present
        fin%runid = trim(runid)
      else
        !--- Otherwise use the value determined from the file name, if any
        fin%runid = trim(file_runid)
        runid     = trim(file_runid)
        runid_from_file = .true.
      endif
      fin%year    = year
      fin%mon     = mon

      if (verbose.gt.10) then
        write(6,*)"fin%name    = ",trim(fin%name)
        write(6,*)"fin%unit    = ",fin%unit
        write(6,*)"fin%remote  = ",fin%remote
        write(6,*)"fin%ftype   = ",trim(fin%ftype)
        write(6,*)"fin%ib2_fmt = ",trim(fin%ib2_fmt)
        write(6,*)"fin%prefix  = ",trim(fin%prefix)
        write(6,*)"fin%runid   = ",trim(fin%runid)
        write(6,*)"fin%year    = ",fin%year
        write(6,*)"fin%mon     = ",fin%mon
      endif

    end subroutine parse_file_name

end module file_subs

