# Make nc2ccc
#   Larry Solheim Dec,2009

# The name of the "main" fortran source file
MAINSRC := nc2ccc_main.F
MAINEXE := nc2ccc_linux

# Define a tag (e.g. to append to file names)
STAMP := $(shell date "+%Y%b%d_%H%M%S")

# Determine kernel type and machine name
MACH_TYPE := $(shell uname -s|tr '[A-Z]' '[a-z]')
MACH_NAME := $(word 1,$(subst ., ,$(shell uname -n|awk -F'.' '{print $1}' -)))

ifeq ($(MACH_NAME:xc1%=XYZ),XYZ)
  SFX := xc
endif

ifeq ($(MACH_NAME:xc2%=XYZ),XYZ)
  SFX := xc
endif

ifeq ($(MACH_NAME:xc%=XYZ),XYZ)
  SFX := xc
endif

ifeq ($(MACH_NAME:eccc1-ppp1%=XYZ),XYZ)
  SFX := ppp
endif

ifeq ($(MACH_NAME:eccc1-ppp2%=XYZ),XYZ)
  SFX := ppp
endif

ifeq ($(MACH_NAME:hpcr3-in%=XYZ),XYZ)
  SFX := ppp
endif

ifeq ($(MACH_NAME:hpcr4-in%=XYZ),XYZ)
  SFX := ppp
endif

ifndef SFX
  $(error Unable to determine a value for SFX. --> $(MACH_NAME) <-- is an invalid machine name)
endif

ifeq ($(MACH_TYPE), linux)
  # Determine dns domain name
  DOMAIN := $(subst int.cmc.,cmc.,$(shell dnsdomainname))
endif

ifeq ($(MACH_TYPE), aix)
  # Determine dns domain name
  DOMAIN := $(subst int.cmc.,cmc.,$(word 2,$(shell grep -E 'search|domain' /etc/resolv.conf)))
endif

# Determine location, typically either cccma or cmc
LOCATION := $(word 1,$(subst ., ,$(DOMAIN)))
ifndef LOCATION
#  $(error Unable to determine a value for LOCATION.)
  LOCATION=science
endif

# Define the location of the udunits source directory
# This should be relative to the directory containing this makefile
# and contain source for a version of udunits that has a fortran api
# Currently this is only version 1
UDUNITS_SRC_DIR := udunits/udunits-1.12.11/src

ifndef RMACH

  ifeq ($(LOCATION), cccma)
    RMACH := lxsrv
    BUILD_UDUNITS := build-lxsrv3
  endif

  ifeq ($(LOCATION), cmc)
    RMACH := joule
    BUILD_UDUNITS := build-joule
  endif

  ifeq ($(LOCATION), science)
    RMACH := ppp1
    BUILD_UDUNITS := build-ppp1
    CCRNSRC := /home/scrd101
  endif

  ifndef RMACH
    $(error Unable to determine RMACH. Invalid LOCATION = $(LOCATION))
  endif

endif

SSH := ssh $(RMACH)
SCP := scp

# Set defaults
FC := 
FFLAGS := 
BINDIR := $(shell echo ${HOME}/bin)
NETCDF_INCS := /home/ccc104/netcdf/include
NETCDF_LIBS := /home/ccc104/netcdf/lib
PUB_BINDIR := '$$CCRNSRC/ccc2nc_dir/bin'

# kernel default defs

ifeq ($(MACH_TYPE), linux)
  MAINEXE := nc2ccc_linux

  # # Intel fortran compiler
  # FC := ifort
  # FFLAGS := -r8 -i8 -Vaxlib -nbs -WB

  # Portland Group f90 compiler
  # FC := pgf90
  # CCALLABLE := -Msecond_underscore
  # FFLAGS := -O2 -gopt -Mbyteswapio -Mbackslash -Mpreprocess -Mlfs -Kieee -uname -Ktrap=fp
  # FFLAGS +=  -Bstatic -DPTR_KIND=8

  # gfortran
  FC := gfortran
  FFLAGS := -g -fconvert=big-endian -static

  ifeq ($(LOCATION), cmc)
    # Assume joule
    NETCDF_INCS := -I${HOME}/local/linux64/netcdf3.6.3/include
    NETCDF_LIBS := -L${HOME}/local/linux64/netcdf3.6.3/lib -lnetcdf
    UDUNITS_INCS := -I${HOME}/src/nc2ccc/udunits/v1_joule/include
    UDUNITS_LIBS := -L${HOME}/src/nc2ccc/udunits/v1_joule/lib -ludunits
  endif

  ifeq ($(LOCATION), science)
    # Assume ppp1
    MAINEXE := nc2ccc_linux_$(SFX)
    NETCDF_INCS := -I/home/ccc104/netcdf/include
    NETCDF_LIBS := -L/home/ccc104/netcdf/lib -lnetcdff -lnetcdf
    # NETCDF_INCS := -I/usr/include
    # NETCDF_LIBS := -L/usr/lib -lnetcdff -lnetcdf
    FC := gfortran -fconvert=big-endian
