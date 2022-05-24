      module ud_time

      use misc_param

      implicit none

c This may need to be redefined as either "4" or "8" on different machines
#ifndef PTR_KIND
#  define PTR_KIND 8
#endif

      logical :: ud_init = .false.
      character(len=512) :: ud_dat

      external UTMAKE, UTOPEN, UTDEC,UTORIGIN, UTCALTIME, UTTIME, utfree

#include "udunits.inc"

      contains

      subroutine date_from_time(time_units,time_calendar,time_value,
     &                          year,mon,day,hour,min,sec)
c***********************************************************************
c Determine year, month, day, hour, minute, second
c from a time value read from a CF compliant netcdf file
c
c Input:
c   character*(*) time_units    ...units (e.g. days since 1850-1-1)
c   character*(*) time_calendar ...calendar type (e.g. 365_day)
c   double precision time_value ...the time read from the netcdf file
c
c Output:
c   year (integer) ...year (>0) corresponding to input time value
c   mon  (integer) ...month (1-12) corresponding to input time value
c   day  (integer) ...day of the month (1-31)
c   hour (integer) ...hour of the day (0-24)
c   min  (integer) ...minute of the hour (0-60)
c   sec  (integer) ...second of the minute (0-60)
c***********************************************************************
        implicit none
        integer :: year,mon,day,hour,min,sec
        character(*) :: time_units, time_calendar
        real*8 :: time_value

        !--- local
        integer :: i, k, ios, verbose=1
        character(len=4096) :: strng
        integer :: oyear,omon,oday,ohour,omin,osec
        integer(PTR_KIND) :: ret, unit_t
        real :: rsec
        real*8 :: dday, peryear, dsec, days1, days2, days3

        !--- 365 day calendar
        !--- number of days since Jan 1 0:0:0 to the start of each month
        integer, save, dimension(12) :: som_365 =
     &  (/ 0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334 /)

        !--- number of days since Jan 1 0:0:0 to the end of each month
        integer, save, dimension(12) :: eom_365 =
     &  (/ 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 365 /)

        !--- number of days in each month
        integer, save, dimension(12) :: dpm_365 =
     &  (/ 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 /)

        !--- 360 day calendar
        !--- number of days since Jan 1 0:0:0 to the start of each month
        integer, save, dimension(12) :: som_360 =
     &  (/ 0, 30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330 /)

        !--- number of days since Jan 1 0:0:0 to the end of each month
        integer, save, dimension(12) :: eom_360 =
     &  (/ 30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330, 360 /)

        !--- number of days in each month
        integer, save, dimension(12) :: dpm_360 =
     &  (/ 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30 /)


        if (.not.ud_init) then
