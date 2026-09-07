# library of useful shell functions to be used in the CanESM sequencing
function bail(){
    >&2 echo " *** ERROR *** "
    >&2 echo "  Calling script: $(basename ${BASH_SOURCE[-1]})"
    >&2 echo "  Function call stack: ${FUNCNAME[@]}"
    >&2 echo "  Error occurred in: ${FUNCNAME[1]}"
    >&2 echo "  Error: $1"
    exit 1
}

function is_on_path(){
    local bin
    local exit_status
    bin=$1
    if which $bin > /dev/null 2>&1; then
        # binary found on $PATH
        exit_status=0
    else
        # binary not found on $PATH
        exit_status=1
    fi
    return $exit_status
}

function is_defined(){
    local var
    local exit_status
    var=$1
    if [[ -z "$var" ]]; then
        exit_status=1
    else
        exit_status=0
    fi
    return $exit_status
}
function is_file(){
    local obj
    local exit_status
    obj=$1
    if [[ -f "$obj" ]]; then
        exit_status=0
    else
        exit_status=1
    fi
    return $exit_status
}
function exists(){
    local obj
    local exit_status
    obj=$1
    if [[ -e "$obj" ]]; then
        exit_status=0
    else
        exit_status=1
    fi
    return $exit_status
}
function is_zero_size(){
    local obj
    local exit_status
    obj=$1
    if [[ -s "$obj" ]]; then
        # file ISN'T zero size - use non-zero exit status
        exit_status=1
    else
        # file IS zero size - use zero exit status
        exit_status=0
    fi
    return $exit_status
}
function is_directory(){
    local obj
    local exit_status
    obj=$1
    if [[ -d "$obj" ]]; then
        exit_status=0
    else
        exit_status=1
    fi
    return $exit_status
}

function date_precedes(){
    # check if the first input date (date1) precedes the second input date (date2)
    #   where the return data is:
    #       true if date1  < date2 (meaning date1 DOES precede date2)
    #      false if date1  > date2 (meaning date1 is after date2)
    #      false if date1 == date2
    #

    local date1 date1_array date1_year date1_month date1_day date1_dayofyear
    local date2 date2_array date2_year date2_month date2_day date2_dayofyear
    local date1_precedes
    date1=$1
    date2=$2
    if [[ $# -ne 2 ]]; then
        >&2 echo "date_precedes: illegal number of input parameters"
        return -1
    fi
    if ! [[ $date1 =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || ! [[ $date2 =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
        >&2 echo "date_precedes: input dates must be in YYYY-MM-DD format"
        return -1
    fi

    # split dates
    date1_array=( ${date1//-/ } )
    date2_array=( ${date2//-/ } )
    date1_year=$( strip_leading_zeros ${date1_array[0]} )
    date1_month=$( strip_leading_zeros ${date1_array[1]} )
    date1_day=$( strip_leading_zeros ${date1_array[2]} )
    date2_year=$( strip_leading_zeros ${date2_array[0]} )
    date2_month=$( strip_leading_zeros ${date2_array[1]} )
    date2_day=$( strip_leading_zeros ${date2_array[2]} )

    date1_precedes=false
    if (( date1_year < date2_year )); then
        # date1 does precede date2
        date1_precedes=true
    elif (( date1_year > date2_year )); then
        # date1 does NOT precede date2 
        date1_precedes=false
    elif (( date1_year == date2_year )); then
        # need to check day of year
        date1_dayofyear=$(conv_month_day_to_day_of_year $date1_month $date1_day)
        date2_dayofyear=$(conv_month_day_to_day_of_year $date2_month $date2_day)
        if (( date1_dayofyear < date2_dayofyear )); then
            # date1 does precede date2
            date1_precedes=true
        elif (( date1_dayofyear > date2_dayofyear )); then
            # date1 does NOT precede date2 
            date1_precedes=false
        elif (( date1_dayofyear == date2_dayofyear )); then
            # dates are equal
            date1_precedes=false
        fi
    fi
    echo $date1_precedes
}

function strip_leading_zeros(){
    # function to strip leading zeros
    local number_to_strip
    local number_to_output
    number_to_strip=$1
    number_to_output=$(echo $number_to_strip | sed 's/^0*//')

    # if all numbers were removed, then an all zero number was given, return the last 0
    [[ -z $number_to_output ]] && number_to_output=0
    echo $number_to_output
}

function pad_integer(){
    # function to pad leading zeros
    local integer_to_pad
    local padded_length

    # first we remove any existing leading zeros so we don't confuse printf
    integer_to_pad=$( strip_leading_zeros $1 )
    padded_length=$2
    echo $(printf "%0${padded_length}d" $integer_to_pad)
}

function trim_whitespace(){
    # function to trim off leading/trailing whitespace
    local var
    local trimmed_var
    var=$1
    trimmed_var=$( echo $var | xargs )
    echo $trimmed_var
}

function is_in_namelist(){
    # boolean check to see if variable definition is present in
    # namelist file or not
    set -e
    local var
    local namelist_file
    local exit_status
    var=$1
    namelist_file=$2

    # begin by assuming variable is present (0 exit status)
    exit_status=0

    # perform silent grep to check for variable, flipping to non-zero exit status if not present
    #   - regex explanation:
    #       ^   => beginning of line
    #       \s* => 0+ whitespace characters (used on both sides of the given variable)
    grep -Eq "^\s*${var}\s*=" $namelist_file || exit_status=1
    return $exit_status
}

function is_in_shellvar_file(){
    # boolean check to see if a variable definition is present in a
    # shell variable file or not
    set -e
    local var
    local shellvar_file
    local exit_status
    var=$1
    shellvar_file=$2

    # begin by assuming variable is present (0 exit status)
    exit_status=0

    # perform silent grep to check for variable, flipping to non-zero exit status if not present
    #   - regex explanation:
    #       ^   => beginning of line
    #       \s* => 0+ whitespace characters (used on both sides of the given variable)
    grep -Eq "^\s*${var}=" $shellvar_file || exit_status=1
    return $exit_status
}

function get_namelist_var(){
    # extract namelist variable from the given namelist file
    set -e
    local var
    local var_value
    local definition_statement
    local namelist_file
    var=$1
    namelist_file=$2

    # first check if variable is in the file
    if ! is_in_namelist $var $namelist_file; then
        bail "$var is not present in $namelist_file!"
    fi

    # variable present - get definition statement
    #   - regex explanation
    #       ^   => beginning of line
    #       \s* => 0+ whitespace characters (used to bound variable and equal sign)
    #       \S+ => 1+ NON-whitespace characters (should be the value)
    definition_statement=$( grep -oE --color=never "^\s*${var}\s*=\s*\S+" $namelist_file )

    # trim off "var ="
    var_value=${definition_statement##*=}

    # trim off any remaining leading/trailing whitespace
    var_value=$( trim_whitespace $var_value )

    # remove trailing comma if present and send output
    var_value=$( echo $var_value | sed 's/,$//g' )
    echo $var_value
}

function get_shellvar_file_var(){
    # extract shell variable from given shell variable file
    set -e
    local var
    local var_value
    local shellvar_file
    var=$1
    shellvar_file=$2

    # first check if variable is in file
    if ! is_in_shellvar_file $var $shellvar_file; then
        bail "$var is not present in $shellvar_file!"
    fi

    # extract value
    var_value=$(grep -oP --color=never "(?<=${var}=)\S+" $shellvar_file)
    echo $var_value
}

function set_shellvar_file_var(){
    # set value of shell variable in given shell variable file
    set -e
    local var
    local var_value
    local shellvar_file
    var=$1
    var_value=$2
    shellvar_file=$3

    if is_in_shellvar_file $var $shellvar_file; then
        # if variable is present in file, we replace it
        sed -i "s#${var}=[^[:space:]]*#${var}=${var_value}#g" $shellvar_file
    else
        # we add it to the end
        echo "${var}=${var_value}" >> $shellvar_file
    fi
}

function mod_nl(){
    # Modify a text file containing namelists
    # Each variable definition in this input namelist file must be on a line by itself
    # and be the of the form var =.* which will be replaced with var = value
    #
    # Usage: mod_nl namelist_file_in var1 [var2 ...]
    #   namelist_file_in  ...is an existing text file containing the namelists
    #   var1 var2 ...     ...names of variables to be changed
    #
    set -e
    local namelist_file
    local sed_script
    local var
    local val
    local ischar
    local variable_substitution_command
    local tmp_string
    is_defined $1 || bail "mod_nl requires a namelist file as the first arg"
    is_defined $1 || bail "mod_nl requires at least 1 variable name on the command line"
    namelist_file=$1
    is_file $namelist_file || bail "mod_nl input namelist file --> $namelist_file <-- is missing"
    shift

    # Create a backup copy of the input namelist file, overwriting any existing backup
    cp -f $namelist_file ${namelist_file}.bak

    # Write a sed script to make the requested substitutions
    sed_script=mod_nl_cmd
    rm -f $sed_script
    touch $sed_script
    for var in $*; do
      ischar=0
      # Any variable name beginning with _char_ is assumed to contain a string value
      # The leading _char_ prefix is removed from this name before further processing
      if [ x$(echo $var|sed -n '/^ *_char_/p') != x ]; then
        ischar=1
        var=$(echo $var|sed 's/^_char_//')
      fi
      eval val=\$$var
      if [ -z "$val" ]; then
        # If this variable is not defined then issue a warning and continue
        echo "mod_nl: $var is not defined"
        continue
      fi
      if [ $ischar -eq 1 ]; then
        # This is a character variable that needs to be quoted
        variable_substitution_command='s/^ *'$var' *=.*/'"  ${var} = \"$val\""'/'
      else
        variable_substitution_command='s/^ *'$var' *=.*/'"  ${var} = $val"'/'
      fi
      # Add this command to the file
      # Note, the quotes are required to preserve white space
      echo "$variable_substitution_command" >> $sed_script

      tmp_string=$(grep '^ *'$var' *=' $namelist_file | sed 's/ *//g')
      if [ "x$tmp_string" = "x" ]; then
        # This variable does not appear in the namelist file
        # Insert a line with a definition for var that will get modified below
        sed '1 a\
    '$var' = 0' $namelist_file > add_nl_var_$$
        mv add_nl_var_$$ $namelist_file
        echo "${namelist_file}: ADDED $var = $val"
      else
        # Echo the changes to stdout (useful for debugging runs)
        echo "${namelist_file}: RESET $var = $val"
      fi
    done

    # Make the substitutions in situ, overwriting the input file
    sed -f $sed_script $namelist_file > mod_nl_tmp_$$
    mv mod_nl_tmp_$$ $namelist_file
    rm $sed_script
    rm ${namelist_file}.bak
}

function days_in_month() {
   set -e
   # Determine the number of days in a given month (assuming 365 day year)
   local days_this_month
   is_defined "$1" || bail "--> days_in_month <-- requires an integer as the first arg"
   case $1 in
     1|01) days_this_month=31 ;;
     2|02) days_this_month=28 ;;
     3|03) days_this_month=31 ;;
     4|04) days_this_month=30 ;;
     5|05) days_this_month=31 ;;
     6|06) days_this_month=30 ;;
     7|07) days_this_month=31 ;;
     8|08) days_this_month=31 ;;
     9|09) days_this_month=30 ;;
       10) days_this_month=31 ;;
       11) days_this_month=30 ;;
       12) days_this_month=31 ;;
        *) bail "month = $1 is out of range" ;;
   esac
   echo $days_this_month
}

