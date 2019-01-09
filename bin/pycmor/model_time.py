#!/usr/bin/python/
'''
Module to compute elapsed times and dates for labelling CCCma model output.

Allowed CF-compliant calendar types are listed in:
    http://cfconventions.org/Data/cf-conventions/cf-conventions-1.7/cf-conventions.html#calendar

JA, Jan 2019
'''

import numpy as np
import calendar as cal

# Define constants that set how many seconds per day, days per month, etc.

hpd = 24.           # hours per day
mph = 60.           # minutes per hour
spm = 60.           # seconds per minute
mpd = mph*hpd       # minutes per day
#spd = 86400.        # seconds per day
spd = spm*mph*hpd   # seconds per day
sph = spm*mph       # seconds per hour


# dr = date dict corresponding to the zero time. 
# Also defines the allowed time fields. 
# DO NOT CHANGE THIS. Functions below assume it has the value given. 
dr = {'year' : 0, 'month' : 1, 'day' : 1, 'hour' : 0, 'minute' : 0, 'second' : 0}

date_order = ['year', 'month', 'day', 'hour', 'minute', 'second']

valid_calendars = ['gregorian', 'standard', 'proleptic_gregorian', 'julian', 
                   'noleap', '365_day', 
                   'all_leap', '366_day',
                   '360_day',
                   'none'
                   ]

def calendar_check(calendar):
    assert isinstance(calendar, str), 'Calendar should be string'
    # check that calendar is one of the valid types
    assert calendar in valid_calendars, 'Unknown calendar type: ' + calendar
    
def get_dpm(calendar):
    '''
    Return array giving number of days per month for a given calendar type.    
    '''
    calendar_check(calendar)   
    if      calendar in ['gregorian', 'standard', 'proleptic_gregorian', 'julian',
                         'noleap', '365_day']:
        dpm = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        
    elif    calendar in ['all_leap', '366_day']:
        dpm = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

    elif    calendar in ['360_day']:
        dpm = 30*np.ones(12)
        
    elif    calendar in ['none']:
        # Appropriate for model runs that simulate a fixed time of year.
        # (See http://cfconventions.org/Data/cf-conventions/cf-conventions-1.7/cf-conventions.html#calendar)
        # Not sure what value of dpm would be useful here, if any.
        # Specifying dpm = [30], say, means that each "year" has 30 days and "month" is always 1. 
        # Specifying dpm = 30*np.ones( some big enough number ) means that each "month" has 30 days and "year" is always 1. 
        dpm = [30]
        #dpm = 30*np.ones(1000)

    else:
        assert False, 'Unknown calendar type: ' + calendar

    return np.array(dpm)

def has_leap_years(calendar):
    '''
    Return True if the calendar type has leap years
    '''
    calendar_check(calendar)
    return calendar in ['gregorian', 'standard', 'proleptic_gregorian', 'julian']

def is_leap_year(y, calendar):
    '''
    Return True if year 'y' is a leap year, otherwise False.
    '''
    calendar_check(calendar)
    y = int(y)
    if      calendar in ['gregorian', 'standard', 'proleptic_gregorian']:
        if True:
            return cal.isleap(y)
            '''
            The python calendar module ('cal' here) assumes the Gregorian calendar. 
            From https://docs.python.org/2/library/calendar.html, accessed 8 Jan 2019:

                Most of these functions and classes rely on the datetime module which uses an idealized calendar, 
                the current Gregorian calendar indefinitely extended in both directions. This matches the definition 
                of the "proleptic Gregorian" calendar in Dershowitz and Reingold's book "Calendrical Calculations", 
                where it's the base calendar for all computations.
            '''
        else:
            # Probably better to use calendar.isleap() instead. Although its results seem to agree with this code. 
            # But better to rely on a standard function vetted by many users.
            
            if      np.mod(y,400) == 0: return True
            elif    np.mod(y,100) == 0: return False
            elif    np.mod(y,4) == 0:   return True
            else:   return False

    elif    calendar in ['julian']:
        '''
        Julian calendar is like Gregorian except in the definition of leap years. 
        https://en.wikipedia.org/wiki/Julian_calendar, accessed 8 Jan 2019:
        
            The Gregorian calendar has the same months and month lengths as the Julian calendar, but, 
            in the Gregorian calendar, year numbers evenly divisible by 100 are not leap years, except 
            that those evenly divisible by 400 remain leap years.
            
        Also useful:
            https://www.tondering.dk/claus/cal/julian.php    
            
        Google reveals some python modules that could be useful (although I haven't used them yet):
            https://pypi.org/project/jdcal/
                convert between Gregorian calendar dates and julian days
                seems to be bundled with anaconda
            https://pypi.org/project/convertdate/
                convert between Gregorian dates and other calendar systems
        '''
        assert y > 5    
        # prior to year 8, leap years are every 3 years, except for a gap. 
        # could allow them here, but would it ever be needed?
        # See https://www.tondering.dk/claus/cal/julian.php

        if      np.mod(y,4) == 0:   return True
        else:   return False

    else:
        return False

