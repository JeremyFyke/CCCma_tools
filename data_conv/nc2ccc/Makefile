
FC = mpif90
FFLAGS_OPT = -O2
FFLAGS_DEBUG = -O0 -g -traceback
FFLAGS_FLOAT_CONTROL = -mp1 -fp-model strict
FFLAGS_64BIT_REAL = -r8
FFLAGS_64BIT_INT = -i8
FFLAGS_MOD = -module
FFLAGS_CPP = -fpp
FFLAGS_OMP = -qopenmp
FFLAGS_NETCDF = $(shell nf-config --fflags)
FFLAGS_MPI =
FFLAGS_STATIC = -static-intel
FFLAGS_PIC = -fpic

# Unique/Implementation/Component Flags
#   - Note: these are meant to allow for one off/easy additions of flags
#           for specific components. If it decided that we want to apply
#           them consistently, we make more evocative FFLAGS_* vars (as above)
FFLAGS_CANDIAG = 

# C 
CC = cc
### add C flags as necessary
CFLAGS =

# Note: we let the module system handle linking/includes on the xc50s
# Include Flags
INCLUDEFLAGS_UDUNITS = -I/home/scrd102/cccma_libs/udunits-1.12.11/include
INCLUDEFLAGS_USR =

# Linking Flags 
LDFLAGS_USR =
LDFLAGS_NETCDF = $(shell nf-config --flibs)
LDFLAGS_UDUNITS = -L/home/scrd102/cccma_libs/udunits-1.12.11/lib -ludunits
LDFLAGS_CANDIAG_PLT =-L/PATHU2 -lncarg -lncarg_gks -lncarg_c -lX11 -lXext -lXau -lXdmcp

#FFLAGS = $(FFLAGS_64BIT_REAL) $(FFLAGS_64BIT_INT) $(FFLAGS_STATIC)
FFLAGS = $(FFLAGS_STATIC) $(FFLAGS_DEBUG)
#CANDIAG_LIB = /home/scrd102/canesm_libs/cccma/v5.1.0-0.0.9/CanESM_source_link/CanDIAG/build/lib64/libcandiag.a
CANDIAG_LIB = /home/scrd102/canesm_libs/cccma/v5.1.0-0.0.9/CanESM_source_link/CanDIAG/build/lib32/libcandiag.a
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