function update_gem_counters(){
    set -e
    # Update gem counters given start/stop dates, where the start/stop dates are
    #   input as YYYY-MM-DD
    #
    #   Assumptions:
    #       - time-step is given in seconds
    #
    #   TODO: get a review of this by AGCM folks to make sure we're updating what is needed
    #   TODO: determine what Fcst_end_S and Fcst_spinphy_S is
    #   TODO: get more clear information on laststep_m1 / prefinal_output_step_offset

    # values that get updated
    local Step_runstrt_S
    local Fcst_end_S
    local Fcst_spinphy_S
    local phys_init_mode

    # input params
    local start_date
    local stop_date
    local namelist_file
    local output_settings_file
    local phys_from_rest_switch

    # worker vars
    local var val arg
    local num_days
    local num_hours
    local _isbeg _isbeg_hr
    local _israd _israd_hr
    local _ outfreq
    for arg in "$@"; do
        case $arg in
            *=*)
                var=$(echo $arg | awk -F\= '{printf "%s",$1}')
                val=$(echo $arg | awk -F\= '{printf "%s",$2}')
                case $var in
                                start_date) start_date="$val";;                     # YYYY-MM-DD
                                 stop_date) stop_date="$val";;                      # YYYY-MM-DD
                             namelist_file) namelist_file="$val" ;;                 # absolute path to namelist file
                      output_settings_file) output_settings_file="$val" ;;          # absolute path to output settings file
                     phys_from_rest_switch) phys_from_rest_switch="$val" ;;         # Physics initialization mode switch
                                         *) bail "Invalid command line arg --> $arg <--" ;;
                esac ;;
              *) bail "Invalid command line arg --> $arg <--" ;;
        esac
    done

    # check required vars
    is_defined $start_date              || bail "start_date variable is empty!"
    is_defined $stop_date               || bail "stop_date variable is empty!"
    is_defined $namelist_file           || bail "namelist_file variable is empty!"
    is_defined $output_settings_file    || bail "output_settings_file variable is empty"
    is_defined $phys_from_rest_switch   || bail "phys_from_rest_switch variable is empty"

    # determine how many days/hours we're running
    num_days=$(days_between $start_date $stop_date)
    num_hours=$(( num_days * 24 ))
    Fcst_end_S="${num_days}d"
    Fcst_spinphy_S="${num_days}d"

    phys_init_mode=${phys_from_rest_switch}

    # determine the GEM startdate string
    Step_runstrt_S="${start_date//-/}.000000"

    _isbeg=$( get_namelist_var isbeg $namelist_file )
    _isbeg_hr=$(( _isbeg / 3600 ))
    _israd=$( get_namelist_var israd $namelist_file )
    _israd_hr=$(( _israd / 3600 ))
    _close_interval=$( get_namelist_var Out3_close_interval_S $namelist_file )
    _close_interval=$( echo $_close_interval | tr '[:lower:]' '[:upper:]' )
    _close_interval=${_close_interval%H}
    # _outfreq is the minimum of the coupling interval (_isbeg_hr) and the output file close interval (Out3_close_interval_S)
    (( _outfreq = _isbeg_hr < _close_interval ? _isbeg_hr : _close_interval ))

    # replace in namelist file
    Out3_close_interval_S="${_outfreq}h"
    mod_nl $namelist_file _char_Fcst_end_S _char_Fcst_spinphy_S _char_Step_runstrt_S _char_Out3_close_interval_S phys_init_mode

    # replace in the output settings file
    sed -i 's/laststep/'"${num_hours}"'/g' $output_settings_file
    sed -i 's/isbeg_hr/'"${_isbeg_hr}"'/g' $output_settings_file
    sed -i 's/israd_hr/'"${_israd_hr}"'/g' $output_settings_file
    sed -i 's/outfreq/'"${_outfreq}"'/g' $output_settings_file
}