#    FC := f77
    # We likely need to compile the netcdf libraries "in house" in order to use -static
    # The installed netcdf libs seem to contain no static libraries
    # FFLAGS := -g -fconvert=big-endian -DPTR_KIND=8 -static
#    FFLAGS := -g -fconvert=big-endian -DPTR_KIND=8
    FFLAGS := -g -DPTR_KIND=8
  endif
endif

ifeq ($(MACH_TYPE), aix)
  FC := xlf90
  FFLAGS := -O -qmaxmem=-1 -qarch=auto -q64 -qextname -qfixed=72 -qintsize=8 -qrealsize=8
  FFLAGS += -WF,-DPTR_KIND=8

  NETCDF_INCS := -I${HOME}/local/aix64/include
  NETCDF_LIBS := -L${HOME}/local/aix64/lib -lnetcdf
  BINDIR := $(shell echo ${HOME}/bin_aix)
  MAINEXE := nc2ccc_aix
endif

ifeq ($(MACH_NAME), lxwrk2)
VPATH := $(CCRNSRC)/sv08src/source/lssub/comm/io \
         $(CCRNSRC)/sv08src/source/lssub/comm/gen \
         $(CCRNSRC)/sv08src/source/lssub/comm/nrecipes \
         $(CCRNSRC)/sv08src/source/lssub/comm/trans \
         $(CCRNSRC)/sv08src/source/lssub/comm/ocean \
         $(CCRNSRC)/sv08src/source/lssub/diag/gen \
         $(CCRNSRC)/sv08src/source/lssub/diag/trans
else
VPATH := $(CCRNSRC)/source/lssub/comm/io \
         $(CCRNSRC)/source/lssub/comm/gen \
         $(CCRNSRC)/source/lssub/comm/nrecipes \
         $(CCRNSRC)/source/lssub/comm/trans \
         $(CCRNSRC)/source/lssub/comm/ocean \
         $(CCRNSRC)/source/lssub/diag/gen \
         $(CCRNSRC)/source/lssub/diag/trans
endif
INCS := -I. $(NETCDF_INCS) $(UDUNITS_INCS)
LIBS := $(NETCDF_LIBS) $(UDUNITS_LIBS)
RM := rm -f
CP := cp -f
SHELL := /bin/sh

# Define dependencies

# Keep module names separate from other subroutines
# so that the modules can be compiled first
MSRC  := cdftype.f misc_param.f ud_time.F var_map.f
MOBJ  := $(patsubst %.F,%.o,$(patsubst %.f,%.o,$(MSRC)))

# Define the list of dependencies
FSUBS := bf1bi64.f bf2bi64.f cf1ci64.f sbytesb.f gbytesb.f me32o64.f inteflt.f lendian.f lblchk.f prtlab.f ieeepk.f paccrn.f encodr2.f reverse.f wrtbuf.f recpk2.f recput.f nc4to8.f putfld2.f
FSUBS +=  isleapyear.f nc_get_file_info.f nc_handle_err.f tolower.f toupper.f xit2.F

DKS   := $(filter %.dk, $(FSUBS))
CDKS  := $(filter %.cdk, $(FSUBS))
FDKS  := $(patsubst %.dk,%.F,$(patsubst %.cdk,%.F,$(DKS)))
FCDKS := $(patsubst %.dk,%.F,$(patsubst %.cdk,%.F,$(CDKS)))
FSUBS := $(filter-out %.cdk %.dk, $(FSUBS))
OBJS  := $(patsubst %.F,%.o,$(patsubst %.f,%.o,$(FSUBS) $(DKS) $(CDKS)))
OBJS  := $(sort $(patsubst %.cdk,%.o,$(patsubst %.dk,%.o,$(OBJS))))

.SILENT: clean veryclean $(FDKS) $(FCDKS)
.PHONY: udunits

all: nc2ccc

debug:
	@echo DOMAIN = $(DOMAIN)
	@echo LOCATION = $(LOCATION)
	@echo RMACH = $(RMACH)
	@echo SSH = $(SSH)
	@echo MSRC = $(MSRC)
	@echo FSUBS = $(FSUBS)
	@echo OBJS = $(OBJS)
	@echo FSUBS_COFAGG = $(FSUBS_COFAGG)
	@echo OBJS_COFAGG = $(OBJS_COFAGG)
	@echo BINDIR = $(BINDIR)
	@echo PUB_BINDIR = $(PUB_BINDIR)
	@echo NETCDF_INCS = $(NETCDF_INCS)
	@echo NETCDF_LIBS = $(NETCDF_LIBS)
	@echo VPATH = $(VPATH)
	@echo MACH_TYPE = $(MACH_TYPE)
	@echo MACH_NAME = $(MACH_NAME)
	@echo CCRNSRC = $(CCRNSRC)
	@echo MAINSRC = $(MAINSRC)
	@echo MAINEXE = $(MAINEXE)
	@echo DKS = $(DKS)
	@echo FDKS = $(FDKS)
	@echo CDKS = $(CDKS)
	@echo FCDKS = $(FCDKS)

