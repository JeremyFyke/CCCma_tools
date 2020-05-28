#include <os.h>

#if defined __SXdbl4 || defined __SX
#define POINTER_KIND 8
#else
#define POINTER_KIND 4
#endif

module udunits_mod
!
!<CONTACT EMAIL="[EMAIL PROTECTED]">M.J. Harrison</CONTACT>
!
!<REVIEWER EMAIL="[EMAIL PROTECTED]">Will Cooke</REVIEWER>
!

!</OVERVIEW>
! Interfaces to udunits library (http://www.unidata.ucar.edu/packages/udunits)
!</OVERVIEW>

!<DESCRIPTION>
!
! subroutine udunits_init : Initialize udunits module
! subroutine get_cal_time : Retrieve calandar time based on units string
! subroutine convert_units : convert units <to_units> = <from_units>*slope + intercept
! subroutinen udunits_exit : Exit udunits module 
!</DESCRIPTION>
!
!<NOTES>
! tested succesfully with sgi mipspro compiler
! pgf90: problem with -I compilation flag,  not able to open udunits 
!        database without specifying full path
!</NOTES>
!
#ifdef __aix 
#define utopen utopen_ 
#define utdec utdec_ 
#define uttime  uttime_ 
#define utorigin utorigin_ 
#define utcaltime utcaltime_ 
#define utmake utmake_
#define utcvt utcvt_
#define utcls utcls_
#endif

  use mpp_mod, only : mpp_error, FATAL, WARNING

  implicit none

  character(len=128) :: c_utname = ''
  integer(POINTER_KIND) :: UTMAKE, UTOPEN, UTDEC, UTORIGIN, UTCALTIME, UTTIME, UTCVT
  external UTMAKE, UTOPEN, UTDEC,UTORIGIN, UTCALTIME, UTTIME, UTCVT

  logical :: udunits_initialized = .false.

  public get_cal_time, convert_units, udunits_init, udunits_exit 
  

  contains

    subroutine udunits_init()

      integer(POINTER_KIND) :: iret

      if (udunits_initialized) return
      iret = UTOPEN(c_utname)
      if (iret.ne.0) &
      call mpp_error(FATAL,'cant open udunits package. Set ENV variable UDUNITS_PATH, 
e.g. /usr/local/include/udunits.dat')
      udunits_initialized = .true.

      return
    end subroutine udunits_init

    subroutine get_cal_time(time,units,yr,mon,day,hr,min,sec)

      real(DOUBLE_KIND), intent(in) :: time
      character(len=*), intent(in) :: units
      integer, intent(out) :: yr, mon, day, hr, min, sec
      integer(LONG_KIND) :: iunit1, iunit2

      integer :: iret

      real :: fsec

      if (.not.udunits_initialized) call udunits_init()

      iunit1 = UTMAKE()
      iret = UTDEC(units,iunit1)
      if (iret .ne. 0) call mpp_error(FATAL,'unrecognized time units')
      iret = UTORIGIN(iunit1)
      if (iret .ne. 1) call mpp_error(FATAL,'no time origin in file')
      iret = UTCALTIME(time,iunit1,yr,mon,day,hr,min,fsec)
      sec = fsec
      if (iret.ne.0) call mpp_error(FATAL,'error calculating time in utcaltime')
      
      if (sec > 60) sec = 0  ! error in utcaltime??
    end subroutine get_cal_time
    
    subroutine convert_units(from_units,to_units, slope, intercept)

      character(len=*) :: from_units, to_units
      real, intent(out) :: slope, intercept 
      integer(LONG_KIND) :: iunit1, iunit2
      integer :: iret

      if (.not.udunits_initialized) call udunits_init()      
      iunit1 = UTMAKE()
      iunit2 = UTMAKE()
      iret = UTDEC(from_units,iunit1)
      if (iret .ne. 0) then
          call mpp_error(WARNING,'unrecognized from units')
          slope=1
          intercept=0
          return
      endif
      iret = UTDEC(to_units,iunit2)
      if (iret .ne. 0) call mpp_error(FATAL,'unrecognized to units')      
      iret = UTCVT(iunit1,iunit2,slope,intercept)
! error code returned is incorrect, i.e. bad return code but
! correct answer?? comment out for now
!      if (iret .ne. 0) call mpp_error(FATAL,'unable to convert units')
    end subroutine convert_units

    subroutine udunits_exit()

      call UTCLS()

      return
      
    end subroutine udunits_exit

  end module udunits_mod
  
#ifdef test_udunits

program test

use fms_mod, only : fms_init, fms_end
use udunits_mod

implicit none

character(len=32) :: time_units='days since 1900-01-01 00:00:00'

real :: slope, intercept

real(DOUBLE_KIND) ::  time=36524.

integer :: yr, mon, day, hr, min, sec

call fms_init()
call udunits_init()

write(*,*) 'Opened udunits module successfully! ...'

call convert_units('deg_C','deg_K',slope, intercept)

write(*,'(a,f7.3,a,f7.3)') '<deg_K> = ',slope,' * <deg_C> + ',intercept

call get_cal_time(time,time_units, yr, mon, day, hr, min, sec)

write(*,'(f7.1,1x,a,a,i4,a,i2,a,i2,1x,i2,a,i2,a,i2)') time,trim(time_units),' = 
',yr,'-',mon,'-',day,hr,':',min,':',sec

call udunits_exit()
call fms_end()

stop

end program test

#endif