def date_check(d):
    assert isinstance(d, dict)
    for s in d: assert s in dr
    for s in dr: 
        if s not in d: d[s] = dr[s]

def date_print(d, return_str=False):
    '''
    Pretty print of date dict.
    '''
    date_check(d)
    #d_fmt = {s : '%g' for s in date_order}
    d_fmt = {s : '%.2i' for s in date_order}
    d_fmt['year'] = '%.4i'
    l = [str(str('%s : ' + d_fmt[s]) % (s, d[s])) for s in date_order]
    w = ', '.join(l)
    if return_str:
        return w
    else:
        print w

def date2time(d, calendar, t_units='days'):
    '''
    Convert date, given in dict 'd', to monotonic time.
    Here "monotonic time" refers to the time elapsed since a reference time.

    The monotonic time takes year zero of the date dict, 'd', as the reference time. 
    Hence time zero corresponds to
        {'year' : 0, 'month' : 1, 'day' : 1, 'hour' : 0, 'minute' : 0, 'second' : 0}
    i.e. day=1 of year=0, NOT day=0, gives time zero. 
    hour=0 refers to midnight (i.e. 12am).
    minute=0 is the first minute of an hour, e.g. 1:00am. 
    In other words: 
    - hour-minute-second follows the usual timekeeping convention.
    - reference year is arbitrary and so we choose zero.
    - month,day follow the usual convention that first values in a year are 1,1 (rather than 0,0).
    
    To compute monotonic time relative to an arbitrary reference time, call this 
    function for that reference time as well, and then difference the results.
    
    Different calendar types can be accounted for by changing dpm (days per month). 
    Leap years, if present, are handled by using the 365-day calendar to do the calculation 
    and then applying a correction to account for the extra days due to leap years.
    '''
    date_check(d)
    calendar_check(calendar)
    
    # Days per month
    dpm = get_dpm(calendar)
    # Day of year (sum of dpm to get cumulative days in year for each month)
    doy = np.array( [ dpm[:m].sum() for m in range(len(dpm)) ] )
    # Days per year
    dpy = sum(dpm)
    
    use_leap_years = has_leap_years(calendar)
    leap_year_correction = 0 # number of days to add to t_day due to leap years (will remain zero if there are no leap years)
    if use_leap_years:
        # leap_years = number of leap years that have occurred from the reference year until the year before the current year
        #leap_years = np.array( [ y for y in np.arange(dr['year'], d['year']) if cal.isleap(y) ] )
        leap_years = np.array( [ y for y in np.arange(dr['year'], d['year']) if is_leap_year(y, calendar) ] )
 
        if not True:
            print
            print 'leap years in range:' 
            print leap_years
            print len(leap_years)
            print

        #if cal.isleap(d['year']):
        if is_leap_year(d['year'], calendar):
            # If current year is a leap year, redefine dpm & doy accordingly.
            assert dpm[1] == 28
            dpm[1] += 1
            # Day of year (sum of dpm to get cumulative days in year for each month)
            doy = np.array( [ dpm[:m].sum() for m in range(len(dpm)) ] )
            # do NOT redefine dpy at this point! Only doy needs to be redefined.
        leap_year_correction = len(leap_years)
    
    t_day = d['year']*dpy + doy[ d['month']-1 ] + ( d['day'] - 1 ) + d['hour']/hpd + d['minute']/mpd + d['second']/spd + leap_year_correction
    
    if not True:
        print
        date_print(d)
        print t_day
    
    if      t_units in ['days', 'd']: 
        return t_day
    elif    t_units in ['s']:   
        return t_day*spd
    else:   
        assert False, 'Unrecognized units: ' + t_units
    
