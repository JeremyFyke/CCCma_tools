# Library of configuration functions
#   Currently used in both the spectral system and GEM system
#
#   TODO: assess joining this with CanESM_shell_functions.sh

function get_platform_config(){
    # get appropriate platform config files
    local platform_cfg
    local src_root
    local platform_name
    local compiler
    src_root=$1
    platform_name=$2
    compiler=$3
    platform_config_dir=${src_root}/CONFIG/PLATFORM/${platform_name}
    if ! is_directory ${platform_config_dir}; then
        echo "$platform_config_dir doesn't exist!"
        bail "Does a platform config directory exist for $platform_name in $src_root?"
    fi
    cp ${platform_config_dir}/*_environment .
    cp ${platform_config_dir}/*.${COMPILER}* .
    cp ${platform_config_dir}/*.compute_system.cfg .
}

function get_canesm_config_params(){
    # function to pull all evaluated variables from a canesm.cfg type file
    # and store them in a new shell parameter file with zero logic
    local conf_file
    local output_file
    local vars_to_ignore
    local var defn
    local single_quoted_nospace_vars
    local non_quoted_defn
    conf_file=$1
    output_file=$2

    # check that the config file exists - note that this function can't use functions
    #   from the shell functions module as the source directory isn't known yet.
    if [[ ! -f "$conf_file" ]]; then
        echo "config-canesm - get_canesm_config_params: $conf_file doesn't exist!"
        exit 1
    fi

    # create pattern of vars to ignore
    vars_to_ignore="LINES COLUMNS"  # window size variables
    ignore_pattern=""
    for var in $vars_to_ignore; do
        # add word boundaries to variables
        ignore_pattern="${ignore_pattern} \<${var}\>"
    done
    # add OR condition between variables
    ignore_pattern=$(echo $ignore_pattern | sed "s# #\\\|#")

    # get variables before configuration file is sourced
    ( set -o posix ; set ) > .tmp.variables.before.config.file

    # source config file, then get variables after
    source $conf_file
    ( set -o posix ; set ) > .tmp.variables.after.config.file

    # before we create the new shell params file, confirm that the runid is
    #   consistent with the environment
    if [[ $RUNID != $runid_env ]]; then
      echo "ERROR: runid=$RUNID is not the same as runid_env=$runid_env."
      echo "Make sure to source env_setup_file."
      exit 1
    fi

    # if runid is consistent, get differences and store them in the output file
    diff .tmp.variables.before.config.file .tmp.variables.after.config.file |
        grep "^>\s*\S\+=" |
        sed "s/^>//" > $output_file
    rm .tmp.variables.*.config.file

    # make sure the output file was produced
    if [[ ! -f "$output_file" ]]; then
        echo "config-canesm - get_canesm_config_params: failed to produce $output_file!"
        exit 1
    fi

    # if a variable was defined like var=file_\$year, it will be placed into the output file as var='file_$year'
    #   but we want the nested variable to expand. Find these non-list/zero-space containing vars and remove quotations
    # ugh.. we need to surpress the non-zero exit status if no matches are found with '|| :'
    single_quoted_nospace_vars=$(grep --color=never "^\s*\S\+='\S\+'" $output_file || : )
    for defn in $single_quoted_nospace_vars; do
        non_quoted_defn=$( echo $defn | tr -d \' )
        sed -i "s#${defn}#${non_quoted_defn}#" $output_file
    done
}

function set_model_variant_settings() {
    # Set downstream namelist settings for specific model versions/variants
    case $model_version in
        5.1)
            case $model_variant in
                p1)
                    : # no additional changes on p1
                ;;
                p2)
                    # Set adjustable canam_settings parameters
                    ap_uicefac=5688.50406908683
                    ap_facaut=0.235539137374664
                    ap_facacc=5.3874285434851
                    ap_scale_scmbf=0.0493452198378049
                    ap_weight=0.816532120966597
                    ap_drngat=0.174833656809892
                    ap_alf=3970187.0502
                    ap_taus1=2332.2139267756
                    ap_ct=0.00115458389456105
                ;;
                *)
                    bail "Invalid model version/variant combo! --> ${model_version}-${model_variant} <-- "
                ;;
            esac
            ;;
        *)
            bail "Invalid model version! --> ${model_version} <-- "
        ;;
  esac
}

function determine_modl_dat_to_extract(){
    local modl_dat_to_extract
    case $runmode in
                    *MAM*) modl_dat_to_extract="modl.dat_MAM" ;;
                        *) modl_dat_to_extract="modl.dat" ;;
    esac

    # send value back to calling script
    echo $modl_dat_to_extract
}

function config_agcm_modl_dat(){
    # make the modifications - everything beyond the above set vars should
    #   come in through the config file (canesm.cfg)

    # Redefine cf_sites, relax, and parallel_io settings as logicals
    if [[ "${cf_sites}" == "on" ]]; then
        cf_sites=.true.
    else
        cf_sites=.false.
    fi
    if [[ "${parallel_io}" == "on" ]]; then
        parallel_io=.true.
    else
        parallel_io=.false.
    fi
    if [[ "${relax}" == "on" ]]; then
        relax=.true.
    else
        relax=.false.
    fi

    mod_nl modl.dat ilev            \
                    levs            \
                    levs1           \
                    lmt             \
                    lon             \
                    iyear           \
                    nnode_a         \
                    delt            \
                    ksteps          \
                    agcm_river_routing \
                    biogeochem         \
                    cf_sites           \
                    dynrhs             \
                    isavdts            \
                    myrssti            \
                    parallel_io        \
                    relax              \
                    timers             \
                    use_canam_32bit    \
                    rcm >> ${mod_nl_log_file} 2>&1
}

function config_agcm_canam_settings(){
    local gas_chem
    local radforce_trop_idx
    local lonp
    local nnodex

    lonp=$lon
    nnodex=$nnode_a

    radforce_trop_idx=$trop_idx
    mod_nl canam_settings    ap_uicefac \
                             ap_facaut \
                             ap_facacc \
                             ap_scale_scmbf \
                             ap_weight \
                             ap_drngat \
                             ap_alf \
                             ap_taus1 \
                             ap_ct \
                             radforce \
                             _char_radforce_scenario \
                             radforce_trop_idx >> ${mod_nl_log_file} 2>&1

    mod_nl canam_settings    ntld            \
                             ntlk            \
                             ntwt            \
                             initpool        \
                             lndcvrmod       \
                             lndcvr_offset   \
                             ioztyp          \
                             ioxtyp >> ${mod_nl_log_file} 2>&1

    mod_nl canam_settings nnodex          \
                          lonsld          \
                          nlatd           \
                          lond            \
                          lonp            \
                          lonsl           \
                          nlat            \
                          isbeg           \
                          israd           \
                          issp            \
                          isgg            \
                          istr            \
                          icsw            \
                          iclw            \
                          ishf            \
                          isst            \
                          ilaun           \
                          lake_param      \
                          lake_ref_year   \
                          em_aerosol_scn_mode \
                          em_aerosol_bc_scn_mode \
                          em_aerosol_oc_scn_mode \
                          em_aerosol_sulf_scn_mode \
                          em_co2_scn_mode     \
                          conc_ozone_scn_mode \
                          vtau_scn_mode       \
                          vtaufile_type       \
                          vtau_offset_year    \
                          ghg_co2_scn_mode    \
                          ghg_ch4_scn_mode    \
                          ghg_n2o_scn_mode    \
                          ghg_f11_scn_mode    \
                          ghg_f12_scn_mode    \
                          ghg_f113_scn_mode   \
                          ghg_f114_scn_mode   \
                          ghg_co2_scn_offset  \
                          ghg_ch4_scn_offset  \
                          ghg_n2o_scn_offset  \
                          ghg_f11_scn_offset  \
                          ghg_f12_scn_offset  \
                          ghg_f113_scn_offset \
                          ghg_f114_scn_offset >> ${mod_nl_log_file} 2>&1

# Set the runtime model options for changed settings in the verified runmodes
    gas_chem=$gaschem
    mod_nl canam_settings with_solvar     \
                          gas_chem        \
                          mam             \
                          co2_mult        \
                          co2_1ppy        \
                          pla             \
                          pam             \
                          pp_solar_const  \
                          xtrapla1        \
                          xtrapla2        \
                          relax_lake      \
                          cslm_mod        \
                          with_2022_emissions \
                          specified_co2   \
                          specified_anncycle_co2_lowlev >> ${mod_nl_log_file} 2>&1
}

function get_and_config_agcm_namelists(){
    local namelists_to_extract
    local modl_dat_to_extract
    local nl_file
    local nl_file_path
    local storage_dir
    local _namelist_storage_dir    # leading underscore to differentiate from variable in main program

    # unpack first arg as the storage directory, then shift arguments and capture the remaining as the namelists we want
    _namelist_storage_dir=${1}
    shift
    namelists_to_extract="$@"
    ! is_defined ${_namelist_storage_dir} && bail "The first argument must define the namelist storage directory!"
    ! is_defined ${namelists_to_extract}  && bail "After the first argument, you must provide a space delimited list of namelists!"
    storage_dir=${_namelist_storage_dir}/AGCM

    # get namelists
    for nl_file in $namelists_to_extract; do
        # skip if file is already present, to avoid overwritting user settings
        if is_file $nl_file; then
            echo "$nl_file present in $(pwd) - delete if you want new one extracted"
            continue
        fi

        if [[ $nl_file == "modl.dat" ]]; then
            # need special treatment for modl.dat for now
            #   This is less than ideal...
            modl_dat_to_extract=$(determine_modl_dat_to_extract)
            nl_file_path=${storage_dir}/${modl_dat_to_extract}
        else
            nl_file_path=${storage_dir}/${nl_file}
        fi

        if ! is_file $nl_file_path; then
            bail "Failed to extract $nl_file_path for the AGCM! File doesn't exist?"
        else
            cp $nl_file_path $nl_file
        fi
    done

    # configure namelists
    #   - Add more configuration functions if necessary, or we can programatically determine what config
    #     functions need to be called
    if [[ "$namelists_to_extract" == *modl.dat* ]]; then
        config_agcm_modl_dat
    fi
    if [[ "$namelists_to_extract" == *canam_settings* ]]; then
        config_agcm_canam_settings
    fi
}

function config_nemo_namelist_pisces(){
    local ln_c14int
    local ln_co2int
    ln_c14int=${nemo_ln_c14int:=.false.}
    ln_co2int=${nemo_ln_co2int:=.false.}
    mod_nl namelist_pisces ln_c14int ln_co2int >> ${mod_nl_log_file} 2>&1
}

function config_nemo_namelist_cfc(){
    local offset_cfc_year
    offset_cfc_year=${nemo_offset_cfc_year:=0}
    mod_nl namelist_cfc offset_cfc_year >> ${mod_nl_log_file} 2>&1
}

function config_nemo_namelist_top(){
    local ln_rsttr
    local cn_trcrst_in
    local cn_trcrst_out
    cn_trcrst_in=${nemo_cn_trcrst_in:="restart_trc_in"}
    cn_trcrst_out=${nemo_cn_trcrst_out:="restart_trc"}
    if [[ "$nemo_from_rest" == "on" ]]; then
        # starting from rest, NOT a restart
        ln_rsttr=.false.
    else
        # starting from restart
        ln_rsttr=.true.
    fi
    mod_nl namelist_top ln_rsttr _char_cn_trcrst_in _char_cn_trcrst_out >> ${mod_nl_log_file} 2>&1
}

function config_nemo_namelist_ice(){
    local cn_icerst_in
    local cn_icerst_out
    cn_icerst_in=${nemo_cn_icerst_in:="restart_ice_in"}
    cn_icerst_out=${nemo_cn_icerst_out:="restart_ice"}
    mod_nl namelist_ice _char_cn_icerst_in _char_cn_icerst_out >> ${mod_nl_log_file} 2>&1
}

function config_nemo_namelist(){
    local jpni          # number of domain decomps in 'i' direction
    local jpnj          # number of domain decomps in 'j' direction
    local jpnij         # total number of nemo tiles (jpni*jpnj)
    local rn_rdt        # dynamics time step
    local cn_exp        # experiment identifier
    local ln_rstart     # logical that tells Nemo if we are starting from rest or a restart
    local nn_rstctl     # used to define what is read from the restart vs namelist
    local cn_ocerst_in  # used to define the beginning portion of the input ocean restart name
    local cn_ocerst_out # used to define a portion of the string used to name the output restart name
    local nn_print      # controls level of printing (used in combination with nn_print)
    local nn_istate     # output initial state (1) or not (0)
    local nn_ice        # defines what ice model ise used by nemo
    local nn_fsbc       # number of nemo time steps between calls to sbc
    local nn_closea
    local nn_msh        # 0/1 (off/on) determines if nemo will create mesh file or not
    local nn_fwri
    local ln_diaptr
    local ln_diaznl
    local ln_rnf        # logical for runoff config (seems linked with ln_rnf_emp)
    local ln_rnf_emp
    local ln_tsd_init   # logical to initialize ocean T & S with input data or not
    local ln_ctl        # turns on/off additional diagnostic printing
    local ln_dimgnn
    local ln_mskland
    local ln_clobber

    # Default parameters (ones that are always configured)
    jpni=${nemo_jpni}
    jpnj=${nemo_jpnj}
    jpnij=${nemo_jpnij}
    rn_rdt=${nemo_rn_rdt}
    cn_exp=${RUNID}
    if [[ "$nemo_from_rest" == "on" ]]; then
        # starting from rest, NOT a restart
        ln_rstart=.false.
    else
        # starting from restart
        ln_rstart=.true.
    fi
    nn_rstctl=${nemo_nn_rstctl:=0}
    cn_ocerst_in=${nemo_cn_ocerst_in:="restart"}
    cn_ocerst_out=${nemo_cn_ocerst_out:="restart"}
    nn_print=${nemo_nn_print:=0}
    nn_ice=${nemo_nn_ice:=2}
    nn_fsbc=${nemo_nn_fsbc:=3}
    nn_closea=${nemo_nn_closea:=0}
    nn_istate=${nemo_nn_istate:=0}
    nn_msh=${nemo_nn_msh:=0}
    nn_fwri=${nemo_nn_fwri:=15}
    ln_diaptr=${nemo_ln_diaptr:=.false.}
    ln_diaznl=${nemo_ln_diaznl:=.true.}
    ln_ctl=${nemo_ln_ctl:=.false.}
    ln_rnf=${nemo_ln_rnf:=.true.}
    ln_rnf_emp=${nemo_ln_rnf_emp:=.true.}
    ln_tsd_init=${nemo_ln_tsd_init:=.true.}
    ln_dimgnnn=${nemo_ln_dimgnnn:=.false.}
    ln_mskland=${nemo_ln_mskland:=.false.}
    ln_clobber=${nemo_ln_clobber:=.false.}
    mod_nl namelist jpni jpnj jpnij rn_rdt _char_cn_exp ln_rstart nn_rstctl _char_cn_ocerst_in \
            _char_cn_ocerst_out ln_ctl nn_print nn_ice ln_rnf ln_rnf_emp ln_tsd_init nn_fsbc \
            nn_closea nn_msh ln_diaptr ln_diaznl nn_fwri nn_istate ln_dimgnnn ln_mskland ln_clobber >> ${mod_nl_log_file} 2>&1

    # FAFMIP namelist values
    if [[ $nemo_config == *_FAFMIP* ]]; then
        local ln_faftau
        local ln_fafemp
        local ln_fafhflx
        local ln_fafheat
        ln_faftau=${nemo_ln_faftau:=.false.}
        ln_fafemp=${nemo_ln_fafemp:=.false.}
        ln_fafhflx=${nemo_ln_fafhflx:=.true.}
        ln_fafheat=${nemo_ln_fafheat:=.false.}
        mod_nl namelist ln_faftau ln_fafemp ln_fafhflx ln_fafheat  >> ${mod_nl_log_file} 2>&1
    fi

    # Interannual forcing consideration
    if [[ $nemo_forcing == "bulk_iaf" ]]; then
        local sn_wndi=" 'uwnd10m'     ,         6         , 'U_10_MOD',   .true.    , .false. , 'yearly'  , '' , 'Uwnd' "
        local sn_wndj=" 'vwnd10m'     ,         6         , 'V_10_MOD',   .true.    , .false. , 'yearly'  , '' , 'Vwnd' "
        local sn_qsr="  'qsw'         ,        24         , 'SWDN_MOD',   .true.    , .false. , 'yearly'  , '' , '' "
        local sn_qlw="  'qlw'         ,        24         , 'LWDN_MOD',   .true.    , .false. , 'yearly'  , '' , '' "
        local sn_tair=" 'tair10m'     ,         6         , 'T_10_MOD',   .true.    , .false. , 'yearly'  , '' , '' "
        local sn_humi=" 'humi10m'     ,         6         , 'Q_10_MOD',   .true.    , .false. , 'yearly'  , '' , '' "
        local sn_prec=" 'precip'      ,        -1         , 'PRC_MOD' ,   .true.    , .false. , 'yearly'  , '' , '' "
        local sn_snow=" 'snow'        ,        -1         , 'SNOW'    ,   .true.    , .false. , 'yearly'  , '' , '' "
        local sn_tdif=" 'taudif_core' ,        24         , 'taudif'  ,   .false.    , .false. , 'yearly'  , '' , '' "
        local sn_rnf=" 'runoff',        -1         , 'runoff'    ,   .true.     , .false. , 'yearly'  , '', '' "
        local sn_cnf=" 'runoff',        -1         , 'socoeff'   ,   .true.     , .false. , 'yearly'  , '', '' "
        mod_nl namelist sn_wndi sn_wndj sn_qsr sn_qlw sn_tair sn_humi sn_prec sn_snow sn_tdif sn_rnf sn_cnf >> ${mod_nl_log_file} 2>&1
    fi

    if [[ $nemo_carbon == "on" ]] && [[ $nemo_trans_co2 == "on" ]]; then
        local sn_rcv_co2=" 'none' , 'no' , '' , '' , '' "
        local sn_snd_co2=" 'none' , 'no' , '' , '' , '' "
        mod_nl namelist sn_rcv_co2 sn_snd_co2 >> ${mod_nl_log_file} 2>&1
    fi
}

function get_and_config_nemo_namelists(){
    local namelists_to_extract
    local nl_file
    local nl_file_path
    local storage_dir
    local _namelist_storage_dir    # leading underscore to differentiate from variable in main program
    _namelist_storage_dir=${1}
    shift
    namelists_to_extract="$@"
    ! is_defined ${_namelist_storage_dir} && bail "The first argument must define the namelist storage directory!"
    ! is_defined ${namelists_to_extract}  && bail "After the first argument, you must provide a space delimited list of namelists!"
    storage_dir=${_namelist_storage_dir}/OCEAN/${nemo_config}/EXP00

    # get namelists
    for nl_file in $namelists_to_extract; do
        # skip if file is already present, to avoid overwritting user settings
        if is_file $nl_file; then
            echo "$nl_file present in $(pwd) - delete if you want new one extracted"
            continue
        fi

        if [[ $nl_file == "namelist_top" ]] && [[ $nemo_cfc == "on" ]]; then
            # we actually want to extract namelist_top_cfc and store it as namelist_top
            nl_file_path="${storage_dir}/namelist_top_cfc"
        else
            nl_file_path="${storage_dir}/${nl_file}"
        fi

        if ! is_file $nl_file_path; then
            bail "Failed to extract $nl_file_path for the OCEAN! File doesn't exist"
        else
            cp $nl_file_path $nl_file
        fi
    done

    # configure namelists
    #   - Add more configuration functions if necessary, or we can programatically call
    #     config* functions
    if [[ " $namelists_to_extract " == *" namelist "* ]]; then
        # note that special care to avoid flagging namelist_*
        config_nemo_namelist
    fi
    if [[ "$namelists_to_extract" == *namelist_ice* ]]; then
       config_nemo_namelist_ice
    fi
    if [[ "$namelists_to_extract" == *namelist_top* ]]; then
        config_nemo_namelist_top
    fi
    if [[ "$namelists_to_extract" == *namelist_cfc* ]]; then
        config_nemo_namelist_cfc
    fi
    if [[ "$namelists_to_extract" == *namelist_pisces* ]]; then
        config_nemo_namelist_pisces
    fi
}

function config_coupler_nl_coupler_par(){
    local env_runid
    local nlon_o
    local nlat_o
    local bulk_in_cpl
    local cpl_rs_abort_if_missing_field
    local specified_bc_file
    local specified_bc_type
    local use_nemo
    local atm_forcing_from_file
    local specified_bc_year_offset
    local couple_serial
    local momentum_flux
    local heat_flux
    local windspeed
    local ice_melt
    local pressure
    local tracer
    local zero_runoff_sent_to_ocean
    local use_gem
    local yyg_correction_type
    local write_history
    local cpl_use_initial_conditions

    # match variable in coupler namelist
    env_runid=${RUNID}
    bulk_in_cpl=${cancpl_bulk_in_cpl}
    cpl_rs_abort_if_missing_field=${cancpl_rs_abort_if_missing_field}
    couple_serial=${cancpl_couple_serial}
    momentum_flux=${cancpl_momentum_flux}
    heat_flux=${cancpl_heat_flux}
    windspeed=${cancpl_windspeed}
    ice_melt=${cancpl_ice_melt}
    pressure=${cancpl_pressure}
    tracer=${cancpl_tracer}
    zero_runoff_sent_to_ocean=${cancpl_zero_runoff_sent_to_ocean}
    specified_bc_year_offset=${cancpl_specified_bc_year_offset}
    specified_bc_file=${cancpl_specified_bc_file}
    specified_bc_type=${cancpl_specified_bc_type}
    atm_forcing_from_file=${cancpl_atm_forcing_from_file}
    use_nemo=${cancpl_use_nemo}
    use_gem=${cancpl_use_gem}
    cpl_use_initial_conditions=${cancpl_cpl_use_initial_conditions}
    yyg_correction_type=${cancpl_yyg_correction_type}

    # determine the ocean dimensions
    case $nemo_config in
          *_ORCA1_*) nlon_o=360  ; nlat_o=292  ;;
        *_ORCA025_*) nlon_o=1440 ; nlat_o=1021 ;;
    esac

    # make the modifications
    mod_nl nl_coupler_par  landfrac_bug                  \
                           cpl_rs_abort_if_missing_field \
                           zero_runoff_sent_to_ocean     \
                           bulk_in_cpl                   \
                           specified_bc_year_offset      \
                           specified_bc_type             \
                           _char_specified_bc_file       \
                           use_nemo                      \
                           atm_forcing_from_file         \
                           _char_env_runid               \
                           couple_serial                 \
                           _char_momentum_flux           \
                           _char_water_flux              \
                           _char_heat_flux               \
                           _char_windspeed               \
                           _char_ice_melt                \
                           _char_pressure                \
                           _char_tracer                  \
                           nlon_o                        \
                           nlat_o >> ${mod_nl_log_file} 2>&1
}

function get_and_config_coupler_namelists(){
    local namelists_to_extract
    local nl_file
    local nl_file_path
    local storage_dir
    local _namelist_storage_dir    # leading underscore to differentiate from variable in main program
    _namelist_storage_dir=${1}
    shift
    namelists_to_extract="$@"
    ! is_defined ${_namelist_storage_dir} && bail "The first argument must define the namelist storage directory!"
    ! is_defined ${namelists_to_extract}  && bail "After the first argument, you must provide a space delimited list of namelists!"
    storage_dir=${_namelist_storage_dir}/COUPLER

    # get namelists
    for nl_file in $namelists_to_extract; do
        # if namelist is gem specific, copy it in config dir without '_gem' suffix
        nl_file_source=$nl_file
        if [[ "$nl_file_source" =~ "_gem" ]]; then
            nl_file_target=${nl_file/_gem/}
        else
            nl_file_target=$nl_file
        fi

        # skip if file is already present, to avoid overwritting user settings
        if is_file $nl_file_target; then
            echo "$nl_file_target present in $(pwd) - delete if you want new one extracted"
            continue
        fi

        # bring it in
        nl_file_source_path=${storage_dir}/${nl_file_source}
        if ! is_file $nl_file_source_path; then
            bail "Failed to extract $nl_file_source_path for the COUPLER! File doesn't exist"
        else
            cp $nl_file_source_path $nl_file_target
        fi
    done

    # config namelists
    #   - Add more configuration functions if necessary
    if [[ "$namelists_to_extract" == *nl_coupler_par* ]]; then
        config_coupler_nl_coupler_par
    fi
}

function set_simulation_time_vars(){
    # set the run dates in the given config file
    #
    # inputs
    #   - if 'internal_chunk_size' is given and different from 'chunk_size', the model job will execute internal chunks of size
    #       'internal_chunk_size' in a loop
    #   - note that if run_start_time/run_stop_time are different from run_segment_start_time/run_segment_stop_time, then the
    #       sequencer will only run the portion defined by the "run_segment*" variables
    local run_start_time                # start time of the entire simulation
    local run_stop_time                 # stop time of the entire simulation
    local run_segment_start_time        # start time for the current _portion_ of the simulation
    local run_segment_stop_time         # stop time for the current _portion_ of the simulation
    local model_chunk_size              # length of each model submission
    local model_internal_chunk_size     # length of internal chunking within each model submission
    local postproc_chunk_size           # length of the postprocesses jobs
    local config_var_file               # file that contains the global time variables as key value pairs

    # worker vars
    local run_start_year run_start_month run_start_day run_start_date
    local run_stop_year run_stop_month run_stop_day run_stop_date
    local run_segment_start_year run_segment_start_month run_segment_start_day run_segment_start_date
    local run_segment_stop_year run_segment_stop_month run_segment_stop_day run_segment_stop_date
    local number_of_model_chunks
    local number_of_postproc_chunks

    for arg in "$@"; do
        case $arg in
            *=*)
                var=$(echo $arg | awk -F\= '{printf "%s",$1}')
                val=$(echo $arg | awk -F\= '{printf "%s",$2}')
                case $var in
                         run_start_time) run_start_time="$val"              ;; # YYYY[:m] where the month value is optional
                          run_stop_time) run_stop_time="$val"               ;; # YYYY[:m] where the month value is optional
                 run_segment_start_time) run_segment_start_time="$val"      ;; # YYYY[:m] where the month value is optional
                  run_segment_stop_time) run_segment_stop_time="$val"       ;; # YYYY[:m] where the month value is optional
                       model_chunk_size) model_chunk_size="$val"            ;; # currently given in months
              model_internal_chunk_size) model_internal_chunk_size="$val"   ;; # currently given in months
                    postproc_chunk_size) postproc_chunk_size="$val"         ;; # currently given in months
                        config_var_file) config_var_file="$val"             ;;
                                      *) bail "Invalid command line arg --> $arg <--" ;;
                esac ;;
              *) bail "Invalid command line arg --> $arg <--" ;;
        esac
    done

    # make sure we got valid args
    ! is_defined $run_start_time            && bail "run_start_time must be defined!"
    ! is_defined $run_stop_time             && bail "run_stop_time must be defined!"
    ! is_defined $run_segment_start_time    && bail "run_segment_start_time must be defined!"
    ! is_defined $run_segment_stop_time     && bail "run_segment_stop_time must be defined!"
    ! is_defined $model_chunk_size          && bail "model_chunk_size must be defined!"
    ! is_defined $postproc_chunk_size       && bail "postproc_chunk_size must be defined!"
    ! is_defined $config_var_file           && bail "config_var_file must be defined!"
    ! is_file $config_var_file              && bail "$config_var_file doesn't exist!"
    ! is_defined $model_internal_chunk_size && model_internal_chunk_size=$model_chunk_size

    # check format of dates
    #   CURRENTLY SUPPORTS: YYYY[:month] where :month is optional and YYYY can be 1-4 digits
    if ! [[ $run_start_time =~ ^[0-9]{1,4}(:[1-9]{1,2})?$ ]]; then
        bail "Invalid run_start_time format! ---> $run_start_time <---"
    fi
    if ! [[ $run_stop_time =~ ^[0-9]{1,4}(:[1-9]{1,2})?$ ]]; then
        bail "Invalid run_stop_time format! ---> $run_stop_time <---"
    fi
    if ! [[ $run_segment_start_time =~ ^[0-9]{1,4}(:[1-9]{1,2})?$ ]]; then
        bail "Invalid run_segment_start_time format! ---> $run_segment_start_time <---"
    fi
    if ! [[ $run_segment_stop_time =~ ^[0-9]{1,4}(:[1-9]{1,2})?$ ]]; then
        bail "Invalid run_segment_stop_time format! ---> $run_segment_stop_time <---"
    fi
    if ! [[ $model_chunk_size =~ ^[0-9]+$ ]]; then
        bail "Invalid model_chunk_size format! ---> $model_chunk_size <---"
    fi
    if ! [[ $postproc_chunk_size =~ ^[0-9]+$ ]]; then
        bail "Invalid postproc_chunk_size format! ---> $postproc_chunk_size <---"
    fi
    if ! [[ $model_internal_chunk_size =~ ^[0-9]+$ ]]; then
        bail "Invalid model_internal_chunk_size format! ---> $internal_chunk_size <---"
    fi

    # due to current limitations in some of the postproc jobs, we require
    #   the postproc chunk size to be 12 months
    if (( postproc_chunk_size != 12 )); then
        bail "Post proc chunk size must be 12 months!"
    fi

    # make sure that the given chunk sizes divide evenly
    if (( model_chunk_size % model_internal_chunk_size != 0 )); then
        bail "The given internal model chunk size doesn't divide evenly into the model job chunk!"
    fi
    if (( postproc_chunk_size % model_chunk_size != 0 )); then
        bail "The given model job chunk size doesn't divide evenly into the postprocessing chunk, $postproc_chunk_size!"
    fi

    # add default months if month isn't given
    [[ $run_start_time =~ ^[0-9]{1,4}$ ]] && run_start_time="${run_start_time}:1"
    [[ $run_stop_time  =~ ^[0-9]{1,4}$ ]] && run_stop_time="${run_stop_time}:12"
    [[ $run_segment_start_time =~ ^[0-9]{1,4}$ ]] && run_segment_start_time="${run_segment_start_time}:1"
    [[ $run_segment_stop_time  =~ ^[0-9]{1,4}$ ]] && run_segment_stop_time="${run_segment_stop_time}:12"

    # split dates
    run_start_year=${run_start_time%:*}
    run_start_month=${run_start_time#*:}
    run_stop_year=${run_stop_time%:*}
    run_stop_month=${run_stop_time#*:}
    run_segment_start_year=${run_segment_start_time%:*}
    run_segment_start_month=${run_segment_start_time#*:}
    run_segment_stop_year=${run_segment_stop_time%:*}
    run_segment_stop_month=${run_segment_stop_time#*:}

    # set assumed values
    ! is_defined $run_start_month && run_start_month=1
    ! is_defined $run_stop_month  && run_stop_month=12
    ! is_defined $run_segment_start_month && run_segment_start_month=1
    ! is_defined $run_segment_stop_month  && run_segment_stop_month=12
    run_start_day=1
    run_segment_start_day=1
    run_stop_day=$( days_in_month $run_stop_month )
    run_segment_stop_day=$( days_in_month $run_segment_stop_month )

    # set formatted date values
    run_start_date=$(printf "%04d-%02d-%02d" $run_start_year $run_start_month $run_start_day)
    run_stop_date=$(printf "%04d-%02d-%02d" $run_stop_year $run_stop_month $run_stop_day)
    run_segment_start_date=$(printf "%04d-%02d-%02d" $run_segment_start_year $run_segment_start_month $run_segment_start_day)
    run_segment_stop_date=$(printf "%04d-%02d-%02d" $run_segment_stop_year $run_segment_stop_month $run_segment_stop_day)

    # get number of model job chunks for the current run segment
    number_of_model_chunks=$( get_number_of_chunks start_date=$run_segment_start_date stop_date=$run_segment_stop_date chunk_size=$model_chunk_size )
    number_of_postproc_chunks=$( get_number_of_chunks start_date=$run_segment_start_date stop_date=$run_segment_stop_date chunk_size=$postproc_chunk_size )

    # set values in desired file!
    set_shellvar_file_var run_start_date $run_start_date $config_var_file
    set_shellvar_file_var run_start_year $run_start_year $config_var_file
    set_shellvar_file_var run_start_month $run_start_month $config_var_file
    set_shellvar_file_var run_start_day $run_start_day $config_var_file
    set_shellvar_file_var run_stop_date $run_stop_date $config_var_file
    set_shellvar_file_var run_stop_year $run_stop_year $config_var_file
    set_shellvar_file_var run_stop_month $run_stop_month $config_var_file
    set_shellvar_file_var run_stop_day $run_stop_day $config_var_file
    set_shellvar_file_var run_segment_start_date $run_segment_start_date $config_var_file
    set_shellvar_file_var run_segment_start_year $run_segment_start_year $config_var_file
    set_shellvar_file_var run_segment_start_month $run_segment_start_month $config_var_file
    set_shellvar_file_var run_segment_start_day $run_segment_start_day $config_var_file
    set_shellvar_file_var run_segment_stop_date $run_segment_stop_date $config_var_file
    set_shellvar_file_var run_segment_stop_year $run_segment_stop_year $config_var_file
    set_shellvar_file_var run_segment_stop_month $run_segment_stop_month $config_var_file
    set_shellvar_file_var run_segment_stop_day $run_segment_stop_day $config_var_file
    set_shellvar_file_var number_of_model_chunks $number_of_model_chunks $config_var_file
    set_shellvar_file_var number_of_postproc_chunks $number_of_postproc_chunks $config_var_file

    # using the time vars, replace the months_gs, months_ab, months_rs strings
    process_month_vars internal_chunk_size=$model_internal_chunk_size chunk_size=$model_chunk_size start_month=$run_start_month config_var_file=$config_var_file
}

function process_month_vars(){
    # within the canesm infrastructure, there are many uses of the following 'month strings',
    #   months_ab, months_gs, and months_rs.
    #
    # Historically, they have generally be used to generate sequences of integers that represent
    #  the months that correspond to output gs (model), rs (restart), or ab (executables) files.
    #
    # This function deteremines these sequences from the following variables:
    #   chunk_size          = # of months in a single job submission
    #   internal_chunk_size = # of months in a single execution (if different from chunk_size, an internal loop is ran in the model job)
    #   start_month         = the integer month that the chunk started from
    # and replaces the placeholder strings in the given shell params file
    #
    # TODO: get better documenation on the "meanings" of these 'month_*' vars
    #           - its clear how they're used, but not why they are used that way
    # TODO: I believe this function makes assumptions about the chunk sizes used in various
    #           postprocessing jobs, but it is not clear how! This needs to be cleaned up.

    # inputs
    local chunk_size
    local internal_chunk_size
    local start_month
    local config_var_file

    # worker vars
    local last_month_in_year
    local end_month_of_execution_chunk
    local end_month_of_job_chunk
    local arg var
    local months_gs months_rs months_ab
    for arg in "$@"; do
        case $arg in
            *=*)
                var=$(echo $arg | awk -F\= '{printf "%s",$1}')
                val=$(echo $arg | awk -F\= '{printf "%s",$2}')
                case $var in
                             chunk_size) chunk_size="$val"          ;;
                    internal_chunk_size) internal_chunk_size="$val" ;;
                            start_month) start_month="$val"         ;;
                        config_var_file) config_var_file="$val"     ;;
                                      *) bail "Invalid command line arg --> $arg <--" ;;
                esac ;;
              *) bail "Invalid command line arg --> $arg <--" ;;
        esac
    done
    if ! is_file $config_var_file; then
        bail "$config_var_file doesn't exist!"
    fi

    last_month_in_year=$(( start_month + 11 ))
    end_month_of_execution_chunk=$(( start_month + internal_chunk_size - 1 ))
    end_month_of_job_chunk=$(( start_month + chunk_size - 1 ))

    # determine sequences of integers
    months_gs="$(seq $start_month $internal_chunk_size $last_month_in_year                   | awk '{print ($1-1)%12+1}'|tr '\n' ',')"
    months_rs="$(seq $end_month_of_execution_chunk $internal_chunk_size $last_month_in_year  | awk '{print ($1-1)%12+1}'|tr '\n' ',')"
    months_ab="$(seq $end_month_of_job_chunk $chunk_size $last_month_in_year                 | awk '{print ($1-1)%12+1}'|tr '\n' ',')"

    echo "Setting month strings to"
    echo "  months_gs : $months_gs"
    echo "  months_rs : $months_rs"
    echo "  months_ab : $months_ab"
    echo "in $config_var_file"
    sed -i "s#months_gs#${months_gs}#g;s#months_rs#${months_rs}#g;s#months_ab#${months_ab}#g" $config_var_file
    set_shellvar_file_var months_gs $months_gs $config_var_file
    set_shellvar_file_var months_rs $months_rs $config_var_file
    set_shellvar_file_var months_ab $months_ab $config_var_file
}

function link_data_dirs(){
    # Attempt to create a link, on the alt_machine, to the data dir on the
    #   given primary machine
    local var val
    local primary_machine
    local alt_machine
    local data_dir_var
    local alt_dir_exists
    local primary_data_dir
    local remote_command
    local remote_env_setup_command
    for arg in "$@"; do
        case $arg in
            *=*)
                var=$(echo $arg | awk -F\= '{printf "%s",$1}')
                val=$(echo $arg | awk -F\= '{printf "%s",$2}')
                case $var in
                    primary_machine) primary_machine="$val" ;;
                        alt_machine) alt_machine="$val"     ;;
                       data_dir_var) data_dir_var="$val"    ;;
                                  *) bail "Invalid command line arg --> $arg <--" ;;
                esac ;;
              *) bail "Invalid command line arg --> $arg <--" ;;
        esac
    done

    # Init vars
    remote_env_setup_command="cd $WRK_DIR; source env_setup_file"
    alt_dir_exists=0

    # Make sure the housing dir of the desired link exist
    remote_command="$remote_env_setup_command; mkdir -p \$(dirname \$${data_dir_var})"
    ssh $alt_machine "$remote_command" 2>/dev/null

    # Check if the dir/link already exists on the alt machine
    remote_command="$remote_env_setup_command; [[ -d \$${data_dir_var} ]]"
    ssh $alt_machine "$remote_command" 2>/dev/null && alt_dir_exists=1

    if (( alt_dir_exists == 0 )); then
        # determine the path to the primary data dir
        remote_command="$remote_env_setup_command; echo \$${data_dir_var}"
        primary_data_dir=$( ssh $primary_machine "$remote_command" 2>/dev/null )

        # link!
        remote_command="$remote_env_setup_command; ln -s $primary_data_dir \$${data_dir_var}"
        ssh $alt_machine "$remote_command"
    else
        >2& echo "$alt_machine data dir, or link to data dir, already exists!"
    fi
}

function create_data_dirs(){
    # using the compute system config file, hop to each needed machine and create the data
    #   directories on the necessary machines
    # Question/Notes:
    #   - TODO: need to think how this will work on external systems
    local remote_command
    local remote_env_setup_command
    local remote_make_dir_command
    local remote_check_dir_command
    local fe_dir_exists be_dir_exists

    echo "Setting up data dirs on $FRONTEND and $BACKEND"
    remote_env_setup_command="cd $WRK_DIR; source env_setup_file"
    remote_make_dir_command='mkdir -p $RUNPATH'
    remote_check_dir_command='[[ -d $RUNPATH ]]'

    # first check if the data dirs already exist
    fe_dir_exists=0
    be_dir_exists=0
    remote_command="$remote_env_setup_command; $remote_check_dir_command"
    ssh $FRONTEND "$remote_command" 2>/dev/null && fe_dir_exists=1
    ssh $BACKEND "$remote_command"  2>/dev/null && be_dir_exists=1

    # make the directories if they don't exist
    remote_command="$remote_env_setup_command; $remote_make_dir_command"
    if (( fe_dir_exists == 0 )); then
        ssh $FRONTEND "$remote_command"
    else
        >&2 echo "$FRONTEND data dir already exist!"
    fi
    if (( be_dir_exists == 0 )); then
        ssh $BACKEND "$remote_command"
    else
        >&2 echo "$BACKEND data dir already exist!"
    fi

    # if system supports it, create link between RUNID_ROOT
    #   to the alt machine RUNID_ROOT
    if (( LINK_FRONTEND_DATA_DIRS == 1 )); then
        echo "Attempting to link RUNID_ROOT between frontends"
        if is_defined $FRONTEND_ALT; then
            link_data_dirs primary_machine=$FRONTEND alt_machine=$FRONTEND_ALT data_dir_var=RUNID_ROOT
        else
            >&2 echo "No alternate backend defined.. unable to link data dirs"
        fi
    fi
    if (( LINK_BACKEND_DATA_DIRS == 1 )); then
        echo "Attempting to link RUNID_ROOT between backends"
        if is_defined $BACKEND_ALT; then
            link_data_dirs primary_machine=$BACKEND alt_machine=$BACKEND_ALT data_dir_var=RUNID_ROOT
        else
            >&2 echo "No alternate backend defined.. unable to link data dirs"
        fi
    fi
}