function update_nemo_counters(){
    set -e
    # Update nemo counters for the given start/stop dates, where the start/stop dates are
    #   input in YYYY-MM-DD
    #
    #   Assumptions:
    #       - time-steps divide evenly into a day
    #       - for the given days, start date refers to the beginning of the day, while stop date refers to the end of the day

    # values that get updated
    local nn_no         # job number
    local nn_it000      # starting step
    local nn_itend      # Final end step counter
    local nn_stock      # frequency of restart creation
    local nn_write      # frequency of output file creation
    local nn_date0      # date of initial calendar date yyyymmdd
    local nn_rstctl     # restart control

    # input params
    local start_date
    local stop_date
    local ref_date
    local nemo_timestep
    local namelist_file
    local job_no
    local restart_freq
    local run_start_date

    # worker vars
    local var val arg
    local timesteps_between_start_stop
    local timesteps_between_ref_start
    local start_year start_month
    local remainder
    local ref_stop_date
    local initial_timestep_counter
    for arg in "$@"; do
        case $arg in
            *=*)
                var=$(echo $arg | awk -F\= '{printf "%s",$1}')
                val=$(echo $arg | awk -F\= '{printf "%s",$2}')
                case $var in
                         start_date) start_date="$val";;        # YYYY-MM-DD
                          stop_date) stop_date="$val";;         # YYYY-MM-DD
                      nemo_timestep) nemo_timestep="$val" ;;    # seconds
                      namelist_file) namelist_file="$val" ;;    # absolute path to namelist file
                           ref_date) ref_date="$val";;          # optional - make step counters relative to this date
                             job_no) job_no="$val";;            # optional - job number
                       restart_freq) restart_freq="$val";;      # optional - frequency of restarts (iterations)
                        output_freq) output_freq="$val";;       # optional - frequency of output files (iterations)
                                  *) bail "Invalid command line arg --> $arg <--" ;;
                esac ;;
              *) bail "Invalid command line arg --> $arg <--" ;;
        esac
    done
    # check required vars
    is_defined $start_date      || bail "start_date variable is empty"
    is_defined $stop_date       || bail "stop_date variable is empty"
    is_defined $nemo_timestep   || bail "nemo_timestep variable is empty!"
    is_defined $namelist_file   || bail "namelist_file variable is empty!"

    # set optional vars
    ! is_defined $ref_date       && ref_date=$start_date                     # counters will be set from the very beginning of the calendar
    ! is_defined $job_no         && job_no=1
    ! is_defined $restart_freq   && restart_freq="set_to_total_step_count"   # make restart be output at final step count
    ! is_defined $output_freq    && output_freq="set_to_total_step_count"    # output at final step count

    if ! [[ $nemo_timestep =~ ^[1-9]+[0-9]*$ ]]; then
        bail "nemo_timestep must be an integer with no leading zeros (in seconds)!"
    fi

    # make sure timestep divides cleanly into 1 day
    remainder=$(( (3600*24) % nemo_timestep ))
    if (( remainder != 0 )); then
        bail "the given timestep must divide into 24 hours cleanly!"
    fi

    # determine days between dates
    timesteps_between_start_stop=$( calc_steps_between $start_date $stop_date $nemo_timestep )

    # determine the reference step number (initial step counter)
    if [[ $ref_date == $start_date ]]; then
        timesteps_between_ref_start=0
        nn_rstctl=0
    else
        # increment start_date by negative one to get a stop date that can be used to determing the
        #   reference counter (this is necessary as stop dates are assumed to include the final day)
        ref_stop_date=$( increment_day $start_date -1 )
        timesteps_between_ref_start=$( calc_steps_between $ref_date $ref_stop_date $nemo_timestep )
        nn_rstctl=2
    fi
    initial_timestep_counter=$(( 1 + timesteps_between_ref_start ))

    # set nemo specific vars
    nn_no=$job_no
    nn_it000=$initial_timestep_counter
    nn_itend=$(( initial_timestep_counter + timesteps_between_start_stop - 1 )) # minus 1 to account for inclusion of first step
    if [[ $restart_freq == "set_to_total_step_count" ]]; then
        nn_stock=0  # "0" forced to touput at the end of the simulation
    else
        nn_stock=$restart_freq
    fi
    if [[ $output_freq == "set_to_total_step_count" ]]; then
        nn_write=0
    else
        nn_write=$output_freq
    fi
    #-- get nemo start date by converting YYYY-MM-DD to YYYYMMDD
    nn_date0=$(echo $ref_date | sed "s/-//g")

    # make namelist mods
    mod_nl $namelist_file nn_no nn_it000 nn_itend nn_stock nn_write nn_date0 nn_rstctl

}

function update_coupler_counters(){
    # TODO: assess if its a good idea to have the coupler need stop date down to a minute
    set -e
    # values that get updated in namelist
    local sim_start_year
    local sim_start_month
    local sim_start_day
    local sim_start_hour
    local sim_start_min
    local sim_stop_year
    local sim_stop_month
    local sim_stop_day
    local sim_stop_hour
    local sim_stop_min

    # Note: these _also_ get updated in the namelist, but we should
    #   evaluate the need for them - they are redundant combinations of
    #   env_runid, env_start_* and env_stop_*
    local env_model
    local env_start
    local env_runid

    # input params
    local start_date
    local stop_date
    local namelist_file
    local runid

    # worker vars
    local start_date_array stop_date_array
    local incremented_start_date
    local incremented_start_date_array
    local incremented_start_date_year
    local incremented_start_date_month
    local incremented_stop_date
    for arg in "$@"; do
        case $arg in
            *=*)
                var=$(echo $arg | awk -F\= '{printf "%s",$1}')
                val=$(echo $arg | awk -F\= '{printf "%s",$2}')
                case $var in
                         start_date) start_date="$val"      ;; # YYYY-MM-DD
                          stop_date) stop_date="$val"       ;; # YYYY-MM-DD
                      namelist_file) namelist_file="$val"   ;; # absolute path to namelist file
                              runid) runid="$val"           ;; # runid string
                                  *) bail "Invalid command line arg --> $arg <--" ;;
                esac ;;
              *) bail "Invalid command line arg --> $arg <--" ;;
        esac
    done
    is_defined $start_date      || bail "start_date is empty"
    is_defined $stop_date       || bail "stop_date is empty"
    is_defined $namelist_file   || bail "namelist_file is empty!"
    is_defined $runid           || bail "runid is empty!"

    # set start date values
    start_date_array=( ${start_date//-/ } 0 0)
    sim_start_year=${start_date_array[0]}
    sim_start_month=${start_date_array[1]}
    sim_start_day=${start_date_array[2]}
    sim_start_hour=${start_date_array[3]}
    sim_start_min=${start_date_array[4]}

    # set stop date values
    #   NOTE: because the sequencing assumes end of day on the stop date, and the coupler explicitly
    #       uses 00:00 date barrier, we need to increment the stop date by one day so we get NEXT_DAY @ 00:00
    incremented_stop_date=$( increment_day $stop_date 1 )
    stop_date_array=( ${incremented_stop_date//-/ } 0 0 )
    sim_stop_year=${stop_date_array[0]}
    sim_stop_month=${stop_date_array[1]}
    sim_stop_day=${stop_date_array[2]}
    sim_stop_hour=${stop_date_array[3]}
    sim_stop_min=${stop_date_array[4]}

    # set additional legacy variables
    #   - need to increment start_date by a day to get 'env_start' which follows the
    #     restart naming convention where, for example, 5549_m12 means starting from 5550-01-01
    incremented_start_date=$( increment_day $start_date -1 )
    incremented_start_date_array=( ${incremented_start_date//-/ } )
    incremented_start_year=${incremented_start_date_array[0]}
    incremented_start_month=${incremented_start_date_array[1]}
    env_model="mc_${runid}_${start_date//-/}_"
    env_start="mc_${runid}_${incremented_start_date//-/}_"
    env_runid=${runid}

    # make changes
    mod_nl $namelist_file sim_start_year sim_start_month sim_start_day sim_start_hour sim_start_min \
                          sim_stop_year sim_stop_month sim_stop_day sim_stop_hour sim_stop_min \
                          _char_env_model _char_env_start _char_env_runid
}

function update_agcm_counters(){
    set -e
    # Update agcm counters for the given start/stop dates, where the start/dates are
    #   input in YYYY-MM-DD format.
    #
    #   Assumptions:
    #       - time-steps divide evenly into a day
    #       - for the given dates, that the stop date refers to the END of the day, while
    #         the start day refers to the start date

    # values that get updated
    local kfinal
    local kstart
    local iyear

    # input params
    local start_date
    local stop_date
    local ref_date
    local agcm_timestep
    local namelist_file

    # worker vars
    local var val arg
    local total_days_between_start_stop
    local timesteps_between_start_stop
    local timesteps_between_ref_start
    local remainder
    local ref_stop_date
    local initial_timestep_counter
    for arg in "$@"; do
        case $arg in
            *=*)
                var=$(echo $arg | awk -F\= '{printf "%s",$1}')
                val=$(echo $arg | awk -F\= '{printf "%s",$2}')
                case $var in
                         start_date) start_date="$val";;        # YYYY-MM-DD
                          stop_date) stop_date="$val";;         # YYYY-MM-DD
                      agcm_timestep) agcm_timestep="$val" ;;    # seconds
                      namelist_file) namelist_file="$val" ;;    # absolute path to namelist file
                           ref_date) ref_date="$val";;          # optional - make step counters relative to this date
                                  *) bail "Invalid command line arg --> $arg <--" ;;
                esac ;;
              *) bail "Invalid command line arg --> $arg <--" ;;
        esac
    done
    # check required vars
    is_defined $start_date      || bail "start_date is empty"
    is_defined $stop_date       || bail "stop_date is empty"
    is_defined $agcm_timestep   || bail "agcm_timestep is empty!"
    is_defined $namelist_file   || bail "namelist_file is empty!"

    # set optional vars
    if ! is_defined $ref_date; then
        ref_date="0001-01-01" # counters will be set from the very beginning of the calendar
    fi

    # make sure the timestep is an integer
    if ! [[ $agcm_timestep =~ ^[1-9]+[0-9]*$ ]]; then
        bail "agcm_timestep must be an integer with no leading zeros (in seconds)!"
    fi

    # make sure timestep divides cleanly into 1 day
    remainder=$(( (3600*24) % agcm_timestep ))
    if (( remainder != 0 )); then
        bail "the given timestep must divide into 24 hours cleanly!"
    fi

    # determine days between dates
    timesteps_between_start_stop=$( calc_steps_between $start_date $stop_date $agcm_timestep )

    # determine the reference step number (initial step counter)
    if [[ $ref_date == $start_date ]]; then
        timesteps_between_ref_start=0
    else
        # increment start_date by negative one to get a stop date that can be used to determing the
        #   reference counter (this is necessary as stop dates are assumed to include the final day)
        ref_stop_date=$( increment_day $start_date -1 )
        timesteps_between_ref_start=$( calc_steps_between $ref_date $ref_stop_date $agcm_timestep )
    fi
    initial_timestep_counter=$(( 1 + timesteps_between_ref_start ))

    # set agcm specific vars
    kstart=$timesteps_between_ref_start                                         # represents final timestep from the previous chunk/run
    kfinal=$(( initial_timestep_counter + timesteps_between_start_stop - 1))    # final timestep - minus 1 to account for inclusion of first step
    iyear=${start_date%%-*}

    # make namelist mods
    mod_nl ${namelist_file} kfinal kstart iyear
}

