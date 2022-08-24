
# intel compiler
FC = mpif90
FFLAGS_DEBUG = -O0 -g -traceback
FFLAGS_NETCDF = $(shell nf-config --fflags)

# C 
CC = cc
### add C flags as necessary
CFLAGS =

# Include Flags
INCLUDEFLAGS_UDUNITS = -I/home/scrd102/cccma_libs/udunits-1.12.11/include

# Linking Flags 
LDFLAGS_NETCDF = $(shell nf-config --flibs)
LDFLAGS_UDUNITS = -L/home/scrd102/cccma_libs/udunits-1.12.11/lib -ludunits
CANDIAG_LIB = /home/scrd102/canesm_libs/cccma/v5.1.0-0.0.10/CanESM_source_link/CanDIAG/build/lib32/libcandiag.a

FFLAGS = $(FFLAGS_STATIC) $(FFLAGS_DEBUG)
NC2CCC_SRC = $(shell ls *.f)
NC2CCC_OBS = $(patsubst %.f, %.o, $(NC2CCC_SRC))

# Define targets
.PHONY: clean
clean:
	rm -f *.o *.mod nc2ccc

%.o : %.f
	$(FC) -c $(FFLAGS) $(FFLAGS_NETCDF) $(INCLUDEFLAGS_UDUNITS) $< -o $@ 

ud_time.o : ud_time.F
	$(FC) -c $(FFLAGS) $(FFLAGS_NETCDF) $(INCLUDEFLAGS_UDUNITS) $< -o $@ 

nc2ccc_main.o : nc2ccc_main.F cdftype.o misc_param.o ud_time.o var_map.o
	$(FC) -c $(FFLAGS) $(FFLAGS_NETCDF) $(INCLUDEFLAGS_UDUNITS) $^ -o $@

nc2ccc: $(NC2CCC_OBS) nc2ccc_main.o ud_time.o
	$(FC) -o $@ $^ $(CANDIAG_LIB) $(LDFLAGS_UDUNITS) $(LDFLAGS_NETCDF)
