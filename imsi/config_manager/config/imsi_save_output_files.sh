# Imsi created output files
 # Saving files/dirs from: CanAM save OUTGCM ${model}gcm
 save OUTINV ${model}inv
 save OUT3HR ${model}3hr
 save OUTCTM ${model}ctm
 save AGCMRS ${model_rs}agcmrs
 save TRACERS_INFO ${model_rs}tracers_info
 # Saving files/dirs from: CanCPL save CPLRS ${model_rs}cplrs
 # Saving files/dirs from: CanNEMO save 1m_grid_T ${model}1m_grid_t
 save 1m_grid_U ${model}1m_grid_u
 save 1m_grid_V ${model}1m_grid_v
 save 1m_grid_W ${model}1m_grid_w
 save 1m_ptrc_T ${model}1m_ptrc_t
 save 1m_diad_T ${model}1m_diad_t
 save 1m_icemod ${model}1m_icemod
 save 1m_grid_T_ar6 ${model}1m_grid_t_ar6
 save 1m_grid_U_ar6 ${model}1m_grid_u_ar6
 save 1m_grid_V_ar6 ${model}1m_grid_v_ar6
 save 1m_grid_W_ar6 ${model}1m_grid_w_ar6
 save 1d_grid_T_ar6 ${model}1d_grid_t_ar6
 save 1d_grid_U_ar6 ${model}1d_grid_u_ar6
 save 1d_grid_V_ar6 ${model}1d_grid_v_ar6
 save 1y_grid_T_ar6 ${model}1y_grid_t_ar6
 save 3h_grid_T_ar6 ${model}3h_grid_t_ar6
 save 1d_icemod ${model}1d_icemod
 save 1d_diaptr ${model}1d_diaptr
 save mesh_mask ${model}mesh_mask
 save ${runid}_1m_*[0-9]_*[0-9]_scalar_ar6.nc ${model}scalar_ar6.nc
 save tiled_nemors ${model_rs}tiled_nemors
