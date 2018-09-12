#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
September 4, 2014 --- add new variable in *_day form CMIP5 GeoMIP Dev4.1 Dev4.2 and CanSISE (slava)

!============
variable_entry:    evspsbl
!============
modeling_realm:    atmos
!----------------------------------
! Variable attributes:
!----------------------------------
standard_name:     water_evaporation_flux
units:             kg m-2 s-1
cell_methods:      time: mean
cell_measures:     area: areacella
long_name:         Evaporation
comment:           at surface; flux of water into the atmosphere due to conversion of both liquid and solid phases to vapor (from underlying surface and vegetation)
!----------------------------------
! Additional variable information:
!----------------------------------
dimensions:        longitude latitude time
out_name:          evspsbl
type:              real
!----------------------------------
!
#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
April 25, 2014 --- add AEmon table for project Dev4.2  (knot, maryam)
#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
Feb. 27, 2014

add line in all GeoMIP tables to convert efh efi and efj

expt_id_ok: 'historical' 'historical'
#>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>
Feb.5, 2014

updated CMOR table sent by Jason on 

changes made by Yanjun
1. GeoMIP_fx   : add orograw and chkcello
2. GeoMIP_Omon : change ok_min of rlds from 271.2 to 20.0 as CMIP5_Omon

Hi guys,

  It seems that there was an omission in the GeoMIP tables that I sent yesterday.

Jason
-------- Original Message --------
Subject: 	[GeoMIP_list] Update to CMOR tables
Date: 	Wed, 5 Feb 2014 17:28:00 +0000
From: 	Kravitz, Ben <Ben.Kravitz@pnnl.gov>
To: 	geomip_list@email.rutgers.edu <geomip_list@email.rutgers.edu>

Hi everyone -

I just realized I had forgotten to include the fixed SST experiments in the CMOR tables.  I've updated the tables on git, and I've also attached the latest versions.  Apologies if you began your processing in the past couple of days, and I hope this won't mess you up too much.

Best,

Ben

-------- Original Message --------
Hi Slava and Yanjun,

  As discussed in the meeting today here are the specifics about the first set of files I would like to convert for the GeoMIP experiments.

1. On hadar there is the time-series EFC (ensemble member 2), EFD (ensemble member 3) and on spica there is EFE (ensemble member 1). Each cover 1850-1949 and are for the GeoMIP experiment "G1ocean-albedo".

2. There are new CMOR tables for the new GeoMIP experiments.  At the end of this email is information from Ben Kravitz describing how to officially get the required CMOR files using git.  I have attached the "unofficial" version of the CMOR file that was provided by Ben to this email.

3. I don't fully remember all of the steps to put the run and experiment information on the twiki.  I added the three simulations in the GeoMIP table here: http://lxsrv.cccma.ec.gc.ca/cgi-bin/twiki/view/Main/AR5Naming.  I seem to recall needing to make changes elsewhere on the twiki so if you could point me to the appropriate pages I'll modify them as well.

Thanks,

Jason

Ben Kravitz's email
> Hi everyone -
>
> I have just modified the GeoMIP CMOR tables to include the three new sea spray experiments.  I apologize this has taken so long.  To download the tables the official way, you will need to use git:
>
> git clone git@github.com:PCMDI/geomip-cmor-tables.git
>
> This may require you to register on github.com.  You may also need to add your public key to your github profile.  There is a place on the github website where you can do that.  I'm not sure about the permissions, but I'm told that the tables are available so everyone can download them.
>
> If it's easier, I've also attached a tarball of the GeoMIP tables.  Please let me know if you run into any problems.
>
> Best,
>
> Ben 