function increment_day(){
    set -e
    # take in a given date string in YYYY-MM-DD format and increment by the given amount of days
    local date_string
    local day_increment
    local date_array
    local initial_year initial_month initial_day initial_day_of_year
    local new_day_of_year new_month_day new_year
    local year_increment
    date_string=$1
    day_increment=$( strip_leading_zeros $2 )

    # make sure arguments were provided
    if ! is_defined $date_string || ! is_defined $day_increment; then
        bail "requires an input date string and day increment argument!"
    fi

    # make sure the right format of args were provided (YYYY-MM-DD for date_string and a negative/positive integer for
    #   day_increment (where the first number can't be a 0)
    if ! [[ $date_string =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || ! [[ $day_increment =~ ^[-+]?[0-9]+$ ]]; then
        bail "the given date must be given in the following format YYYY-MM-DD and the day increment must be an integer without leading zeros!"    
    fi

    # split date string on '-'
    date_array=( ${date_string//-/ } )
    initial_year=$( strip_leading_zeros ${date_array[0]} )
    initial_month=$( strip_leading_zeros ${date_array[1]} )
    initial_day=$( strip_leading_zeros ${date_array[2]} )

    # convert initial month/day to day of year
    initial_day_of_year=$( conv_month_day_to_day_of_year $initial_month $initial_day )

    # increment day
    new_day_of_year=$(( initial_day_of_year + day_increment ))

    # check to see if we need to increment the year
    if (( new_day_of_year < 1 )) || (( new_day_of_year > 365 )); then

        if (( new_day_of_year < 1 )); then
            # went back a year - determine how many
            year_increment=$(( new_day_of_year/365 - 1 ))
        elif (( new_day_of_year > 365 )); then
            # went forward a year - determine how many
            year_increment=$(( new_day_of_year/365 ))
        fi

        # increment and update day
        new_year=$(( initial_year + year_increment ))
        new_day_of_year=$(( new_day_of_year - year_increment*365 ))
    else
        new_year=$initial_year
    fi

    # convert back to MM-DD string
    new_month_day=$( conv_day_of_year_to_month_day $new_day_of_year )

    # return new date string, noting that new_month_day is already in MM-DD format
    printf "%04d-%s" $new_year $new_month_day
}

function calc_steps_between(){
    set -e
    # given
    #   $1 -> start_date
    #   $2 -> end_date
    #   $3 -> timestep (seconds)
    # determine the number of time steps between dates, where the dates are given
    # given in YYYY-MM-DD format, and the start_date refers to the beginning of the day
    #
    # Note: assumes that times steps divide cleanly into a day
    local start_date
    local end_date
    local timestep
    local days_between_dates timesteps_per_day steps_between_dates remainder
    start_date=$1
    end_date=$2
    timestep=$3

    # make sure arguments were provided
    if ! is_defined $start_date || ! is_defined $end_date || ! is_defined $timestep; then
        bail "requires three arguments START_DATE END_DATE TIMESTEP"
    fi

    # make sure timestep divides cleanly into 1 day
    remainder=$(( (3600*24) % timestep ))
    if (( remainder != 0 )); then
        bail "the given timestep must divide into 24 hours cleanly!"
    fi

    # determine timesteps per day
    timesteps_per_day=$(( 3600*24 / timestep ))

    # get days between
    days_between_dates=$( days_between $start_date $end_date )

    # determine total timesteps between dates and return
    steps_between_dates=$(( days_between_dates * timesteps_per_day ))
    echo $steps_between_dates
}

function conv_month_day_to_day_of_year(){
    set -e
    # take in a month/day and return the day of year
    #   i.e. Feb 1st would be the 32nd day of the year.
    local month
    local day
    local dayofyear
    local m
    month=$1
    day=$2
    if ! is_defined $month || ! is_defined $day; then
        bail "requires both month and day!"
    fi
    if (( month > 12 || month < 1 )) || (( day > $( days_in_month $month ) || day < 1 )); then
        bail "invalid month/day combo! -> $month : $day"
    fi

    # determine day of year by counting for each month
    dayofyear=$day
    if ! (( month == 1 )); then
        # need to loop through all months prior to the given one to get contribution
        for m in $(seq 1 $(( month - 1 ))); do
            dayofyear=$(( dayofyear + $( days_in_month $m ) ))
        done
    fi
    echo $dayofyear
}

function conv_day_of_year_to_month_day(){
    set -e
    # take in a day of year and convert to a MM-DD string
    #   i.e. the day 32 would be Feb 1st
    local input_day_of_year
    local month day
    local month_boundary_day_of_year
    input_day_of_year=$1

    # check args
    if ! is_defined $input_day_of_year ; then
        bail "needs day of year given as an argument!"
    fi
    if ! [[ $input_day_of_year =~ ^[0-9]+$ ]]; then
        bail "day of year must be given as an integer!"
    fi

    # determine what month we are in and what the day of year is up to the first of that month
    if   (( input_day_of_year >= 1   && input_day_of_year <= 31  )); then
        # january
        month_boundary_day_of_year=1
        month=1
    elif (( input_day_of_year >= 32  && input_day_of_year <= 59  )); then
        # feb
        month_boundary_day_of_year=32
        month=2
    elif (( input_day_of_year >= 60  && input_day_of_year <= 90  )); then
        # march
        month_boundary_day_of_year=60
        month=3
    elif (( input_day_of_year >= 91  && input_day_of_year <= 120 )); then
        # april
        month_boundary_day_of_year=91
        month=4
    elif (( input_day_of_year >= 121 && input_day_of_year <= 151 )); then
        # may
        month_boundary_day_of_year=121
        month=5
    elif (( input_day_of_year >= 152 && input_day_of_year <= 181 )); then
        # june
        month_boundary_day_of_year=152
        month=6
    elif (( input_day_of_year >= 182 && input_day_of_year <= 212 )); then
        # july
        month_boundary_day_of_year=182
        month=7
    elif (( input_day_of_year >= 213 && input_day_of_year <= 243 )); then
        # august
        month_boundary_day_of_year=213
        month=8
    elif (( input_day_of_year >= 244 && input_day_of_year <= 273 )); then
        # september
        month_boundary_day_of_year=244
        month=9
    elif (( input_day_of_year >= 274 && input_day_of_year <= 304 )); then
        # october
        month_boundary_day_of_year=274
        month=10
    elif (( input_day_of_year >= 305 && input_day_of_year <= 334 )); then
        # november
        month_boundary_day_of_year=305
        month=11
    elif (( input_day_of_year >= 335 && input_day_of_year <= 365 )); then
        # december
        month_boundary_day_of_year=335
        month=12
    else
        bail "invalid julian day! Must be 1-365"
    fi

    # determine the day (1 added to account for the first day of the month always being the 1st)
    day=$(( input_day_of_year - month_boundary_day_of_year + 1 ))
    printf "%02d-%02d" $month $day
}

function days_between(){
    set -e
    # take in two dates with YYYY-MM-DD format and calculate number of days between them
    #   assuming:
    #       - start dates refer to the BEGINNING of the day
    #       - stop dates refer to the END of the day
    local start_date stop_date
    local start_date_array stop_date_array
    local start_year start_month start_day stop_year stop_month stop_day
    local start_day_of_year stop_day_of_year
    local total_days
    start_date=$1
    stop_date=$2

    # make sure we got arguments
    if ! is_defined $start_date || ! is_defined $stop_date; then
        bail "requires both a start_date (first positional arg) and stop_date (second positional arg)!"
    fi
    # make sure we have the right format -> YYYY-MM-DD
    if ! [[ $start_date =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || ! [[ $stop_date =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
        bail "the given dates must be given in the following format YYYY-MM-DD"
    fi

    # parse dates by splitting on '-' and pulling necessary fields
    #   removing leading zeros
    start_date_array=( ${start_date//-/ } )
    stop_date_array=( ${stop_date//-/ } )
    start_year=$( strip_leading_zeros ${start_date_array[0]} )
    start_month=$( strip_leading_zeros ${start_date_array[1]} )
    start_day=$( strip_leading_zeros ${start_date_array[2]} )
    stop_year=$( strip_leading_zeros ${stop_date_array[0]} )
    stop_month=$( strip_leading_zeros ${stop_date_array[1]} )
    stop_day=$( strip_leading_zeros ${stop_date_array[2]} )

    # make sure stop_date > start_date
    if (( start_year > stop_year )) ||
       (( start_year == stop_year && start_month > stop_month )) ||
       (( start_year == stop_year && start_month == stop_month && start_day > stop_day )) ; then
        bail "the given start_date, $start_date, is after the given stop_date, $stop_date!"
    fi

    # bail if any non-valid days given
    if (( start_month > 12 || stop_month > 12 )) ||         # months > 12
       (( start_month < 1  || stop_month < 1  )) ||         # months < 1
       (( start_day   < 1  || stop_day   < 1  )) ||         # days   < 1
       (( start_day > $( days_in_month $start_month ) )) || # days outside valid days for given month
       (( stop_day  > $( days_in_month $stop_month  ) )); then
        bail "invalid date!"
    fi

    # convert the given month/day combos into day of year (i.e. December 30 = day 364 )
    start_day_of_year=$( conv_month_day_to_day_of_year $start_month $start_day )
    stop_day_of_year=$( conv_month_day_to_day_of_year $stop_month $stop_day )

    # calculate total days and output (1 is added because we include the stop day)
    total_days=$(( ( stop_year - start_year )*365 + ( stop_day_of_year - start_day_of_year ) + 1 ))
    echo $total_days
}

function calc_chunk_stop_date(){
    set -e
    # take in a given start date (YYYY-MM-DD) and add the given chunk time and
    #   create a stop day string of the same format.
    #
    #   TEMPORARY ASSUMPTIONS:
    #       - start at the beginning of month
    #       - end at the end of month
    #
    #   In the future, it would be great if we can remove the above assumptions
    local start_date
    local chunk_size
    local start_year start_month start_day start_date_array
    local end_year end_month end_day
    local full_years extra_months
    start_date=$1
    chunk_size=$2

    # consistency checks
    if ! is_defined $start_date || ! is_defined $chunk_size; then
        bail "needs both a start date and chunk size"
    fi
    if ! [[ $start_date =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
        bail "the given start_date must be given YYYY-MM-DD format"
    fi

    # currently we assume that chunk_size is in months, make sure its a integer
    if ! [[ $chunk_size =~ ^[0-9]+$ ]]; then
        bail "the given chunk size must be an integer representing the number of months!"
    fi

    # split date and remove leading zeros
    start_date_array=( ${start_date//-/ } )
    start_year=$( strip_leading_zeros ${start_date_array[0]} )
    start_month=$( strip_leading_zeros ${start_date_array[1]} )
    start_day=$( strip_leading_zeros ${start_date_array[2]} )

    # make sure date is fine
    if (( start_month > 12 )) || (( start_month < 1 )) ||
       (( start_day < 1 || start_day > $( days_in_month $start_month ) )); then
        bail "invalid start date: $start_date"
    fi

    # currently our infrastructure only allows first of the month start dates, so put in
    #   temporary bail condition for that until we adjust
    if (( start_day != 1 )); then
        bail "arbitrary start dates are currently unsupported and run must start at beginning of month!"
    fi

    # determine chunk stop time
    #   - minus 1 is used to account for one month just incrementing from beginning of month to end of month
    full_years=$((   ( chunk_size - 1 ) / 12 ))
    extra_months=$(( ( chunk_size - 1 ) % 12 ))
    end_year=$(( start_year + full_years ))
    end_month=$(( start_month + extra_months ))
    if (( end_month > 12 )); then
        # need to roll over to next year
        end_year=$(( end_year + 1 ))
        end_month=$(( end_month % 12 ))
    fi
    end_day=$( days_in_month $end_month )

    # return
    printf "%04d-%02d-%02d" $end_year $end_month $end_day
}

function csf_mv_files_to_dir(){
    # This function moves all files matching a pattern ($1) into a directory ($2)
    # and if $3=verify, it will ensure that there is at least one
    # match.
    set -ex
    if [ -z "$1" ]; then 
        echo "ERROR: no files provided to files_to_dir" ; 
        #exit 1 
    else 
        file_pattern=$1 
    fi

    if [ -z "$2" ]; then
         echo "ERROR: no directory provided to files_to_dir" ; exit 1
    else
         target_dir=$2
         #exit 1
    fi

    VERIFY=0
    DOMV=1
    if ! [ -z "$3" ]; then
        if [ "$3" == "verify" ]; then
           if ! compgen -G "$file_pattern" > /dev/null ; then
              echo "WARNING, no file with pattern $file_pattern found in files_to_dir"
              DOMV=0
              return 0
           fi
        else 
            echo "ERROR: invalid argurment $3 provided to files_to_dir" 
          #  exit 1
        fi
    fi
    if [ "$DOMV" == 1 ]; then
        mkdir -p $target_dir
        files2mv=$(echo $file_pattern)
        for file in $files2mv ; do
           if [ -e $file ] ; then
              filep=$(realpath $file)
              mv $filep $target_dir
           fi
        done
    fi
}
function calc_chunk_start_date(){
    set -e
    # take in a given stop date (YYYY-MM-DD) and and chunk time (in months) and
    #   back calculate the start date in the same format.
    #
    #   Currently assumes:
    #       - start dates are the beginning of the month
    #       - end dates are at the end of the month
    #       - chunk size is given in months
    local stop_date
    local chunk_size
    local stop_year stop_month stop_day stop_date_array
    local start_year start_month
    local full_years
    local extra_months
    stop_date=$1
    chunk_size=$2

    # consistency checks
    if ! is_defined $stop_date || ! is_defined $chunk_size; then
        bail "needs both a start date and chunk size"
    fi
    if ! [[ $stop_date =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
        bail "the given start_date must be given YYYY-MM-DD format"
    fi

    # currently we assume that chunk_size is in months, make sure its a integer
    if ! [[ $chunk_size =~ ^[0-9]+$ ]]; then
        bail "the given chunk size must be an integer representing the number of months!"
    fi

    # split date and remove leading zeros
    stop_date_array=( ${stop_date//-/ } )
    stop_year=$( strip_leading_zeros ${stop_date_array[0]} )
    stop_month=$( strip_leading_zeros ${stop_date_array[1]} )
    stop_day=$( strip_leading_zeros ${stop_date_array[2]} )

    # make sure date is fine
    if (( stop_month > 12 )) || (( stop_month < 1 )) ||
       (( stop_day < 1 || stop_day > $( days_in_month $stop_month ) )); then
        bail "invalid stop date: $stop_date"
    fi

    # currently our infrastructure only allows end of month stop dates, so put in
    #   temporary bail condition for that until we adjust
    if (( stop_day != $( days_in_month $stop_month ) )); then
        bail "arbitrary stop dates are currently unsupported and run must stop at the end of the month!"
    fi

    # determine start date
    if (( stop_month >= chunk_size )); then
        start_month=$(( stop_month - chunk_size + 1 ))
        start_year=$stop_year
    else
        full_years=$(( chunk_size / 12 ))
        extra_months=$(( chunk_size % 12 ))
        start_year=$(( stop_year - full_years ))
        start_month=$(( stop_month - extra_months + 1 ))

        if (( start_month <= 0 )); then
            # need to roll back a year
            start_year=$(( start_year - 1 ))
            start_month=$(( 12 + start_month ))
        fi
    fi

    # return
    printf "%04d-%02d-%02d" $start_year $start_month 1 # always start and beginning of the month
}

function ToF(){
    # purpose: potentially reset the value of the given variable to 0 (false) or 1 (true)
    #           where the original value could be 'on'/'off', or 'yes'/'no'
    #   NOTE: we should just be consistent with our booleans ....
    local var
    local var_value
    var=$1
    is_defined $var || bail "ToF: requires a variable name as an input!"

    # get the variable value and trim whitespace
    eval var_value=\$$1
    var_value=$(trim_whitespace $var_value)

    # potentially reassign the value to 0/1
    case $var_value in
        yes|on) var_value=1 ;;
        no|off) var_value=0 ;;
             *) : ;;            # leave the value the way it is
    esac

    # set the updated value
    eval $var=$var_value
}

function get_number_of_chunks(){
    # Given two dates, and a chunk size, determine the number of chunks between the two dates
    #
    #   Assumes:
    #       - chunk_size is given in months
    #       - the start date is the beginning of the month
    #       - the stop date is the end of the month

    # inputs
    local start_date
    local stop_date
    local chunk_size

    # worker vars
    local arg var val
    local start_year start_month start_day
    local stop_year stop_month stop_day
    local full_years left_over_months total_months
    local num_chunks
    local tmp_array

    # parse args
    for arg in "$@"; do
        case $arg in
            *=*)
                var=$(echo $arg | awk -F\= '{printf "%s",$1}')
                val=$(echo $arg | awk -F\= '{printf "%s",$2}')
                case $var in
                        start_date) start_date="$val"   ;;
                         stop_date) stop_date="$val"    ;;
                        chunk_size) chunk_size="$val"   ;;
                                     *) bail "Invalid command line arg --> $arg <--" ;;
                esac ;;
              *) bail "Invalid command line arg --> $arg <--" ;;
        esac
    done

    # make sure we got proper variables
    ! is_defined $start_date    && bail "start_date must be defined!"
    ! is_defined $stop_date     && bail "stop_date must be defined!"
    ! is_defined $chunk_size    && bail "chunk_size must be defined!"
    if ! [[ $start_date =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
        bail "start_date must be given in YYYY-MM-DD"
    fi
    if ! [[ $stop_date =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
        bail "stop_date must be given in YYYY-MM-DD"
    fi
    date_check=$(date_precedes $start_date $stop_date)
    [[ "${date_check}" != true ]]  && bail "stop_date must be after start_date!"

    # split dates
    tmp_array=( ${start_date//-/ } )
    start_year=$(strip_leading_zeros ${tmp_array[0]})
    start_month=$(strip_leading_zeros ${tmp_array[1]})
    start_day=$(strip_leading_zeros ${tmp_array[2]})
    tmp_array=( ${stop_date//-/ } )
    stop_year=$(strip_leading_zeros ${tmp_array[0]})
    stop_month=$(strip_leading_zeros ${tmp_array[1]})
    stop_day=$(strip_leading_zeros ${tmp_array[2]})

    # make sure days follow start/stop assumptions
    if (( start_day != 1 )); then
        bail "get_number_of_chunks currently only supports start dates at the beginning of the month"
    fi
    if (( stop_day != $(days_in_month $stop_month) )); then
        bail "get_number_of_chunks currently only supports stop dates at the end of the month"
    fi

    # Figure out how many months lie between the two dates
    if (( stop_month >= start_month )); then
        full_years=$(( stop_year - start_year ))
        left_over_months=$(( stop_month - start_month + 1 ))
    else
        full_years=$(( stop_year - start_year - 1 ))
        left_over_months=$(( ( 12 - start_month + 1 ) + stop_month ))
    fi
    total_months=$(( full_years * 12 + left_over_months ))

    # check if the chunk size divides evenly
    if (( total_months % chunk_size != 0 )); then
        bail "The time between $start_date/$stop_date ($total_months months) does not divide evenly into chunks of $chunk_size months!"
    fi

    # get the number of chunks and return
    num_chunks=$(( total_months / chunk_size ))
    echo $num_chunks
}

function determine_job_dates(){
    # Given the simulation start date, the duration of each simulation job, and the number of
    #   chunks already ran, determine the job simulation dates
    #
    #   Assumes:
    #       - job_chunk_duration is given in months

    # input values
    local segment_start_date
    local job_chunk_duration
    local num_chunks_ran

    # output
    local job_start_date
    local job_stop_date

    # worker vars
    local arg
    local var
    local val
    local this_jobs_chunk_num
    local previous_jobs_stop_date
    local months_ran_after_this_job
    local months_ran_before_this_job
    for arg in "$@"; do
        case $arg in
            *=*)
                var=$(echo $arg | awk -F\= '{printf "%s",$1}')
                val=$(echo $arg | awk -F\= '{printf "%s",$2}')
                case $var in
                    segment_start_date) segment_start_date="$val"   ;;
                    job_chunk_duration) job_chunk_duration="$val"   ;;
                        num_chunks_ran) num_chunks_ran="$val"       ;;
                                     *) bail "Invalid command line arg --> $arg <--" ;;
                esac ;;
              *) bail "Invalid command line arg --> $arg <--" ;;
        esac
    done

    # make sure we got proper variables
    ! is_defined $segment_start_date    && bail "segment_start_date must be defined!"
    ! is_defined $job_chunk_duration    && bail "job_chunk_duration must be defined!"
    ! is_defined $num_chunks_ran        && bail "num_chunks_ran must be defined!"
    if ! [[ $segment_start_date =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
        bail "segment_start_date must be given in YYYY-MM-DD"
    fi
    if ! [[ $job_chunk_duration =~ ^[0-9]*$ ]]; then
        bail "job_chunk_duration must be given as an integer representing the number of months!"
    fi
    if ! [[ $num_chunks_ran =~ ^[0-9]*$ ]]; then
        bail "num_chunks_ran must be given as an integer!"
    fi

    # determine dates!
    months_ran_before_this_job=$(( num_chunks_ran * job_chunk_duration ))
    this_jobs_chunk_num=$(( num_chunks_ran + 1 ))
    months_ran_after_this_job=$(( this_jobs_chunk_num * job_chunk_duration ))
    if (( num_chunks_ran == 0 )); then
        job_start_date=${segment_start_date}
    else
        # first we determine the end of the previous job, and then increment day by one
        previous_jobs_stop_date=$( calc_chunk_stop_date $segment_start_date $months_ran_before_this_job )
        job_start_date=$( increment_day $previous_jobs_stop_date 1 )
    fi
    job_stop_date=$( calc_chunk_stop_date $segment_start_date $months_ran_after_this_job )

    # return!
    echo $job_start_date $job_stop_date
}


function get_file_entries(){
    # Throughout the CanESM infrastructure, the script 'make_file_name_list' is used
    #   a lot to create lists of files following various specifications (prefixes, suffixes, runid,
    #   date, etc). This tool creates a file containing a bunch of information, but importantly
    #   has a bunch of file[0-9]+=filename entries.
    #
    # This function extracts all those entries
    local filelist_file=$1
    local filelist

    if is_zero_size $filelist_file; then
        bail "get_file_entries: $filelist_file is empty or doesn't exist!"
    fi

    filelist=$(grep -Po --color=never "file[0-9]+=\K.*" $filelist_file)
    if ! is_defined $filelist; then
        bail "get_file_entries: no file entries found in $filelist_file!"
    fi
    echo $filelist
}

function delete_database_files(){
    # Function to take in either:
    #   - a space deliminted list of filenames, or
    #   - a file containing filenames
    #
    # and delete them from the file database.
    #
    #   ex:
    #       delete_database_files -f filelist.txt
    #
    # Note:
    #   - requires access to 'fdb' tool
    #   - filenames shouldn't include paths - just the saved filenames
    local flag
    local filelist
    local f
    local filelist_file
    local input_method

    while getopts f: flag; do
        case $flag in
            f) filelist_file="$OPTARG" ;;
            ?) bail "Invalid flag --> $flag <---";;
        esac
    done
    shift $(( OPTIND - 1 ))
    filelist=$@

    # make sure we got one input method
    if is_defined $filelist && is_defined $filelist_file; then
        bail "delete_database_file only accepts either a text file of filenames, or space delimited list at the command line!"
    fi

    # if we got a list of files at the command line, create a temporary file to be
    #   used by fdb mdelete
    if is_defined $filelist; then
        filelist_file=.tmp_delete_database_files.txt
        rm -f $filelist_file
        touch  $filelist_file
        for f in $filelist; do
            # only put in the list when the file exist
            fdb exists $f && echo $f >> $filelist_file ||
               echo "$f does not exist.. will not attempt to delete.."

        done
    fi

    # delete files (execute only if at least one file is in the $filelist_file)
    [[ -s $filelist_file ]] && fdb mdelete -f $filelist_file
    rm -f $filelist_file
}

function get_list_of_cmorized_netcdf_files(){
    # given chunk stop/start dates, get list of associated cmorized netcdf files
    #   within the given data directory
    #
    #   Notes:
    #       - due to an issue in the model, some 3hr files come out with end dates
    local data_directory
    local filelist
    local chunk_start_date
    local chunk_start_year
    local chunk_start_month
    local chunk_stop_date
    local chunk_stop_year
    local chunk_stop_month
    local include_conversion_logs
    local include_fixed_files
    local default_netcdf_pattern
    local fixed_file_netcdf_pattern
    local TO_DEPRECATE_6hr_pattern
    local TO_DEPRECATE_6hr_start_date
    local TO_DEPRECATE_6hr_start_year
    local TO_DEPRECATE_6hr_start_month
    local TO_DEPRECATE_3hr_pattern
    local TO_DEPRECATE_3hr_stop_date
    local TO_DEPRECATE_3hr_stop_year
    local TO_DEPRECATE_3hr_stop_month
    local flag arg var val
    local tmp_array

    # set defaults
    include_conversion_logs=0
    include_fixed_files=0

    # parse arguments/flags
    #   - flags
    OPTIND=1
    while getopts ":cf" flag; do
        case $flag in
            c) include_conversion_logs=1;;
            f) include_fixed_files=1    ;;
            ?) bail "Invalid flag ---> $flag <---" ;;
        esac
    done
    shift $(( OPTIND - 1 ))
    #   - arguments
    for arg in "$@"; do
        case $arg in
            *=*)
                var=$(echo $arg | awk -F\= '{printf "%s",$1}')
                val=$(echo $arg | awk -F\= '{printf "%s",$2}')
                case $var in
                    chunk_start_date) chunk_start_date="$val"   ;;
                     chunk_stop_date) chunk_stop_date="$val"    ;;
                      data_directory) data_directory="$val"     ;;
                                   *) bail "Invalid command line arg --> $arg <--" ;;
                esac ;;
              *) bail "Invalid command line arg --> $arg <--" ;;
        esac
    done

    # dates must match YYYY-MM-DD
    if ! [[ $chunk_start_date =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || ! [[ $chunk_stop_date =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
        bail "get_list_of_cmorized_netcdf_files requires dates given in YYYY-MM-DD format"
    fi
    if ! is_defined $data_directory; then
        bail "get_list_of_cmorized_netcdf_files requires a root data directory!"
    fi

    # get necessary date strings
    TO_DEPRECATE_3hr_stop_date=$(increment_day $chunk_stop_date 1)
    TO_DEPRECATE_6hr_start_date=$(increment_day $chunk_start_date -1)
    tmp_array=( ${chunk_start_date//-/ } )
    chunk_start_year=${tmp_array[0]}
    chunk_start_month=${tmp_array[1]}
    tmp_array=( ${chunk_stop_date//-/ } )
    chunk_stop_year=${tmp_array[0]}
    chunk_stop_month=${tmp_array[1]}
    tmp_array=( ${TO_DEPRECATE_3hr_stop_date//-/ } )
    TO_DEPRECATE_3hr_stop_year=${tmp_array[0]}
    TO_DEPRECATE_3hr_stop_month=${tmp_array[1]}
    tmp_array=( ${TO_DEPRECATE_6hr_start_date//-/ } )
    TO_DEPRECATE_6hr_start_year=${tmp_array[0]}
    TO_DEPRECATE_6hr_start_month=${tmp_array[1]}

    # find files!
    default_netcdf_pattern='*_'${chunk_start_year}'*'-${chunk_stop_year}'*'
    TO_DEPRECATE_3hr_pattern="*_"${chunk_start_year}'*'-${TO_DEPRECATE_3hr_stop_year}${TO_DEPRECATE_3hr_stop_month}'*'
    TO_DEPRECATE_6hr_pattern="*_"${TO_DEPRECATE_6hr_start_year}${TO_DEPRECATE_6hr_start_month}'*'-${chunk_stop_year}'*'
    if (( include_conversion_logs == 1 )); then
        filelist="${data_directory}/conv_logs/${chunk_start_year}${chunk_start_month}_${chunk_stop_year}${chunk_stop_month}.tar.gz"
    else
        filelist=""
    fi
    filelist="${filelist} $(find $data_directory -name "$default_netcdf_pattern")"
    filelist="${filelist} $(find $data_directory -name "$TO_DEPRECATE_3hr_pattern")"
    filelist="${filelist} $(find $data_directory -name "$TO_DEPRECATE_6hr_pattern")"
    if (( include_fixed_files == 1 )); then
        fixed_file_netcdf_pattern='.*_fx_.*\|.*_Ofx_.*\|.*_Efx_.*\|.*_AERfx_.*\|.*_IfxAnt_.*\|.*_IfxGre_.*'
        filelist="${filelist} $(find $data_directory -regex "$fixed_file_netcdf_pattern")"
    fi
    echo $filelist
}

# These are new functions, for use with imsi and improved timer support,
# including second precision, no assumption of monthly chunking, and flexible calendars
# It also includes some conceptual things from branch of @rcs001 called "generalized-dates"
# which has never been merged.
# Some functions are near duplications of those above - necessary to carry the two
# systems in parallel. The older ones should be retired once possible.
#NCS July 2024

iso8061_date_format_regex='^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$'

function get_start_stop_times_from_file_by_index() {
    # Read start and stop dates from a file by index (linenumber), using zero indexing
    # Each lines must have a comma separated START,END where
    # each dates is specified as an iso8061 date time string (YYYY-MM-DD HH:MM:SS)
    #
    # INPUTS:
    # 1: File to read
    # 2. Index (linenumber to extract)
    #
    # Returns (tuple-like[str]) in the same iso8061 input format:
    # START_TIME END_TIME # NCS - actually this is wrong, currently it is returning RESTART_DATE, START_DATE, STOP_DATE

  local file=$1
  local index=$2

  # Read the file into an array
  readarray -t START_STOP_DATES < "$file"

  # Get the specific start-stop date based on the index
  local THIS_START_STOP_DATE=${START_STOP_DATES[$index]}

  # This is not doing anything. May as well just reutrn THIS_START_STOP_DATE (NCS note to fix)
  IFS=,  read -r START_TIME STOP_TIME <<< "$THIS_START_STOP_DATE"

  # Return the start and end times
  echo "$START_TIME,$STOP_TIME"
}

function split_date(){
    # Take in a given date iso8061 format date-time string and split it into the individual units
    # down to second precision
    #
    # Inputs:
    # An iso8061 datetime string (YYYY-MM-DD HH:MM:SS)
    #
    # Returns (tuple-like[str]) split YYYY MM DD HH MM SS

    local input_date
    local input_date_array
    local local_date_format_regex
    local_date_format_regex='^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$' # YYYY-MM-DD HH:MM:SS
    input_date=$1

    if [ -z "$input_date" ]; then
        echo "split_date expects an input date!" >&2
        return 1
    fi
    if ! [[ $input_date =~ $local_date_format_regex ]]; then
        echo "split_date expects dates as YYYY-MM-DD HH:MM:SS" >&2
        return 1
    fi

    IFS='-: ' read -r year month day hour minute second <<< "$input_date"
    echo "$year $month $day $hour $minute $second"
}

function set_env_chunk_dates(){
    # inputs
    local dates_file
    local loop_index
    local prefix

    # worker vars
    local job_dates
    local arg
    local var
    local val

    declare -A job_vars

    # parse arguments
    for arg in "$@"; do
        case $arg in
            *=*)
                var=$(echo $arg | awk -F= '{printf "%s",$1}')
                val=$(echo $arg | awk -F= '{printf "%s",$2}')
                case $var in
                    dates_file) dates_file="$val" ;;
                    loop_index) loop_index="$val" ;;
                    prefix) prefix="$val";;
                    *) bail "Invalid command line arg --> $arg <--" ;;
                esac ;;
            *) bail "Invalid command line arg --> $arg <--" ;;
        esac
    done

    # make sure we got proper variables
    ! is_defined $dates_file && bail "dates_file must be defined!"
    ! is_defined $loop_index && bail "loop_index must be defined!"
    ! is_defined $prefix && bail "prefix must be defined!"

    # Read the job dates from file, given a loop index
    job_dates=$(get_start_stop_times_from_file_by_index "$dates_file" "$loop_index")
    IFS=',' read -r -a job_dates_array <<< "$job_dates"

    # Function to set values in the associative array
    function set_date_var {
        local prefix=$1
        local suffix=$2
        local value=$3
        eval "${prefix}_${suffix}=\"${value}\""
    }

    # Access the array elements
    set_date_var "$prefix" "start_date" "${job_dates_array[1]}"
    job_start_date_array=( $( split_date "${job_dates_array[1]}" ) )
    set_date_var "$prefix" "start_year" "$(strip_leading_zeros ${job_start_date_array[0]})"
    set_date_var "$prefix" "start_month" "$(strip_leading_zeros ${job_start_date_array[1]})"
    set_date_var "$prefix" "start_day" "$(strip_leading_zeros ${job_start_date_array[2]})"
    set_date_var "$prefix" "start_hour" "$(strip_leading_zeros ${job_start_date_array[3]})"
    set_date_var "$prefix" "start_YYYY" "${job_start_date_array[0]}"
    set_date_var "$prefix" "start_MM" "${job_start_date_array[1]}"
    set_date_var "$prefix" "start_DD" "${job_start_date_array[2]}"
    set_date_var "$prefix" "start_HH" "${job_start_date_array[3]}"

    # Stop date
    set_date_var "$prefix" "stop_date" "${job_dates_array[2]}"
    job_stop_date_array=( $( split_date "${job_dates_array[2]}" ) )
    set_date_var "$prefix" "stop_year" "$(strip_leading_zeros ${job_stop_date_array[0]})"
    set_date_var "$prefix" "stop_month" "$(strip_leading_zeros ${job_stop_date_array[1]})"
    set_date_var "$prefix" "stop_day" "$(strip_leading_zeros ${job_stop_date_array[2]})"
    set_date_var "$prefix" "stop_hour" "$(strip_leading_zeros ${job_stop_date_array[3]})"
    set_date_var "$prefix" "stop_YYYY" "${job_stop_date_array[0]}"
    set_date_var "$prefix" "stop_MM" "${job_stop_date_array[1]}"
    set_date_var "$prefix" "stop_DD" "${job_stop_date_array[2]}"
    set_date_var "$prefix" "stop_HH" "${job_stop_date_array[3]}"

    # Restart date
    set_date_var "$prefix" "restart_date" "${job_dates_array[0]}"
    restart_date_array=( $( split_date "${job_dates_array[0]}" ) )
    set_date_var "$prefix" "restart_year" "$(strip_leading_zeros ${restart_date_array[0]})"
    set_date_var "$prefix" "restart_month" "$(strip_leading_zeros ${restart_date_array[1]})"
    set_date_var "$prefix" "restart_day" "$(strip_leading_zeros ${restart_date_array[2]})"
    set_date_var "$prefix" "restart_hour" "$(strip_leading_zeros ${restart_date_array[3]})"
    set_date_var "$prefix" "restart_YYYY" "${restart_date_array[0]}"
    set_date_var "$prefix" "restart_MM" "${restart_date_array[1]}"
    set_date_var "$prefix" "restart_DD" "${restart_date_array[2]}"
    set_date_var "$prefix" "restart_HH" "${restart_date_array[3]}"

}


function date_precedes_seconds(){
    local date1 date2 date1_array date2_array
    local date1_year date1_month date1_day date1_hour date1_minute date1_second
    local date2_year date2_month date2_day date2_hour date2_minute date2_second
    date1=$1
    date2=$2
    echo "Debug: Comparing date1=$date1 to date2=$date2" >&2
    if [[ $# -ne 2 ]]; then
        >&2 echo "date_precedes: illegal number of input parameters"
        return 3
    fi
    if ! [[ $date1 =~ $iso8061_date_format_regex ]] || ! [[ $date2 =~ $iso8061_date_format_regex ]]; then
        >&2 echo "date_precedes: input dates must be in format YYYY-MM-DD HH:MM:SS"
        return 3
    fi
    date1_array=( $( split_date "$date1" ) )
    date2_array=( $( split_date "$date2" ) )
    date1_year=$( strip_leading_zeros ${date1_array[0]} )
    date1_month=$( strip_leading_zeros ${date1_array[1]} )
    date1_day=$( strip_leading_zeros ${date1_array[2]} )
    date1_hour=$( strip_leading_zeros ${date1_array[3]} )
    date1_minute=$( strip_leading_zeros ${date1_array[4]} )
    date1_second=$( strip_leading_zeros ${date1_array[5]} )
    date2_year=$( strip_leading_zeros ${date2_array[0]} )
    date2_month=$( strip_leading_zeros ${date2_array[1]} )
    date2_day=$( strip_leading_zeros ${date2_array[2]} )
    date2_hour=$( strip_leading_zeros ${date2_array[3]} )
    date2_minute=$( strip_leading_zeros ${date2_array[4]} )
    date2_second=$( strip_leading_zeros ${date2_array[5]} )
    echo "Debug: date1: $date1_year-$date1_month-$date1_day $date1_hour:$date1_minute:$date1_second" >&2
    echo "Debug: date2: $date2_year-$date2_month-$date2_day $date2_hour:$date2_minute:$date2_second" >&2
    if (( date1_year < date2_year )); then
        return 0
    elif (( date1_year > date2_year )); then
        return 1
    elif (( date1_year == date2_year )); then
        if (( date1_month < date2_month )); then
            return 0
        elif (( date1_month > date2_month )); then
            return 1
        elif (( date1_month == date2_month )); then
            if (( date1_day < date2_day )); then
                return 0
            elif (( date1_day > date2_day )); then
                return 1
            elif (( date1_day == date2_day )); then
                if (( date1_hour < date2_hour )); then
                    return 0
                elif (( date1_hour > date2_hour )); then
                    return 1
                elif (( date1_hour == date2_hour )); then
                    if (( date1_minute < date2_minute )); then
                        return 0
                    elif (( date1_minute > date2_minute )); then
                        return 1
                    elif (( date1_minute == date2_minute )); then
                        if (( date1_second < date2_second )); then
                            return 0
                        elif (( date1_second > date2_second )); then
                            return 1
                        elif (( date1_second == date2_second )); then
                            return 2
                        fi
                    fi
                fi
            fi
        fi
    fi
    return 3
}

function is_within_range() {
    local date1=$1
    local date2=$2
    local comparison_type=$3
    date_precedes_seconds "$date1" "$date2"
    comparison_result=$?
    echo "Debug: date1=$date1, date2=$date2, comparison_result=$comparison_result" >&2
    case $comparison_type in
        "start")
            [[ $comparison_result -eq 0 || $comparison_result -eq 2 ]]
            ;;
        "stop")
            [[ $comparison_result -eq 0 || $comparison_result -eq 2 ]]
            ;;
    esac
}

function with_venv() {
    local venv_path="$1"
    shift
    ( source "$venv_path/bin/activate" && "$@" )
}

function is_file_or_valid_link() {
    local obj
    local exit_status
    obj=$1
    if [[ -L $obj ]]; then
        obj=$(readlink $obj)
    fi
    if [[ -e $obj ]]; then
        exit_status=0
    else
        exit_status=1
    fi
    return $exit_status
}

reformat_imsi_logfile_for_runlog() {
    # Reformat the imsi log metadata file so that the .imsi/states
    # hash contains the msg and log_datetime inside of that key level.
    # If ".imsi/states" is missing entirely, creates the key and empty value.
    # Additionally append:
    #    - state has into metdata
    #    - job datetime into state

    local input="$1"
    local output="$2"

    jq '
    if has(".imsi/states") then
        .run_tracker.metadata.user as $u   # FIXME/TODO
        | .[".imsi/states"] as $top
        | ($top
        | to_entries
        | map(select(.key != "msg" and .key != "log_datetime"))
        | .[0].key) as $state_key

        # special handling for run_storage_dir
        # FIXME/TODO remove once available: https://gitlab.science.gc.ca/CanESM/imsi/-/merge_requests/129
        | .run_tracker.metadata.location.run_storage_dir |= gsub("\\$\\{USER\\}"; $u)

        # copy msg/date to level down
        | .[".imsi/states"][$state_key].msg  = .[".imsi/states"].msg
        | .[".imsi/states"][$state_key].log_datetime = .[".imsi/states"].log_datetime

        # copy run date into level down
        | .[".imsi/states"][$state_key].job_start_date = .run_tracker.metadata.model_run_sequence.current_job_start

        # copy state key into metadata
        | .run_tracker.metadata.model_run_sequence.current_imsi_state_hash = $state_key

        # delete top‑level msg/date
        | del(.[".imsi/states"].msg, .[".imsi/states"].log_datetime)

        # enforce order: msg, date, then the rest
        | .[".imsi/states"][$state_key] |= (
            to_entries
            | (map(select(.key == "job_start_date"))
            + map(select(.key == "msg"))
            + map(select(.key == "log_datetime"))
            + map(select(.key != "job_start_date" and .key != "msg" and .key != "log_datetime")))
            | map({(.key): .value}) | add
        )
    else
        # if states were missing, add empty
        .["imsi/states"] = {}
    end
    ' ${input} > ${output}
}

# for Run Tracker
merge_runlog_for_tracking() {
    # merge the imsi log metadata files together, such that:
    #   metadata taken from the newest file (from update)
    #      except init_systime (from previous)
    #   .imsi/states information is merged

    local update="$1"
    local previous="$2"
    local output="${3:-$2}"

    local tmpfile=$(mktemp)

    jq -n \
        --argfile u "$update" \
        --argfile p "$previous" '
        {
        run_tracker: {
            metadata: (
            $p.run_tracker.metadata
            + ($u.run_tracker.metadata
                | {tracking_systime}
                | with_entries(select(.value != null))
                )
            )
        },
        ".imsi/states": ($p[".imsi/states"] * $u[".imsi/states"])
        }
    ' > "$tmpfile" && mv "$tmpfile" "$output"
}
