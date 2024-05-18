# Imsi created input file # Obtain executables and namelists # Obtaining CanAM inputs
 cp /home/swartn/imsi/imsi/config_manager/config/CanAM/namelists/modl.dat .
 cp /home/swartn/imsi/imsi/config_manager/config/CanAM/namelists/canam_settings .
 cp /home/swartn/imsi/imsi/config_manager/bin/canam.exe .
 access AGCMRS_IN mc_${runid}_${LAST_YEAR}_m12_agcmrs
 access ALBTABLE nasa_albedo_lookup_table_v3
 access CHEM ipemi_cl_128_64_duemi_orilai_l10_suz0
 access CTEM_AN_FILE ctem_an_file_for_cmip6_sep_2017_129_64
 access EMCO2S zero_emissions
 access EM_CO2 zero_emissions
 access LAKES gcm3.5_128x64_v5_lake_parameters_v2
 access LNDCVR18502100 uva_cmip6_luh_v2h_land_cover_1850_2014_linear_128_64_aug_2017_${year}
 access GHG_SCENARIO mole_fraction_in_air_input4mips_ghgconcentrations_cmip_uom-cmip-1-2-0_gr1-gmnhsh_0000-2014_v1
 access HISTOZ_RAD cmip6_radozone_histo_picontrol_1850_2014_monthly_128_64_${year}
 access OXI iphoxlp_cmam-961v_128x64_19plev
 access SNOWRTLUT snow_rt_lut2
 access SOLVAR solarforcing-ref-mon_input4mips_solar_cmip_solaris-heppa-3-2_gn_18500101-22991231_anom_v1_v2
 access SPFILT hoskfilt_r_12_n61_t63_tst
 access TARGET uva_river_parameters_128_64_may_2017_cmip6_with_caspian_inland_lakes_t63_to_orca1_fland_caspian
 access TRANS historical_slcf_em_input4mips_1850_2014_v3_${year}
 access TROPC trop_clim_ms_z_t63_monthly
 access VTAU cmip_canesm_strat_aerosol_radiation_185001-201412_v3_v4_${year}
 # Obtaining CanCPL inputs
 cp /home/swartn/imsi/imsi/config_manager/config/CanCPL/namelists/nl_coupler_par .
 cp /home/swartn/imsi/imsi/config_manager/bin/cancpl.exe .
 access CPLRS_IN mc_${runid}_${LAST_YEAR}_m12_cplrs
 # Obtaining CanNEMO inputs
 cp /home/swartn/imsi/imsi/config_manager/config/CanNEMO/namelists/namelist .
 cp /home/swartn/imsi/imsi/config_manager/config/CanNEMO/namelists/namelist_ice .
 cp /home/swartn/imsi/imsi/config_manager/config/CanNEMO/namelists/namelist_cmoc .
 cp /home/swartn/imsi/imsi/config_manager/config/CanNEMO/namelists/namelist_pisces .
 cp /home/swartn/imsi/imsi/config_manager/config/CanNEMO/namelists/namelist_top .
 cp /home/swartn/imsi/imsi/config_manager/config/CanNEMO/namelists/xmlio_server.def .
 cp /home/swartn/imsi/imsi/config_manager/config/CanNEMO/namelists/iodef.xml .
 cp /home/swartn/imsi/imsi/config_manager/bin/nemo.exe .
 access NEMORS_IN mc_${runid}_${LAST_YEAR}_m12_nemors na
 access NEMORS_IN_tiled mc_${runid}_${LAST_YEAR}_m12_tiled_nemors na
 access ahmcoef nemo_3.4_orca1_ahmcoef
 access bathy_meter.nc nemo_3.4_orca1_bathy_meter_050308_ukmo_mod.nc
 access bathy.orca.nc uncs_orca1_bathy.orca.nc
 access chlorophyll.nc nemo_3.4_orca1_chlorophyll-orca1_1m.nc
 access coordinates.nc nemo_3.4_orca1_coordinates_ukorca1.nc
 access dust.orca.nc uncs_orca1_dust.orca.nc
 access Eddyengf.nc nemo_3.4_orca1_eddy_mix.nc
 access fermask.orca.nc nemo_3.4_orca1_femask.orca.nc
 access K1rowdrg.nc nemo_3.4_orca1_k1rowdrg_r1_modif.nc
 access M2rowdrg.nc nemo_3.4_orca1_m2rowdrg_r1_modif.nc
 access mask_itf.nc nemo_3.4_orca1_mask_itf_orca1_new.nc
 access ndeposition.orca.nc uncs_orca1_ndeposition.orca.nc
 access runoff_core_monthly.nc nemo_3.4_orca1_rout_socoeff_month_r1i1p1_1979-2005-mean.nc
 access subbasins.nc nemo_3.4_orca1_basinmask_050308_ukmo_modified.nc
 access data_si_nomask.nc uncs_orca1_data_si_nomask.nc
 access presatm.nc uncs_orca1_presatm.nc
 access data_1m_salinity_nomask.nc omip6_orca1_data_salt_nomask.nc