!--- Initialize udunits
          if ( len_trim(udunits_data_path).gt.0 ) then
            ud_dat=trim(udunits_data_path)
          else if (len_trim(ccrnsrc).gt.0 ) then
            ud_dat=trim(ccrnsrc) //
     &            '/ccc2nc_dir/lib/udunits/etc/udunits.dat'
          else
            write(6,*)
     & "date_from_time: Environment variable UDUNITS_DATA is undefined"
            call xit("DATE_FROM_TIME",-1)
          endif
          ret = utopen(trim(ud_dat))
          if (ret.ne.0) then
            write(6,*)'date_from_time: Cannot open udunits package'
            call xit("DATE_FROM_TIME",-2)
          endif
          ud_init = .true.
          if (verbose.gt.1) then
            write(6,*)'UDUNITS initialized'
          endif
        endif

        !--- Determine y/m/d/h/m/s of the time origin from time_units
        unit_t = utmake()
        ret = utdec(trim(time_units),unit_t)
        if (ret .ne. 0) then
          write(6,*)'date_from_time: Unrecognized time units ',
     &      trim(time_units)
          call xit("DATE_FROM_TIME",-1)
        endif
        ret = utorigin(unit_t)
        if (ret .ne. 1) then
          write(6,*)'no time origin in file'
          call xit("DATE_FROM_TIME",-1)
        endif
        ret = utcaltime(0.d0,unit_t,oyear,omon,oday,ohour,omin,rsec)
        osec = rsec
        if (osec > 60) osec = 0  ! error in utcaltime??
        if (ret.ne.0) then
          write(6,*)'error calculating time in utcaltime'
          call xit("DATE_FROM_TIME",-1)
        endif
        if (verbose.gt.5) then
          write(6,'(a,6i6)')'Time origin y,m,d,h,m,s: ',
     &      oyear,omon,oday,ohour,omin,osec
        endif

        call tolower(time_calendar,strng)
        strng=adjustl(strng)

        !--- Remove any NULLs from this string
        do i=1,len(strng)
          if (strng(i:i).eq.char(0)) strng(i:i)=" "
        enddo

        if (verbose.gt.10) then
          write(6,*)'calander: ',trim(strng)
          write(6,*)'time_units: ',trim(time_units)
        endif

        if (trim(strng) .eq. "gregorian" .or.
     &      trim(strng) .eq. "standard" .or.
     &      trim(strng) .eq. "proleptic_gregorian" .or.
     &      len_trim(strng).le.0) then
          !--- Mixed Gregorian/Julian calendar
          !--- This is the default when time_calendar is blank
          if (verbose.gt.10) then
            write(6,*)'time_value = ',time_value
            write(6,*)'time_value: ',
     &        time_value,kind(time_value),kind(0.d0)
            write(6,*)'    unit_t: ',unit_t,kind(unit_t),kind(0)
            write(6,*)'      year: ',year,kind(year),kind(0)
            write(6,*)'       mon: ',mon,kind(mon),kind(0)
            write(6,*)'       day: ',day,kind(day),kind(0)
            write(6,*)'      hour: ',hour,kind(hour),kind(0)
            write(6,*)'       min: ',min,kind(min),kind(0)
            write(6,*)'      rsec: ',rsec,kind(rsec),kind(0.0)
          endif

          ret = utcaltime(time_value,unit_t,year,mon,day,hour,min,rsec)
          if (ret.ne.0) then
            write(6,*)'error calculating time in utcaltime'
            call xit("DATE_FROM_TIME",-1)
          endif
          sec = rsec
          if (sec > 60) sec = 0  ! error in utcaltime??

        else if (trim(strng) .eq. "julian") then
          write(6,*)'date_from_time: Calendar attribute ',
     &      trim(time_calendar),' is not yet implimented'
          call xit("DATE_FROM_TIME",-1)

        else if (trim(strng) .eq. "none") then
          !--- The time is fixed at that specified by time_units

          !--- Decode the time_units string (e,g, days since 1850-1-1)
          !--- here so that an origin year=0 is allowed (e.g. 0000-01-01)
          call decode_time_units(time_units,
     &                           oyear,omon,oday,ohour,omin,rsec)
          year = oyear
          mon  = omon
          day  = oday
          hour = ohour
          min  = omin
          sec  = osec

        else
          !--- Assume the calendar type is one of: 360_day, 365_day, 366_day

          !--- Decode the time_units string (e,g, days since 1850-1-1)
          !--- here so that an origin year=0 is allowed (e.g. 0000-01-01)
          call decode_time_units(time_units,
     &                           oyear,omon,oday,ohour,omin,rsec)

          if (verbose.gt.10) then
            write(6,'(a,6i6)')'origin:        y,m,d,h,m,s ',
     &        oyear, omon, oday, ohour, omin, osec
          endif

          !--- Determine the number of days since the start of oyear
          !--- to the date of origin
          !--- This is not zero unless the origin is the start of the year
          call days_since(0, days1, time_calendar, oyear,
     &                       oyear, omon, oday, ohour, omin, osec)

          !--- Convert time_value to units of days
          call tolower(time_units,strng)
          strng=adjustl(strng)
          if (strng(1:3) .eq. "day") then
            !--- units are already days
            days2 = time_value
          else if (strng(1:4) .eq. "hour") then
            !--- convert hours to days
            days2 = time_value/24.d0
          else if (strng(1:3) .eq. "min") then
            !--- convert minutes to days
            days2 = time_value/1440.d0
          else if (strng(1:3) .eq. "sec") then
            !--- convert seconds to days
            days2 = time_value/86400.d0
          else
            write(6,*)'date_from_time: Invalid time units ',trim(strng)
            call xit("DATE_FROM_TIME",-1)
          endif

          !--- Determine the date (y,m,d,h,m,s) as days since the start of oyear
          days3 = days1 + days2
          call days_since(1, days3, time_calendar, oyear,
     &                       year, mon, day, hour, min, sec)

          if (verbose.gt.10) then
            write(6,*)'    days1 = ',days1
            write(6,*)'    days2 = ',days2
            write(6,*)'    days3 = ',days3
          endif

        endif

        !--- Clean up
