Variant of 3fe7611 used only for this offline check, never committed as code: the assist-step guard in
`assist_with_lidar` disabled (`if self.lidar_last_fix_guard and abs(bearing - latest_fix[1]) > ...` changed to
`if False and ...`). Everything else in 3fe7611 is unchanged: the covered-motion guard, `edge_exit` for camera
fixes only, `edge_rad` validation and the logs. The LF md5 of the variant node is e88ed442 (stamped in every row).