$(MAINEXE): udunits $(FDKS) $(FCDKS) $(MOBJ) $(OBJS) $(MAINSRC)
	$(FC) $(FFLAGS) -o $(MAINEXE) $(MAINSRC) $(MOBJ) $(OBJS) $(INCS) $(LIBS)
	@echo " "
	@echo "At run time set the environment variable UDUNITS_DATA=$(UDUNITS_INSTALL_DIR)/etc/udunits.dat"
	@echo " "

build_udunits:
	udbuild=F; \
	if [ -e $(UDUNITS_SRC_DIR)/CURRENT_INSTALL_DIR ]; then \
	  udinstall_dir=$$(cat $(UDUNITS_SRC_DIR)/CURRENT_INSTALL_DIR); \
	  if [ -e $(MAINEXE) ]; then \
	    test $$udinstall_dir -ot $(MAINEXE) && udbuild=T; \
	  else \
	    test $$udinstall_dir -ot . && udbuild=T; \
	  fi; \
	  echo "1 udbuild=$$udbuild  udinstall_dir=$$udinstall_dir"; \
	else \
	  udbuild=T; \
	fi; \
	if [ $$udbuild = "T" ]; then \
	  cd $(UDUNITS_SRC_DIR) && ./$(BUILD_UDUNITS); sleep 5; \
	else \
	  echo "The udunits library is up to date"; \
	fi
	@echo " "

udunits: build_udunits
	$(eval UDUNITS_INSTALL_DIR = $(shell cat $(UDUNITS_SRC_DIR)/CURRENT_INSTALL_DIR))
	$(info UDUNITS_INSTALL_DIR=$(UDUNITS_INSTALL_DIR))
	set -x; \
	if [ -n "$(UDUNITS_INSTALL_DIR)" ]; then \
	  if [ -d $(UDUNITS_INSTALL_DIR) ]; then \
	    test -L udunits_install && rm udunits_install; \
	    ln -s $(UDUNITS_INSTALL_DIR) udunits_install; \
	  else \
	    echo "$(UDUNITS_INSTALL_DIR) is not a directory"; \
	  fi; \
	else \
	  echo " "; \
	  echo "UDUNITS_INSTALL_DIR is undefined after build_udunits"; \
	  exit 1; \
	fi
	$(eval INCS += -I$(UDUNITS_INSTALL_DIR)/include)
	$(eval LIBS += -L$(UDUNITS_INSTALL_DIR)/lib -ludunits)
	$(info INCS = $(INCS))
	$(info LIBS = $(LIBS))

nc2ccc: $(MAINEXE)
	@# Create a shell script named nc2ccc that will run the binary
	@# This script will be based on a template (RUN_NC2CCC)
	$(eval xbin := $(subst /,\/,$(shell readlink -f .)))
	$(eval udat := $(subst /,\/,$(UDUNITS_INSTALL_DIR)/etc/udunits.dat))
	test -e RUN_NC2CCC
	sed -e 's/^\(.*\)NC2CCC_BINDIR=.*/\1NC2CCC_BINDIR='"$(xbin)"'/;' \
	    -e 's/^\(.*\)UDUNITS_DATA=.*/\1UDUNITS_DATA='"$(udat)"'/' RUN_NC2CCC > nc2ccc \
	&& chmod a+x nc2ccc

install_bin:
	test -d $(BINDIR) && cp nc2ccc $(BINDIR)/nc2ccc

.f.o:
	$(FC) -c $(FFLAGS) $< -o $*.o $(INCS) $(LIBS)

.F.o:
	$(FC) -c $(FFLAGS) $< -o $*.o $(INCS) $(LIBS)

$(FDKS):
	up2cpp --out_file=$*.F --overwrite --out_dir=' ' --quiet --gcmver=18 $*.dk
	$(FC) $(CPPDEFS) $(CPPFLAGS) $(FFLAGS) -c $*.F

$(FCDKS):
	up2cpp --out_file=$*.F --overwrite --out_dir=' ' --quiet --gcmver=18 $*.cdk
	$(FC) $(CPPDEFS) $(CPPFLAGS) $(FFLAGS) -c $*.F

# Cancel the implicit RCS extraction rule to avoid getting out of date files
# or unwanted source files copied to the build directory
% :: RCS/%,v

clean:
	$(RM) *.o *.mod core

veryclean: clean
	$(RM) *~ $(FCDKS) $(MAINEXE)
