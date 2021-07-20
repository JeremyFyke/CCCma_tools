# library of useful shell functions to be used in the CanESM sequencing
function bail(){
    >&2 echo " *** ERROR *** " 
    >&2 echo "  $1"
    exit 1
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

# mod_nl is used to change namelist values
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

function update_nemo_counters(){
    set -e
    # Update nemo counters for the given start/stop dates, where the start/dates are 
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

    # input params
    local start_date
    local stop_date
    local ref_date
    local nemo_timestep 
    local namelist_file
    local job_no
    local restart_freq

    # worker vars
    local var val arg
    local timesteps_between_start_stop
    local timesteps_between_ref_start
    local start_year start_month
    local remainder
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
    is_defined $start_date      || bail "update_nemo_counters: start_date variable is empty" 
    is_defined $stop_date       || bail "update_nemo_counters: stop_date variable is empty" 
    is_defined $nemo_timestep   || bail "update_nemo_counters: nemo_timestep variable is empty!"
    is_defined $namelist_file   || bail "update_nemo_counters: namelist_file variable is empty!"

    # set optional vars
    ! is_defined $ref_date      && ref_date=$start_date                     # counters will be set from the very beginning of the calendar
    ! is_defined $job_no        && job_no=1
    ! is_defined $restart_freq  && restart_freq="set_to_total_step_count"   # make restart be output at final step count
    ! is_defined $output_freq   && output_freq="set_to_total_step_count"    # output at final step count

    # make sure timestep divides cleanly into 1 day
    remainder=$(( (3600*24) % nemo_timestep ))
    if (( remainder != 0 )); then
        bail "update_nemo_counters: the given timestep must divide into 24 hours cleanly!"
    fi

    # determine days between dates
    timesteps_between_start_stop=$( calc_steps_between $start_date $stop_date $nemo_timestep )

    # determine the reference step number (initial step counter)
    if [[ $ref_date == $start_date ]]; then
        # start counter from 1
        timesteps_between_ref_start=1
    else
        timesteps_between_ref_start=$( calc_steps_between $ref_date $start_date $nemo_timestep )
    fi

    # set nemo specific vars
    nn_no=$job_no
    nn_it000=$timesteps_between_ref_start # initial iterate
    nn_itend=$(( timesteps_between_ref_start + timesteps_between_start_stop ))
    if [[ $restart_freq == "set_to_total_step_count" ]]; then
        nn_stock=$timesteps_between_start_stop
    else
        nn_stock=$restart_freq
    fi
    if [[ $output_freq == "set_to_total_step_count" ]]; then
        nn_write=$timesteps_between_start_stop
    else
        nn_write=$output_freq
    fi
    #-- get nemo start date by converting YYYY-MM-DD to YYYYMMDD
    nn_date0=$(echo $start_date | sed "s/-//g")
     
    # make namelist mods 
    mod_nl $namelist_file nn_no nn_it000 nn_itend nn_stock nn_write nn_date0
}

function update_coupler_counters(){
    set -e
    # values that get updated in namelist
    local env_run_start_year
    local env_run_start_month
    local env_run_stop_year
    local env_run_stop_month

    # input params
    local start_date
    local stop_date
    local namelist_file

    # worker vars
    local start_date_array stop_date_array
    for arg in "$@"; do
        case $arg in
            *=*)
                var=$(echo $arg | awk -F\= '{printf "%s",$1}')
                val=$(echo $arg | awk -F\= '{printf "%s",$2}')
                case $var in
                         start_date) start_date="$val";;        # YYYY-MM-DD
                          stop_date) stop_date="$val";;         # YYYY-MM-DD
                      namelist_file) namelist_file="$val" ;;    # absolute path to namelist file
                                  *) bail "Invalid command line arg --> $arg <--" ;;
                esac ;;
              *) bail "Invalid command line arg --> $arg <--" ;;
        esac
    done
    is_defined $start_date      || bail "update_coupler_counters: start_date is empty" 
    is_defined $stop_date       || bail "update_coupler_counters: stop_date is empty" 
    is_defined $namelist_file   || bail "update_coupler_counters: namelist_file is empty!"

    start_date_array=( ${start_date//-/ } )
    stop_date_array=( ${stop_date//-/ } )
    env_run_start_year=${start_date_array[0]}
    env_run_start_month=${start_date_array[1]}
    env_run_stop_year=${stop_date_array[0]}
    env_run_stop_month=${start_date_array[1]}
    mod_nl $namelist_file env_run_start_year env_run_start_month env_run_stop_year env_run_stop_month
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
    is_defined $start_date      || bail "update_agcm_counters: start_date is empty" 
    is_defined $stop_date       || bail "update_agcm_counters: stop_date is empty" 
    is_defined $agcm_timestep   || bail "update_agcm_counters: agcm_timestep is empty!"
    is_defined $namelist_file   || bail "update_agcm_counters: namelist_file is empty!"

    # set optional vars
    if ! is_defined $ref_date; then
        ref_date="0001-01-01" # counters will be set from the very beginning of the calendar
    fi

    # make sure timestep divides cleanly into 1 day
    remainder=$(( (3600*24) % agcm_timestep ))
    if (( remainder != 0 )); then
        bail "update_agcm_counters: the given timestep must divide into 24 hours cleanly!"
    fi

    # determine days between dates
    timesteps_between_start_stop=$( calc_steps_between $start_date $stop_date $agcm_timestep )

    # determine the reference step number (initial step counter)
    if [[ $ref_date == $start_date ]]; then
        # start counter from 1
        time_steps_between_ref_start=1
    else
        timesteps_between_ref_start=$( calc_steps_between $ref_date $start_date $agcm_timestep )
    fi

    # set agcm specific vars
    kfinal=$(( timesteps_between_ref_start + timesteps_between_start_stop)) # final iterate - initial iterate currently
                                                                            #   in restart
    # make namelist mods
    mod_nl ${namelist_file} kfinal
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
        bail "calc_steps_between: requires three arguments START_DATE END_DATE TIMESTEP"
    fi

    # make sure timestep divides cleanly into 1 day
    remainder=$(( (3600*24) % timestep ))
    if (( remainder != 0 )); then
        bail "calc_steps_between: the given timestep must divide into 24 hours cleanly!"
    fi

    # determine timesteps per day
    timesteps_per_day=$(( 3600*24 / timestep ))

    # get days between
    days_between_dates=$( days_between $start_date $end_date )

    # determine total timesteps between dates and return
    steps_between_dates=$(( days_between_dates * timesteps_per_day ))
    echo $steps_between_dates 
}

function convert_to_julian_day(){
    set -e
    # take in a month/day and return the julian day for the year
    #   i.e. Feb 1st would be the 32nd day of the year.
    local month
    local day
    local dayofyear
    local m
    month=$1
    day=$2
    if ! is_defined $month || ! is_defined $day; then
        bail "convert_to_julian_day: requires both month and day!"
    fi
    if (( month > 12 || month < 1 )) || (( day > $( days_in_month $month ) || day < 1 )); then
        bail "convert_to_julian_day: invalid month/day combo! -> $month : $day"
    fi

    # determine julian day by counter for each month
    dayofyear=$day 
    if ! (( month == 1 )); then
        # need to loop through all months prior to the given one to get contribution
        for m in $(seq 1 $(( month - 1 ))); do
            dayofyear=$(( dayofyear + $( days_in_month $m ) ))
        done
    fi
    echo $dayofyear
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
    local start_julian_day stop_julian_day
    local total_days
    start_date=$1
    stop_date=$2

    # make sure we got arguments
    if ! is_defined $start_date || ! is_defined $stop_date; then
        bail "days_between: requires both a start_date (first positional arg) and stop_date (second positional arg)!"
    fi
    # make sure we have the right format -> YYYY-MM-DD
    if ! [[ $start_date =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || ! [[ $stop_date =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
        bail "days_between: the given dates must be given in the following format YYYY-MM-DD"    
    fi

    # parse dates by splitting on '-' and pulling necessary fields
    start_date_array=( ${start_date//-/ } )
    stop_date_array=( ${stop_date//-/ } )
    start_year=${start_date_array[0]}
    start_month=${start_date_array[1]}
    start_day=${start_date_array[2]}
    stop_year=${stop_date_array[0]}
    stop_month=${stop_date_array[1]}
    stop_day=${stop_date_array[2]}

    # make sure stop_date > start_date
    if (( start_year > stop_year )) || 
       (( start_year == stop_year && start_month > stop_month )) || 
       (( start_year == stop_year && start_month == stop_month && start_day > stop_day )) ; then
        bail "days_between: the given start_date, $start_date, is after the given stop_date, $stop_date!"
    fi

    # bail if any non-valid days given
    if (( start_month > 12 || stop_month > 12 )) ||         # months > 12
       (( start_month < 1  || stop_month < 1  )) ||         # months < 1
       (( start_day   < 1  || stop_day   < 1  )) ||         # days   < 1
       (( start_day > $( days_in_month $start_month ) )) || # days outside valid days for given month
       (( stop_day  > $( days_in_month $stop_month  ) )); then
        bail "days_between: invalid date!"
    fi

    # convert the given month/day combos into day of year (i.e. December 30 = day 364 ) 
    start_julian_day=$( convert_to_julian_day $start_month $start_day )
    stop_julian_day=$( convert_to_julian_day $stop_month $stop_day )

    # calculate total days and output (1 is added because we include the stop day)
    total_days=$(( ( stop_year - start_year )*365 + ( stop_julian_day - start_julian_day ) + 1 ))
    echo $total_days
}
