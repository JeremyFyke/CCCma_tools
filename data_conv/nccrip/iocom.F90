module iocom

    !--- ibuf/abuf word size
    !--- integer, parameter :: ibSz = 8

    !--- Buffer and work space used by CCCma io routines
    integer, parameter :: maxx=8392704  !---2049x4096
    real               :: wrk(maxx)
    integer            :: ibuf(8)
    integer            :: idat(2*maxx)
    common /icom/ ibuf, idat

    !--- Alternate buffer and work array
    real               :: awrk(maxx)
    integer            :: abuf(8)
    integer            :: adat(2*maxx)
    common /acom/ abuf, adat

end module iocom