def time2date(t, calendar, t_units='days'):
    '''
    Inverse of date2time().
    't' is in days unless other units are given.
    '''
    assert isinstance(t, (int, float))
    calendar_check(calendar)
    
    # Days per month
    dpm = get_dpm(calendar)
    # Day of year (sum of dpm to get cumulative days in year for each month)
    doy = np.array( [ dpm[:m].sum() for m in range(len(dpm)) ] )
    # Days per year
    dpy = sum(dpm)

    if      t_units in ['days', 'd']: 
        pass
    elif    t_units in ['s']:   
        t /= spd    # convert seconds to days
    else:   
        assert False, 'Unrecognized units: ' + t_units

    d = {}
        
    d['year'], day = np.divmod(t, dpy)
    #print d['year'], day

    use_leap_years = has_leap_years(calendar)
    if use_leap_years:
        years = np.arange(dr['year'], d['year']+1)
        y = np.ones(len(years))
        y.shape = (len(y),1)
        nm = len(dpm)
        dpm.shape = (1,nm)
        dpmy = y*dpm
        #leap_years = np.array( [ y for y in years if cal.isleap(y) ] )
        #print dpmy.shape, leap_years
        #ind = [m for m,y in enumerate(years) if cal.isleap(y)]
        ind = [m for m,y in enumerate(years) if is_leap_year(y, calendar)]
        #print years, ind
        for m in ind: dpmy[m][1] += 1
        #print dpmy
        a = dpmy.flatten()
        doy = np.array( [ a[:m].sum() for m in range(len(a)) ] )
        m = np.where( doy <= t )[0][-1]
        d['day'], frac_day = np.divmod(t - doy[m] + 1, 1)
        #print doy
        #print m, doy[m], t
        #print m, nm
        k, m = np.divmod(m, nm)
        #print k,m
        d['year'] = years[k]
        d['month'] = m + 1

        if not True:
            dpm = dpmy[k]
            print dpm
            doy = np.array( [ dpm[:m].sum() for m in range(len(dpm)) ] )
            print doy

    else:    
        m = np.where( doy <= day )[0][-1]
        d['month'] = m + 1

        d['day'], frac_day = np.divmod(day - doy[m] + 1, 1)
 
    
    if frac_day != 0:
        # compute hours, minutes, seconds
        if True:
            ts = np.round(frac_day*spd) # integer number of seconds
            d['hour'], ts   = np.divmod( ts, sph )
            d['minute'], ts = np.divmod( ts, spm )
            d['second']     = ts
        else:
            # can result in small errors, so use the method above instead
            d['hour'], frac_hour        = np.divmod( frac_day*hpd, 1 )
            d['minute'], frac_minute    = np.divmod( frac_hour*mph, 1 )
            d['second'], frac_second    = np.divmod( frac_minute*spm, 1 )
            print frac_second

    date_check(d)
   
    for s in date_order:
        if np.sign(d[s]) == 0: d[s] = np.abs(d[s]) # this just stops 0 being displayed as -0.

    return d
    
def date_diff(d1, d0, calendar, t_units='days'):
    '''
    Compute elapsed time between two dates given in date dicts 'd1' & 'd2'.
    '''
    calendar_check(calendar)
    t1 = date2time(d1, calendar, t_units)
    t0 = date2time(d0, calendar, t_units)
    t_day = t1 - t0
    if      t_units in ['days', 'd']: 
        return t_day
    elif    t_units in ['s']:   
        return t_day*spd
    else:   
        assert False, 'Unrecognized units: ' + t_units