c        call utfree(unit_t)

      contains

        subroutine decode_time_units(time_units,
     &                oyear,omon,oday,ohour,omin,rsec)
          character(*) :: time_units
          integer :: oyear,omon,oday,ohour,omin
          real :: rsec

          !--- local
          integer :: i,k,ios,osec
          character(len=4096) :: strng
          character(len=48) :: field
          character(len=10) :: int10
          logical :: last

          !--- Decode the time_units string (e,g, days since 1850-1-1)
          !--- here so that an origin year=0 is allowed (e.g. 0000-01-01)
          oyear=-999
          omon=-999
          oday=-999
          ohour=-999
          omin=-999
          osec=-999
          rsec=0.0
          strng=adjustl(time_units)
          i=index(strng,' ')
          do while (i.gt.1)
            !--- This relies on the date and time field being of the form
            !--- Y-M-D and H-M-S.
            !--- This will fail when a date or time field does not contain the '-' char
            k=index(strng(1:i),'-')
            if (k.gt.0) then
              !--- This is (should be) the date as Y-M-D or time as H-M-S
              field=' '
              field=trim(strng(1:i))
              last=.false.
              do while (len_trim(field).gt.0)
                int10=' '
                int10=field(1:k-1)
                if (oyear.eq.-999) then
                  read(int10,*,iostat=ios)oyear
                else if (omon.eq.-999) then
                  read(int10,*,iostat=ios)omon
                  if (omon.lt.1.or.omon.gt.12) then
                    write(6,*)'Month = ',omon,' is out of range.'
                    call xit("DECODE_TIME_UNITS",-1)
                  endif
                else if (oday.eq.-999) then
                  read(int10,*,iostat=ios)oday
                  if (oday.lt.1.or.oday.gt.31) then
                    write(6,*)'Day = ',oday,' is out of range.'
                    call xit("DECODE_TIME_UNITS",-2)
                  endif
                else if (ohour.eq.-999) then
                  read(int10,*,iostat=ios)ohour
                  if (ohour.lt.0.or.ohour.gt.60) then
                    write(6,*)'Hour = ',ohour,' is out of range.'
                    call xit("DECODE_TIME_UNITS",-3)
                  endif
                else if (omin.eq.-999) then
                  read(int10,*,iostat=ios)omin
                  if (omin.lt.0.or.omin.gt.60) then
                    write(6,*)'Minute = ',omin,' is out of range.'
                    call xit("DECODE_TIME_UNITS",-4)
                  endif
                else if (osec.eq.-999) then
                  read(int10,*,iostat=ios)osec
                  rsec=osec
                  if (osec.lt.0.or.osec.gt.60) then
                    write(6,*)'Second = ',osec,' is out of range.'
                    call xit("DECODE_TIME_UNITS",-5)
                  endif
                endif
                if (ios.ne.0) then
                  !--- This will trap everything else
                  write(6,*)'Error ',ios,
     &              ' reading internal file ',trim(int10)
                  call xit("DECODE_TIME_UNITS",-6)
                endif
                if (last) exit
                field=field(k+1:len(field))
                k=index(field,'-')
                if (k.eq.0) then
                  k=len_trim(field)+1
                  last=.true.
                endif
              enddo
            endif
            strng=strng(i+1:len(strng))
            strng=adjustl(strng)
            i=index(strng,' ')
          enddo

          !--- Set default values
          if (oyear.eq.-999) oyear=0
          if (omon .eq.-999)  omon=1
          if (oday .eq.-999)  oday=1
          if (ohour.eq.-999) ohour=0
          if (omin .eq.-999)  omin=0

        end subroutine decode_time_units

        subroutine days_since(mode, time_value, time_calendar, oyear,
     &                        year, mon, day, hour, min, sec)
          !--- if mode == 0 then
          !---   Given a calendar type, an origin year and a date determine
          !---   the number of days since the start of the origin year
          !--- if mode === 1 then
          !---   Given a calendar type, and origin year and single time value
          !---   determine the date (year, mon, day, hour, min, sec)
          character(*) :: time_calendar
          integer :: mode, oyear
          integer :: year, mon, day, hour, min, sec
          real*8 :: time_value

          !--- local
          integer :: i
          real*8 :: dsec, dmin, dhour, dday
          character(len=4096) :: strng
          real*8 :: som(12), days_peryear
          integer :: dpm(12)

          if (mode.lt.0 .or. mode.gt.1) then
            write(6,*)'days_since: mode = ',mode,' is out of range.'
            call xit("DAYS_SINCE",-1)
          endif

          strng=' '
          call tolower(time_calendar,strng)
          strng=adjustl(strng)

          !--- Remove any NULLs from this string
          do i=1,len(strng)
            if (strng(i:i).eq.char(0)) strng(i:i)=" "
          enddo

          !--- Determine appropriate values for the start of month
          !--- array according to the type of calendar
          if ( trim(strng) .eq. "noleap" .or.
     &         trim(strng) .eq. "365_day" ) then
            !--- 365 days in every year
            days_peryear=3.65d2
            !--- number of days since Jan 1 0:0:0 to the start of each month
            som(1:12)=(/ 0.d0,  31.d0,  59.d0,  90.d0, 120.d0, 151.d0,
     &                 181.d0, 212.d0, 243.d0, 273.d0, 304.d0, 334.d0 /)
            !--- number of days in each month
            dpm(1:12) =
     &        (/ 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 /)
          else if ( trim(strng) .eq. "all_leap" .or.
     &              trim(strng) .eq. "366_day" ) then
            !--- 366 days in every year
            days_peryear=3.66d2
            !--- number of days since Jan 1 0:0:0 to the start of each month
            som(1:12)=(/ 0.d0,  31.d0,  60.d0,  91.d0, 121.d0, 152.d0,
     &                 182.d0, 213.d0, 244.d0, 274.d0, 305.d0, 335.d0 /)
            !--- number of days in each month
            dpm(1:12) =
     &        (/ 31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 /)
          else if ( trim(strng) .eq. "360_day" ) then
            !--- 360 days in every year
            days_peryear=3.60d2
            !--- number of days since Jan 1 0:0:0 to the start of each month
            som(1:12)=(/ 0.d0,  30.d0,  60.d0,  90.d0, 120.d0, 150.d0,
     &                 180.d0, 210.d0, 240.d0, 270.d0, 300.d0, 330.d0 /)
            !--- number of days in each month
            dpm(1:12) =
     &        (/ 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30 /)
          else
            write(6,*)'days_since: Invalid calendar ',
     &                trim(time_calendar)
            call xit("DAYS_SINCE",-2)
          endif

          if (mode.eq.0) then
            !--- Calculate the number of days since the start of oyear

            !--- Validate the input date
            if (sec.lt.0 .or. sec.gt.60) then
              write(6,*)'days_since: sec = ',sec,' is out of range.'
              call xit("DAYS_SINCE",-3)
            endif
            if (min.lt.0 .or. min.gt.60) then
              write(6,*)'days_since: min = ',min,' is out of range.'
              call xit("DAYS_SINCE",-4)
            endif
            if (hour.lt.0 .or. hour.gt.24) then
              write(6,*)'days_since: hour = ',hour,' is out of range.'
              call xit("DAYS_SINCE",-5)
            endif
            if (day.lt.1 .or. day.gt.31) then
              write(6,*)'days_since: day = ',day,' is out of range.'
              call xit("DAYS_SINCE",-6)
            endif
            if (mon.lt.1 .or. mon.gt.12) then
              write(6,*)'days_since: mon = ',mon,' is out of range.'
              call xit("DAYS_SINCE",-7)
            endif
            if (year.lt.0) then
              write(6,*)'days_since: year = ',year,' is out of range.'
              call xit("DAYS_SINCE",-8)
            endif

            dmin = min + dble(sec)/60.d0
            dhour = hour + dmin/60.d0
            dday = day - 1 + dhour/24.d0
            time_value = days_peryear*(year-oyear) + som(mon) + dday

          else
            !--- Return the date (ie year, mon, day, hour, min, sec)
            !--- Assume that the time_value is days since the start of oyear

            !--- The current year
            year = oyear + time_value/days_peryear
            !--- set dday to day of the current year
            dday = time_value -
     &             int(time_value/days_peryear)*days_peryear
            !--- The current month
            mon = 0
            do i=1,11
              if (dday.ge.som(i) .and. dday.lt.som(i+1)) then
                mon=i
                exit
              endif
            enddo
            if (mon.eq.0) then
             if (dday.ge.som(12) .and. dday.lt.days_peryear) then
                mon=12
              endif
            endif
            if (mon.lt.1 .or. mon.gt.12) then
              write(6,*)'days_since: mon is out of range. mon=',mon
              call xit("DAYS_SINCE",-9)
            endif
            !--- The current day of the month
            day = 1 + int(dday-som(mon))
            !--- dsec is the number of seconds in the current day
            dsec = (dday - int(dday)) * 86400.d0

            if (dsec .lt. 0.5d0) then
              !--- Set to the start of the current day
              hour=0
              min=0
              sec=0
            else if (dsec .gt. 86399.5d0) then
              !--- Increment the day
              day=day+1
              if ( day .gt. dpm(mon) ) then
                day = 1
                mon = mon+1
                if (mon.gt.12) then
                  mon = 1
                  year = year+1
                endif
              endif
              hour=0
              min=0
              sec=0
            else
              !--- Otherwise evaluate to the nearest second
              hour = dsec/3600.d0
              min = (dsec - hour*3600.d0)/60.d0
              sec = dsec - hour*3600.d0 - min*60.d0
            endif
          endif

        end subroutine days_since

      end subroutine date_from_time

      end module ud_time

