# Outdoor odometry, localization and SLAM for a low-cost farm robot (failure mode 6: reliable localization and return-to-start)

System assumed: differential drive with ZLAC8015D hub-motor driver (currently open-loop dead reckoning from commanded RPM), no IMU, YDLIDAR Tmini Pro 2D LiDAR at about 0.7 m, slam_toolbox already producing a 6.3 x 6.0 m map, urban farm (concrete walkways, vegetation, few structures), ROS 2 Humble on a CPU-only UP Board. Research date: 2026-12-02. Research budget was limited (about 20 tool calls), so several numbers are flagged as gaps rather than guessed.

## Q1. Real wheel-encoder odometry from the ZLAC8015D (Modbus) and UMBmark calibration

### Takeaway
The ZLAC8015D already exposes signed RPM feedback and 32-bit encoder position counts over the same Modbus RTU link the robot uses for commands. Reading them (registers 0x20AB/0x20AC and 0x20A7 to 0x20AA) replaces "commanded-speed" dead reckoning with measured odometry at zero hardware cost. A UMBmark square-path calibration then removes most of the systematic error (wheel-diameter ratio and wheelbase).

### Cited Findings
- The ZLAC8015D speaks Modbus RTU over RS485. The node address is 0 to 127 (default 1), and it supports function codes 0x03 (read multiple), 0x06 (write single) and 0x10 (write multiple). — [ZLAC8015D RS485 manual (Fab Academy copy)](https://fabacademy.org/2025/labs/rwanda/students/reginald-itiseng/Final_Project/motor%20driver%20data%20sheets/485_help.pdf)
- Register map used by the open-source `ZLAC8015D_python` driver:
  - CONTROL_REG 0x200E, OPR_MODE 0x200D
  - L/R_CMD_RPM 0x2088/0x2089, L/R_FB_RPM 0x20AB/0x20AC
  - L_FB_POS_HI/LO 0x20A7/0x20A8, R_FB_POS_HI/LO 0x20A9/0x20AA
  - L/R_FAULT 0x20A5/0x20A6, accel/decel times 0x2080 to 0x2083

  — [rasheeddo/ZLAC8015D_python source](https://raw.githubusercontent.com/rasheeddo/ZLAC8015D_python/master/zlac8015d/ZLAC8015D.py)
- Scaling in that driver:
  - RPM feedback is a signed int16 divided by 10, so the unit is 0.1 rpm.
  - Position is int32 = (hi << 16) | lo.
  - Distance = pulses / cpr × travel_in_one_rev, with `cpr = 16385` and `travel_in_one_rev = 0.655` m (the 8-inch default wheel).
  - One 4-register read starting at 0x20A7 returns both wheels' tick counts.

  — [ZLAC8015D_python source](https://raw.githubusercontent.com/rasheeddo/ZLAC8015D_python/master/zlac8015d/ZLAC8015D.py)
- Mode limits: RPM feedback (`get_rpm`) works only in velocity-control mode ("couldn't get feedback if in position control mode"). `get_wheels_travelled()` (position counts) works in both modes. — [ZLAC8015D_python README](https://github.com/rasheeddo/ZLAC8015D_python); also noted by [Hosei orange2022 fork](https://gitbucket.ikko-lab.k.hosei.ac.jp/tsukuba2022/orange2022/tree/master/src/ZLAC8015D_python)
- Ready-made packages:
  - `zlac_ros2` is a ROS 2 RS485 library meant for a ros2_control hardware interface, with CI badges for Foxy, Humble, Iron and Rolling. Its README does not say whether it publishes odometry. — [JosefGst/zlac_ros2](https://github.com/JosefGst/zlac_ros2)
  - `zlac8015d_ros` (Hosei) exposes control_mode (1 = relative position, 3 = speed RPM). — [zlac8015d_ros README](https://gitbucket.ikko-lab.k.hosei.ac.jp/tsukuba2022/zlac8015d_ros/blame/03d767afb8aa31d51656cb07477347db32ba55f3/README.md)
- This project's current bridge (`ros2_yolo_ws/scripts/MAIN/Control/zlac_joystick_bridge.py`) already uses minimalmodbus. It writes OPR_MODE 0x200D = 3 (velocity mode) and sends RPM to 0x2088/0x2089, and its comments note that 0x2088 drives the physical right wheel. It never reads the feedback registers. — local repo file (read during this research)
- UMBmark (Borenstein and Feng, 1996, IEEE T-RA, DOI 10.1109/70.544770) is a bidirectional (CW and CCW) square-path test for differential-drive robots. It isolates the two dominant systematic errors: wheel-diameter ratio (Ed) and wheelbase uncertainty (Eb). — [Borenstein and Feng paper PDF](https://cs.au.dk/~ocaprani/legolab/DigitalControl.dir/NXT/Lesson10.dir/paper58.pdf)
- Borenstein's positioning survey describes calibration as giving a 10- to 20-fold reduction in systematic odometry error. The snippet was truncated, so the context is unconfirmed. — [Borenstein et al., "Mobile robot positioning: sensors and techniques"](https://typeset.io/pdf/mobile-robot-positioning-sensors-and-techniques-10qidh8m54.pdf)
- Later low-cost odometry work calibrated wheel radius and wheelbase with UMBmark first, and calls it "a practical and useful scheme" for two-wheeled robots. — [SAGE IJARS paper](https://journals.sagepub.com/doi/pdf/10.5772/45712)

### Inferences
- Lowest-cost, highest-value fix: in the existing bridge, add one `read_registers(0x20A7, 4, functioncode=3)` per control cycle (and optionally 0x20AB, 2). Integrate the left/right tick deltas into a `nav_msgs/Odometry` on `/odom` plus the odom→base_link TF, and stop integrating commanded RPM. The left/right swap and sign flip already handled for commands must be mirrored for feedback.
- Ticks are better than RPM feedback for odometry: they are integral, and they don't alias when the read rate jitters. RPM feedback is useful as the twist (velocity) field and for the EKF.
- `cpr = 16385` in the reference driver looks like an off-by-one from 16384 (4096 lines × 4). Verify it empirically: rotate a wheel exactly 10 turns and read the delta. Measure the real wheel circumference too, because the robot's hub wheels may not be the 8-inch default.
- CPU cost is negligible (a Modbus RTU read of 4 registers at 115200 baud takes a few ms). The main risk is bus timing alongside the writes, so read and write in the same loop.
- Wheel slip on wet concrete and soil is non-systematic, so UMBmark will not remove it. That is why an IMU and scan matching are still needed.

### Gaps
- I could not decompress the official ZLAC8015D register table, so the addresses come from the open-source driver, not the vendor PDF. Encoder resolution (counts/rev) and the native RPM-feedback scaling should be confirmed against the vendor manual or by bench test.
- I did not confirm the exact UMBmark numerical improvement from the 1996 paper itself.

## Q2. Low-cost IMU plus robot_localization EKF

### Takeaway
Fusing gyro yaw rate with real wheel odometry in robot_localization is the standard ROS 2 recipe and mainly fixes heading drift and slip-induced yaw error. Published, setup-matched drift-reduction percentages are scarce. The BNO085 is anecdotally better than the BNO055 for yaw, but magnetometer heading is unreliable near steel structures, so fuse angular velocity, not absolute yaw.

### Cited Findings
- robot_localization is the standard ROS EKF/UKF package. Its design paper (Moore and Stouch, IAS-13) underlies `ekf_node` and `navsat_transform_node`. — [robot_localization IAS-13 paper](https://docs.ros.org/en/api/robot_localization/html/_downloads/1c51b4cda4ceb8a27476715a980a5ec2/robot_localization_ias13_revised.pdf)
- Field reports show that a badly configured fusion can be worse than wheel odometry alone ("/odometry/filtered result worst than only wheel odometry"). The common advice is that a noisy or biased IMU hurts, and that you should fuse yaw velocity from both wheel odometry and the IMU. — [ROS Answers 324129](https://answers.ros.org/question/324129/ekf_localization_node-wheel-odometry-and-imu-filter-output-odometryfiltered-result-worst-than-only-wheel-odometry/)
- IMU and wheel-odometry drift is unavoidable, and an EKF alone does not remove it (it needs absolute references). — [ROS Answers 321403](https://answers.ros.org/question/321403/robot_localization-estimate-drifts-for-a-stationary-robot-in-rviz/)
- Wheel encoders are a reliable short-term baseline but drift under slip. — [arXiv 2601.00275](https://arxiv.org/pdf/2601.00275); [arXiv 2403.13452](https://arxiv.org/pdf/2403.13452)
- FusionCore (2026) is a 23-state UKF for IMU, wheel, GPS and VSLAM in ROS 2. It was benchmarked against the robot_localization EKF/UKF on 12 NCLT sequences, but I did not retrieve its numbers. — [arXiv 2605.25239](https://arxiv.org/pdf/2605.25239)
- BNO085 vs BNO055:
  - Same hardware but different fusion firmware. — [Adafruit BNO085 guide](https://learn.adafruit.com/adafruit-9-dof-orientation-imu-fusion-breakout-bno085/overview)
  - One Bosch-community tester found the BNO085 had the lowest yaw drift (<5°), and recommended a closed-loop gyro such as the BMI088 for robots. — [Bosch community](https://community.bosch-sensortec.com/t5/user/viewprofilepage/user-id/15104/user-messages-feed/latest-contributions)
  - BNO055 users report sudden 20 to 90° yaw jumps every few minutes. — [Bosch community thread](https://community.bosch-sensortec.com/t5/MEMS-sensors-forum/BNO055-heading-drift-on-waves/m-p/7701)
  - BNO085 users report sudden ±150° yaw errors and heading that changes across power cycles. — [SparkFun forum](https://community.sparkfun.com/t/inaccurate-heading-and-calibration-issues-with-bno085-imu/47544)
- An unsourced blog figure gives typical BNO085 yaw drift of under 2°/min with the magnetometer off. It also notes that SlimeVR disables the magnetometer by default because of local field distortion. Treat this as low-reliability. — [RUNE blog](https://ikouchiha47.github.io/rune/02-sensor-wars)
- Even when gyros drift, the EKF "will never find a fit where the robot itself spins" if wheel odometry is fused, so encoders constrain yaw. — [HBRobotics "ROS2 IMUs" thread](https://groups.google.com/g/hbrobotics/c/4T_K_kDKD6E)

### Inferences
- Recommended config for Humble: one `ekf_node` (odom frame, `two_d_mode: true`).
  - Fuse wheel odometry vx (and vyaw) from the new encoder odometry.
  - Fuse IMU vyaw (gyro z) and optionally ax.
  - Do not fuse magnetometer absolute yaw in an urban farm with steel and concrete rebar.
  - Publish odom→base_link from the EKF and disable TF publishing in the wheel odometry node.
- The CPU load of a 2D EKF at 30 to 50 Hz is negligible on an UP Board (a few % of one core). This is a general expectation, not a measured value.
- Among the candidates, the BNO085 (game rotation vector, magnetometer off) and the ICM-20948 (raw gyro, let the EKF handle bias) are the sensible choices. The MPU-9250 is end-of-life. Bench-test yaw drift on the robot for 10 minutes while stationary and while turning.

### Gaps
- No credible published percentage drift reduction for "wheel + IMU EKF vs wheel only" on a comparable robot was found. A local A/B test (closed-loop return error with and without IMU) is needed.
- IMU street prices (BNO055, BNO085, ICM-20948 breakouts) were not verified in this session.

## Q3. 2D LiDAR odometry and SLAM (slam_toolbox tuning, Cartographer, KISS-ICP, rf2o, Hector), loop closure in vegetation

### Takeaway
For one 2D LiDAR on a CPU-only board, slam_toolbox (mapping, then `mode: localization` on the saved pose graph) remains the most integrated Humble option. Cartographer has the best accuracy evidence in simulated orchards but is harder to tune and less maintained on ROS 2. Hector is the lightest. rf2o can supply LiDAR odometry when wheel odometry is poor. KISS-ICP is 3D-oriented. Vegetation and sparse canopy are a known cause of 2D scan-matching degradation.

### Cited Findings
- slam_toolbox localization mode:
  - Loads a serialized pose graph and keeps a rolling buffer of recent scans; expired scans are removed without altering the map.
  - Set with `mode: localization` plus `map_file_name` and `map_start_at_dock` or `map_start_pose`.
  - Supports `/initialpose` (RViz 2D Pose Estimate).
  - The author warns it "requires quite a bit of tuning" and high-quality odometry, and recommends AMCL for most users.

  — [slam_toolbox README](https://github.com/SteveMacenski/slam_toolbox)
- slam_toolbox solver defaults: CeresSolver, SPARSE_NORMAL_CHOLESKY, JACOBI preconditioner, LEVENBERG_MARQUARDT, loss None. The author suggests SCHUR_JACOBI, and HuberLoss when odometry may slip. — [slam_toolbox README](https://github.com/SteveMacenski/slam_toolbox)
- slam_toolbox performance: mapping runs 5x+ real time up to about 30,000 sq ft and 3x up to about 60,000 sq ft (hardware unstated; the Ceres comparison used a low-power 7th-gen i7). The README makes no outdoor claims. — [slam_toolbox README](https://github.com/SteveMacenski/slam_toolbox)
- slam_toolbox is the default real-time mapping and localization solution in Nav2. — [arXiv 2307.15236, "From the Desks of ROS Maintainers"](https://arxiv.org/pdf/2307.15236)
- Orchard simulation (Gazebo) comparing Hector, GMapping and Cartographer:
  - Accuracy: Cartographer highest, then GMapping, then Hector.
  - Compute: Hector lowest, then Cartographer, then GMapping.
  - This is simulation only, not field data.

  — [Performance evaluation of 2D LiDAR SLAM in simulated orchards (Bohrium listing)](https://www.bohrium.com/paper-details/performance-evaluation-of-2d-lidar-slam-algorithms-in-simulated-orchard-environments/993693055758368780-1387)
- An outdoor agricultural navigation comparison (GMapping, Cartographer, RTAB-Map) notes these algorithms were "developed for indoor environments" and tested outdoors in agriculture. — [MDPI Sensors 24(8):2487](https://mdpi.com/1424-8220/24/8/2487)
- A greenhouse study found that traditional laser SLAM struggles to build accurate maps "due to the loss of contour information caused by map degradation in low-density canopies". It proposes an improved Cartographer. — [PMC10867628](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10867628/)
- rf2o_laser_odometry:
  - Dense scan alignment based on scan gradients (no correspondences), coarse-to-fine, with a covariance filter for featureless scenes.
  - Intended for robots with inaccurate base odometry; publishes odom at 10 Hz by default.
  - The ROS wiki lists it as released only in EOL ROS 1 distros; ROS 2 ports are community forks.

  — [ROS wiki rf2o](https://wiki.ros.org/rf2o); [ROS Answers 368174](https://answers.ros.org/answers/368174/revisions)
- KISS-ICP is a parameter-light LiDAR odometry pipeline with a ROS 2 wrapper (ROS 1 support ended at v0.3.0). It is built around 3D point-to-point ICP, and I found no confirmation of 2D LaserScan support. — [PRBonn/kiss-icp](https://github.com/PRBonn/kiss-icp)

### Inferences
- slam_toolbox tuning for feature-poor outdoor scenes. These are standard knobs, but I could not verify their defaults this session:
  - Raise `minimum_travel_distance`/`minimum_travel_heading` slightly so nodes are not added while stationary.
  - Cap `max_laser_range` to the Tmini Pro's reliable outdoor range (12 m spec) so noisy long returns from vegetation are ignored.
  - Keep `resolution` at 0.05 m.
  - Make loop closure stricter: higher `loop_match_minimum_chain_size` and `loop_match_minimum_response_fine`, so moving foliage cannot create false loops.
  - Use HuberLoss.
  - Most importantly, feed it good odometry (Q1 + Q2): correlative scan matching in sparse scenes falls back on the odometry prior.
- Fallback stack if slam_toolbox localization is fragile: map with slam_toolbox, save the occupancy map, and localize with Nav2 AMCL. The author recommends this for most users.
- rf2o can be a third EKF input (vx, vyaw) for sections where wheels slip. In featureless corridors (long walkway with no side structure) it degrades along the travel direction, so don't fuse its x velocity blindly.
- Hector needs no odometry and is light, but it fails in long featureless walkways. Cartographer is a good accuracy option, but its ROS 2 support is less active.

### Gaps
- No field (non-simulated) head-to-head of slam_toolbox vs Cartographer vs Hector outdoors in agriculture was found.
- No quantitative rf2o accuracy on ROS 2 was found.
- slam_toolbox parameter defaults were not retrievable from the README.

## Q4. GNSS (RTK ZED-F9P, navsat_transform) cost and accuracy in an urban farm

### Takeaway
RTK GNSS with a u-blox ZED-F9P gives an absolute, non-drifting position (vendors claim cm-level; about 1 to 3 cm typical under open sky). ROS 2 drivers exist, and Nav2 has a GPS waypoint follower via navsat_transform. Buildings and tree canopy in an urban farm cause multipath and fix loss, so GNSS should be a supplementary global correction, not the primary localizer.

### Cited Findings
- simpleRTK2B (ZED-F9P) gives centimeter-level accuracy with up to 10 Hz RTK updates. — [ArduPilot docs](https://ardupilot.org/copter/docs/common-ardusimple-rtk-gps-simplertk2b-budget.html)
- RTK typically gives 1 to 3 cm accuracy. In 2021 the single simpleRTK2B board was €172, and the triple-receiver SBC was €2,200. — [CNX Software 2021](https://www.cnx-software.com/2021/04/08/simplertk2b-sbc-packs-3-u%e2%80%91blox-zed-f9p-rtk-gnss-receivers-for-centimeter-level-gps-positioning/)
- The ArduSimple Starter Kit (2 × simpleRTK2B Budget, i.e. base plus rover) has no listed price in its 2025 datasheet. — [Mouser datasheet KIT004](https://www.mouser.com/datasheet/3/3720/1/Datasheet_KIT004_simpleRTK2B___Starter_Kit_MR.pdf)
- ROS 2 drivers:
  - `ublox_dgnss` supports the ZED-F9P over USB on Ubuntu 22.04+. — [index.ros.org ublox_dgnss](https://index.ros.org/r/ublox_dgnss/)
  - ArduSimple's ROS 2 tutorial uses an NTRIP client for corrections. — [ArduSimple tutorial](https://www.ardusimple.com/tutorials/how-to-integrate-u-blox-zed-f9p-gnss-rtk-receiver-into-ros-2-jazzy/)
- `navsat_transform_node` needs the robot's pose estimate, an earth-referenced heading and a NavSatFix. The docs describe a dual-EKF layout (local odom EKF plus global map EKF with GPS). — [robot_localization: Integrating GPS](https://docs.ros.org/en/rolling/p/robot_localization/integrating_gps.html)
- Nav2 has an official "Navigating using GPS Localization" tutorial, including logged waypoint following. Its `FollowGPSWaypoints` action converts lat/lon to map coordinates via navsat_transform. — [Nav2 GPS tutorial](https://docs.nav2.org/tutorials/docs/navigation2_with_gps.html); [nav2_waypoint_follower](https://docs.ros.org/en/iron/p/nav2_waypoint_follower/)
- Under crop canopy, GNSS is unreliable because of multipath and attenuation. This is why the Higuti et al. under-canopy robot used only a 2D LiDAR. — [Higuti et al. JFR preprint](https://terra-mepp.illinois.edu/sites/terra-mepp.illinois.edu/files/2021-06/JFR_under_canopy_lidar_preprint.pdf)

### Inferences
- For a 6 × 6 m urban-farm site, RTK is overkill. Near buildings, float or single fixes can be off by metres, which is worse than LiDAR localization at this scale. It becomes worthwhile only if the operating area grows to tens of metres in open sky.
- Cost: a rover plus a base (or a free or national NTRIP caster if one is available locally in Thailand) is a few hundred USD/EUR, plus a multiband antenna. This is a budget estimate, not a current quote.
- The heading requirement of navsat_transform needs an IMU (Q2) or dual-antenna RTK.

### Gaps
- Current (2026) ZED-F9P board prices were not verified.
- No measured RTK fix availability in urban-farm or tree-lined settings was found.
- The availability of a Thai public NTRIP caster was not researched.

## Q5. Visual / visual-inertial odometry on CPU (ORB-SLAM3, VINS-Mono, OpenVINS)

### Takeaway
VIO is CPU-feasible on embedded x86/ARM only in its lighter forms (OpenVINS without loop closure). Monocular-only ORB-SLAM3 is the heaviest, lacks metric scale without an IMU, and is fragile in repetitive vegetation and sunlight. On a CPU-only UP Board already running YOLO perception, it is a poor fit compared with wheel + IMU + LiDAR.

### Cited Findings
- On a Raspberry Pi 5, ORB-SLAM3 ran at about 60 ms/frame vs 86 ms for RTAB-Map VO. RTAB-Map used less CPU (26% vs 36%). — [arXiv 2611.16472, RGB-D SLAM on the Edge (Pi 5)](https://arxiv.org/pdf/2611.16472)
- In an exoskeleton study, OpenVINS needed about half the computation of ORB-SLAM3 and stayed under 10% CPU. — [Exosense, arXiv 2403.14320](https://arxiv.org/pdf/2403.14320)
- In unstructured outdoor VI-SLAM benchmarking:
  - ORB-SLAM3 had high CPU usage, and mono-inertial used slightly more than stereo-inertial.
  - OpenVINS without loop closure had significantly lower CPU demand.
  - Enabling loop closure raised memory "drastically" and raised CPU at 30 FPS.

  — [arXiv 2408.01716](https://arxiv.org/pdf/2408.01716)
- VINS-Mono embedded CPU figures were not found; SLAM Hive compares it only on desktop-class hardware. — [SLAM Hive, arXiv 2406.17586](https://arxiv.org/pdf/2406.17586)

### Inferences
- VIO needs a hardware-synchronized IMU and a global-shutter camera to work well, which adds cost and integration work. Pure monocular VO has scale drift.
- If a camera is used for localization at all, the cheapest win is as a place-recognition / visual teach-and-repeat cue (Q6), not full VIO.

### Gaps
- No direct UP Board (Atom/Celeron x86) benchmark for any of the three was found.

## Q6. Return-to-start / teach-and-repeat and path recording during following

### Takeaway
The most practical approach is "record-and-reverse" in the slam_toolbox/AMCL map frame. While following the person, log poses (for example every 0.3 to 0.5 m) to a breadcrumb list. Return by sending the reversed list to Nav2 `FollowWaypoints`/`NavigateThroughPoses`, or by sending a single `NavigateToPose` to the start pose. Teach-and-repeat literature shows that LiDAR-based repeat is more precise than visual repeat, and that a public ROS 2 appearance-based visual T&R has only recently appeared.

### Cited Findings
- Nav2 `nav2_waypoint_follower` provides `FollowWaypoints` and `FollowGPSWaypoints` (lat/lon converted via navsat_transform). The Nav2 GPS tutorial includes "logged waypoint following", which records and replays waypoints. — [nav2_waypoint_follower docs](https://docs.ros.org/en/iron/p/nav2_waypoint_follower/); [Nav2 GPS tutorial](https://docs.nav2.org/tutorials/docs/navigation2_with_gps.html)
- Sprunk et al.: LiDAR teach-and-repeat repeats trajectories with "an accuracy of a few millimeters" on holonomic and differential-drive platforms (odometry + LiDAR, non-low-cost sensors). — [LIRMM/HAL document](https://hal-lirmm.ccsd.cnrs.fr/lirmm-01247139/document)
- Virtual / visual T&R had maximum lateral errors of 47.6 and 39.4 cm on two loops, which is less accurate than the LiDAR T&R baseline. — [arXiv 2505.16912](https://arxiv.org/pdf/2505.16912)
- In 2026 there was "no publicly available ROS 2 implementation" of appearance-based VT&R until the CTU workshop paper's port. — [LoWi2026 P02](https://mobile-robotics-hub.github.io/workshop2026/papers/LoWi2026_P02.pdf)
- LiDAR T&R localizes better in snow when ground points are removed (RS-128 3D LiDAR). — [qiao MASc 2025, UTIAS](https://asrl.utias.utoronto.ca/~tdb/bib/qiao_masc25.pdf)
- A topo-metric graph VT&R improves robustness. — [arXiv 2510.09089](https://arxiv.org/pdf/2510.09089)

### Inferences
- Minimal implementation for this robot:
  1. Start slam_toolbox (mapping or localization) and store the start pose in the map frame.
  2. During following, a node subscribes to map→base_link TF and appends a pose whenever the robot has moved more than 0.3 m or turned more than 15°.
  3. On "return", either call `NavigateToPose(start)` (Nav2 plans on the costmap, so the robot can take shortcuts) or `FollowWaypoints(reversed breadcrumbs)` (retraces a known-free path; safer in crop rows).
- Even without Nav2, breadcrumbs in the odom frame with good wheel + IMU odometry may be enough for short (<50 m) returns. A 1 to 2% distance drift gives about 0.5 to 1 m of end error at 50 m. This is an estimate to be measured, not a sourced figure.
- An acceptance test: run N loops, then measure the end-pose error against a taped start mark (closed-loop return error) for (a) commanded-speed odometry, (b) encoder odometry, (c) encoder + IMU EKF, and (d) slam_toolbox localization.

### Gaps
- No published return-to-start accuracy for a low-cost 2D-LiDAR ROS 2 robot was found.
- The Nav2 waypoint follower configuration page returned 404, so plugin and parameter details (`stop_on_failure`, `WaitAtWaypoint`) were not verified this session.

## Q7. Effect of LiDAR height on SLAM in agricultural rows

### Takeaway
No study directly quantifying 2D-LiDAR mounting height vs SLAM accuracy in crop rows was found. The literature shows the trade-off qualitatively. A low scan plane sees stems and trunks (stable, under-canopy features) but also weeds and soil bumps. A higher plane sees foliage, which moves, grows and occludes, so maps degrade over days.

### Cited Findings
- Higuti et al. (JFR 2019) navigated under the canopy of corn, sorghum and soybean using only a 2D Hokuyo UTM-30LX LiDAR as the perception source, because GNSS is unreliable under the canopy. — [JFR under-canopy LiDAR preprint](https://terra-mepp.illinois.edu/sites/terra-mepp.illinois.edu/files/2021-06/JFR_under_canopy_lidar_preprint.pdf)
- Push-broom 2D LiDAR data is sparse inside dense canopies. Outer leaves occlude the beam and cause shadowing. — [MDPI Robotics 9(2):46](https://www.mdpi.com/2218-6581/9/2/46/htm)
- In low-density canopies, traditional laser SLAM loses contour information, which degrades the map. — [PMC10867628 greenhouse Cartographer study](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10867628/)
- A nodding 2D LiDAR has been proposed to handle occluded rows. — [Iqbal MS thesis, UGA](https://openscholar.uga.edu/record/5593/files/IqbalJawadMS.pdf)

### Inferences
- At 0.7 m on concrete walkways, the Tmini Pro will mostly see plant foliage, bed edges, pots and posts.
  - Foliage changes between days, so localizing against a map from a previous day may fail. Re-map per session, or use slam_toolbox lifelong mapping cautiously.
  - Static features at that height (posts, walls, tanks, raised beds) are what keeps localization stable. Consider adding a few cheap artificial landmarks (poles or boards) along the walkway.
- Lowering the LiDAR to about 0.3 to 0.4 m would see raised-bed edges and stems, but risks ground hits on slopes. This is untested here and needs a quick A/B mapping run.

### Gaps
- No quantitative height-vs-accuracy study was found.
- The Higuti and Iqbal papers' exact sensor heights were not retrieved.
