# Safe following control, low-obstacle sensing and tag-based fallback for a low-cost outdoor person-following farm robot

Context assumed: differential drive, v_max = 0.5 m/s, proportional bearing/range follow controller, one 2D LiDAR at ~0.7 m height (blind to low obstacles), CPU-only UP Board, ROS 2 Humble. Research date: 2026-12-02. Prices are retailer listings seen in search results (USD); THB conversions use an assumed ~34-36 THB/USD and are approximate. 18 tool calls; several primary docs (opennav_following API page, Nav2 dynamic-following tutorial page) blocked fetching, so some details rely on search-result summaries.

## Q1. Control: which controller and behaviours make following safe and smooth (no wrong-direction turns, no collisions, graceful stop)?

### Takeaway
For a 0.5 m/s robot the proportional controller is adequate if it is wrapped with (i) a velocity smoother/turn-rate and acceleration limits, (ii) gating of bearing jumps and a confidence-driven "hold/decay to stop" state machine, and (iii) an independent Nav2 Collision Monitor that slows/stops on raw sensor points. Nav2 already provides a following route (GoalUpdater BT decorator or the newer opennav_following "Following server" with `desired_distance`), but MPC/MPPI adds CPU load with little benefit at this speed; pure pursuit/PID trade oscillation vs drift and are known to be sensitive to tuning.

### Cited Findings
- Nav2's "Dynamic Object Following" tutorial gives two approaches: a Behavior Tree using the `GoalUpdater` decorator that consumes pose updates on `/goal_update`, and a `Following server` that follows an object while keeping `desired_distance`; detection of the person is explicitly out of scope (clicked-point stands in for detections) — [Nav2 docs: Dynamic Object Following](https://docs.nav2.org/tutorials/docs/navigation2_dynamic_point_following.html) (search summary; page returned 404 on direct fetch at time of research)
- A `opennav_following` package with a `FollowingServer` class has API docs under the Humble docs tree — [docs.ros.org opennav_following (Humble)](https://docs.ros.org/en/humble/p/opennav_following); [FollowingServer class](https://docs.ros.org/en/humble/p/opennav_following/generated/classopennav__following_1_1FollowingServer.html). Direct fetch was blocked by bot protection, so parameters (timeouts, search/rotate behaviour) and real Humble binary availability were not verified.
- An open docs issue (#547, Apr 2024) reports the dynamic object following tutorial is out of date — [docs.nav2.org issues](https://www.github.com/ros-navigation/docs.nav2.org/issues) (via search summary)
- A community tutorial builds a Nav2 person-follower that keeps 1.0 m behind the target point in Gazebo — [Automatic Addison](https://automaticaddison.com/tag/ground/page/12/)
- Pure pursuit tended to oscillate about the followed path more than PID; PID held heading but drifted off-path longer; an averaging of both outperformed either alone (leader-follower small robot, JPL) — [Hogg et al., ICRA 2002](https://www-robotics.jpl.nasa.gov/media/documents/ICRALeaderFollower2002.pdf)
- Pure pursuit is simple but look-ahead distance is hard to set; MPC/LQR are more accurate but need more computation; PID suffers tuning difficulty and overshoot — [Sci. Reports 2024, MPC+Stanley](https://www.nature.com/articles/s41598-024-69858-7) and [Visual path tracking, arXiv 1805.01184](https://arxiv.org/pdf/1805.01184)
- In a PID vs Pure Pursuit vs Stanley path-tracking comparison, PID performed worst and Stanley best — [ResearchGate comparative study](https://www.researchgate.net/publication/393200397_Control_strategies_for_autonomous_vehicle_path_tracking_A_comparative_study_of_PID_Pure-Pursuit_and_Stanley_methods)
- A PI(t)D(t) controller with a time-dependent derivative term decelerates strongly when fast and gently near the goal (smooth stopping) — [arXiv 2110.09707](https://arxiv.org/pdf/2110.09707)
- A person-following control algorithm with experimental validation exists (details not retrieved) — [ResearchGate 370447703](https://www.researchgate.net/publication/370447703_Development_and_Experimental_Validation_of_Control_Algorithm_for_Person-Following_Autonomous_Robots)
- Socially aware motion planning for service robots fusing LiDAR and RGB-D (proxemics-related) — [arXiv 2410.09803](https://arxiv.org/pdf/2410.09803) (not read in detail)

### Inferences
- Braking distance at 0.5 m/s (physics, not sourced): stopping distance d = v·t_react + v²/(2a). With t_react = 0.2 s (sensor+control loop) and a = 0.5 m/s² → 0.10 + 0.25 = 0.35 m; with a = 1.0 m/s² → 0.10 + 0.125 ≈ 0.23 m. Adding a 0.3 m margin suggests a stop zone of ~0.6-0.7 m ahead and a slowdown zone ~1.2-1.5 m, which is compatible with a 1.0-1.5 m follow distance (social "personal space" ~0.45-1.2 m is the commonly cited proxemic band; not sourced here).
- Wrong-direction turns: gate bearing updates by maximum plausible angular change (e.g. a person at 1.5 m walking 1.5 m/s cannot move more than ~1 rad/s in bearing; reject per-frame jumps larger than the physical bound + noise), clamp |ω| (e.g. ≤ 0.6-0.8 rad/s) and angular acceleration, add a bearing deadband (~3-5°) and drive v ∝ cos(bearing error) so the robot never drives forward while pointing away from the target.
- Target-lost behaviour: a three-stage state machine — HOLD (≤0.5-1 s: keep last command decaying to 0, no new turns), SEARCH (rotate in place slowly only toward last seen side, capped duration), STOP + alert. Never "coast" on a stale bearing; command timeout should zero velocity.
- MPPI (Nav2 Humble ships `nav2_mppi_controller`) is likely too heavy for a CPU-only UP Board alongside perception; DWB/RPP would be lighter if a Nav2 controller is used. Not benchmarked here.

### Gaps
- No person-following paper found with quantitative comparison of P/PID vs MPC under target loss or bearing jumps.
- opennav_following parameters and Humble release status unverified (page blocked). Velocity smoother (`nav2_velocity_smoother`) and RPP controller configuration were not fetched this session.
- No sourced number for social/proxemic follow distance in agricultural following.

## Q2. Low-obstacle sensing: how to see buckets, stones, pipes, bed edges below the 0.7 m scan plane?

### Takeaway
Cheapest robust fix: a second low-mounted (~0.15-0.25 m) 360° DToF LiDAR (RPLIDAR C1 ≈ $70-80, LD19 ≈ $96) or a downward-tilted one, plus a ring of weather-resistant ultrasonics (sunlight-immune) for the near field, plus a bumper switch as last resort. IR ToF point sensors (VL53L1X) are nearly useless in full sun; TFmini Plus is rated to 70 klux. Passive stereo (OAK-D Lite) has no IR projector and outdoor stereo depth is noisy; RealSense D4xx tolerates sun but has documented saturation cases. All merge into Nav2 via obstacle/voxel layers (LaserScan/PointCloud2), RangeSensorLayer (sensor_msgs/Range) and the Collision Monitor.

### Cited Findings
- RPLIDAR C1: 12 m range, ±30 mm accuracy, 110 g, indoor/outdoor, IP54 listing; price $69 (DFRobot) / $79.99 (Waveshare) / AU$129.95 — [Waveshare RPLIDAR C1](https://www.waveshare.com/rplidar-c1.htm), [DFRobot](https://www.dfrobot.com/product-2803.html), [Fabtolab IP54 listing](https://fabtolab.com/rplidar-c1-dtof-lidar-360-laser-range-scanner-12m-ip54); no sunlight klux rating confirmed for the C1 ([Slamtec ToF lidar page](https://www.slamtec.com/en/lidar/tof-lidar) shows 80 klux near S-series specs, attribution unclear)
- LDROBOT LD19 (DToF): 0.02-12 m (70% reflectivity), resists 30 klux ambient light; $95.99 at Waveshare (listed discontinued), AU$209.95 — [Core Electronics LD19](https://core-electronics.com.au/dtof-ld19-laser-lidar-sensor-kit-12m.html.md); [Waveshare LD19](https://waveshare.com/dtof-lidar-ld19.htm)
- VL53L1X (940 nm ToF): ST staff say it works well in full shade but range is very limited in full sun; users report max ~30 cm under high ambient sun and phantom readings at ~1 m; short-distance mode helps somewhat — [ST community: VL53L1X sunlight](https://community.st.com/imaging-sensors-49/whether-vl53l1x-tof-sensor-working-in-sunlight-72244), [VL53L1X outdoors](https://community.st.com/imaging-sensors-49/vl53l1x-outdoors-81382), [ranging instability in strong ambient light](https://community.st.com/mems-sensors-48/vl53l1-ranging-instability-in-strong-ambient-light-62830)
- ST staff note HC-SR04 ultrasound does not care about ambient light — [ST community](https://community.st.com/mems-sensors-48/vl53l1x-range-for-outdoor-person-detection-47205)
- TFmini Plus: 0.1-12 m (white target), ±5 cm (0.1-5 m), ±1% (5-12 m), ambient light resistance 70 klux; current 140-200 mA reported — [Benewake TFmini Plus datasheet A07 (Waveshare)](https://files.waveshare.com/upload/e/e9/SJ-PM-TFmini_Plus-01_A07_Datasheet.pdf), [Mouser datasheet](https://www.mouser.com/datasheet/2/1099/Benewake_10152020_TFmini_Plus-1954028.pdf)
- Original TFmini: range 0.3-3 m at ~100 klux outdoor glare, 0.3-7 m at ~70 klux — [TFmini I2C manual (SparkFun)](https://cdn.sparkfun.com/assets/d/9/e/c/d/TFmini-I__C-Product_Manual_V1.1_EN.pdf)
- MaxBotix MB7389 HRXL-MaxSonar-WRMT (weather resistant): 300-5000 mm, reports largest return ignoring small targets, narrow beam (11° listed for one variant), ~$100-115 — [MaxBotix MB7389](https://maxbotix.com/products/mb7389), [RobotShop](https://robotshop.com/products/maxbotix-maxsonar-weather-resistant-ultrasonic-range-finder), [Chipsfind](https://chipsfind.com/part-item/00263488-MB7389-131)
- OAK-D Lite: no IR dot projector / no IR illumination (passive stereo) — [Luxonis OAK-D Lite](https://docs.luxonis.com/hardware/products/OAK-D%20Lite); OAK-D Pro point cloud degraded and noisy outdoors in strong sun — [Luxonis forum](https://discuss.luxonis.com/d/2019-oak-d-pro-washed-out-depth-results-outdoors/2); Luxonis self-reports OAK-D Pro slightly better depth accuracy than D435i/D455 — [Luxonis OAK vs RealSense](https://docs.luxonis.com/hardware/platform/comparison/vs-realsense)
- RealSense D400 described as suited to sunlight; occasional D435 sunlight saturation reports — [RealSense support: D435 saturation](https://support.realsenseai.com/hc/en-us/community/posts/360033445713/comments/360008171214), [D435i sunlight](https://support.realsenseai.com/hc/en-us/community/posts/4415894740883-D435i-sunlight)
- Nav2 `RangeSensorLayer` ingests sensor_msgs/Range (IR/sonar point sensors) into the costmap — [Nav2 Range sensor parameters](https://docs.nav2.org/configuration/packages/costmap-plugins/range.html), [API](https://api.nav2.org/nav2-jazzy/html/classnav2__costmap__2d_1_1RangeSensorLayer.html); users report it marking only dots rather than cones in some configs — [ROS Answers](https://answers.ros.org/question/303969/ultrasonic-sensor-with-range_sensor_layer-not-forming-cone-obstacles/)
- Nav2 sensor setup guide lists LaserScan, PointCloud2, Range as common inputs for obstacle/voxel/range layers — [Nav2 Setting Up Sensors](https://docs.nav2.org/setup_guides/sensors/setup_sensors.html)

### Inferences
- Recommended stack (approx. cost): low RPLIDAR C1 at ~0.2 m (~$70-80 ≈ 2,500-2,900 THB) feeding a second obstacle layer and the Collision Monitor; 3-5 front/side ultrasonics (HC-SR04 ≈ $1-3 each but not waterproof; JSN-SR04T waterproof type or MaxBotix WR ≈ $100 each); front bumper with microswitches wired directly into the motor-enable/E-stop chain (~$5-20). Total ~$100-500 depending on ultrasonic choice.
- A 2D LiDAR at 0.2 m will see buckets/stones taller than ~0.2 m only if they cross the plane; a tilted (pitched-down ~10-20°) scanner sees ground-level edges at a fixed distance but can create false obstacles on slopes/grass — needs a height/ground filter (e.g. laser_filters). Not sourced; flag for testing.
- Depth cameras on a CPU-only UP Board: point-cloud processing + voxel layer is CPU-heavy; downsample (e.g. 5-10 Hz, voxel 5 cm) or use depthimage_to_laserscan on a low band. OAK-D Lite computes depth on-device, which saves host CPU, but its passive stereo is weak on uniform soil.
- Grass/crop leaves will trigger ultrasonics and low LiDAR; use Collision Monitor slowdown (not hard stop) for these and require min_points persistence.

### Gaps
- No outdoor sunlight rating found for RPLIDAR C1; no head-to-head outdoor test of low-cost DToF LiDARs.
- No quantitative study found on detection of low farm obstacles (buckets, pipes, bed edges) by sensor type.
- JSN-SR04T and HC-SR04 prices/rain performance not sourced this session.

## Q3. Safety layers and standards relevant to a thesis prototype

### Takeaway
Use defence in depth: hardware E-stop that cuts motor power (not software), a cmd_vel watchdog that zeros velocity on stale commands/perception, and Nav2 Collision Monitor (available in Humble) with Stop/Slowdown polygons sized from the braking-distance calculation. ISO 18497-2:2024 (agricultural automated machinery: obstacle protection design principles) and ISO 3691-4:2023 (driverless trucks: person detection, speed control) are the closest standards; ISO 13855:2024 gives the separation-distance method. Full texts are paywalled, so cite them as design guidance, not compliance.

### Cited Findings
- Nav2 Collision Monitor: Stop model halts robot when ≥ min_points obstacle points are inside a polygon until they leave; Slowdown scales speed by `slowdown_ratio` (tutorial example 0.3); Approach model uses footprint + time-to-collision; polygons can be static or dynamic via `polygon_sub_topic`; Humble uses `max_points` (later `min_points`) — [Nav2 Using Collision Monitor](https://docs.nav2.org/tutorials/docs/using_collision_monitor.html), [config docs](https://navigation.ros.org/configuration/packages/collision_monitor/configuring-collision-monitor-node.html), [Humble README](https://api.nav2.org/nav2-humble/html/md_nav2_collision_monitor_README.html)
- ISO 18497-2:2024, first edition July 2024, design principles for obstacle protection systems on partially automated/semi-autonomous/autonomous agricultural machinery and tractors; replaces ISO 18497:2018; contains a clause on obstacle detection and an informative annex on obstacle detection performance; adopted as EN ISO 18497-2:2024 — [ISO 82686](https://www.iso.org/standard/82686.html), [DIN TOC](https://www.din.de/de/mitwirken/normenausschuesse/nam/veroeffentlichungen/wdc-beuth:din21:383215030/toc-3566508/download), [AFNOR](https://www.boutique.afnor.org/en-gb/standard/iso-1849722024/agricultural-machinery-and-tractors-safety-of-partially-automated-semiauton/xs141820/423086)
- ISO 3691-4:2023 includes clauses on detection of persons in the path (4.8.2), speed control (4.3.2) and ESPE (4.1.10) (TOC only) — [Scribd TOC copy](https://www.scribd.com/document/728690984/ISO-3691-4-2023-1)
- ISO 13855:2024 positions safeguards (light curtains, laser scanners) based on human approach speeds — [ISO 80590](https://www.iso.org/standard/80590.html)

### Inferences
- Practical prototype safety set: (1) latching mushroom E-stop + wireless E-stop relay cutting motor driver power (~$10-40); (2) motor-controller watchdog: zero output if no cmd_vel within ~0.2-0.5 s; (3) perception heartbeat: follow node publishes zero if detection age > threshold; (4) Collision Monitor fed by both LiDARs + ultrasonics, between controller and base; (5) speed cap 0.5 m/s already low; (6) bumper hard-wired. ISO 13482 (personal care robots) is less applicable; it was not researched in this session.
- Separation-distance logic (from ISO 13855 concept): S = K·T + C where K = human approach speed, T = system stopping time; at robot 0.5 m/s plus person walking ~1.6 m/s the closing speed can exceed 2 m/s when the person walks back toward the robot — so stop zone should also account for the target turning around.

### Gaps
- Exact ISO 3691-4 speed thresholds and braking requirements and ISO 18497-2 detection performance values not obtained (paywalled).
- ISO 13482 content not researched.

## Q4. Tag-based fallback: UWB, BLE RSSI/AoA, and UWB+LiDAR/vision fusion

### Takeaway
UWB is the only cheap tag technology with decimetre accuracy suitable for following: DW1000/DWM1001 ranging ~10-20 cm; DW3000 family ~10 cm ranging and ±5° AoA (with PDoA-capable parts); systems report 5-10 cm mean / 7.4 cm RMS with fusion. BLE RSSI gives metre-level error (1.9-3.4 m in a 2025 comparison) — only good for "is the person near/which side", not steering. Two anchors on the robot give a front/back ambiguity; use ≥3 anchors or an AoA/PDoA module. Fusing UWB with LiDAR improves accuracy by 13-55% in reported studies.

### Cited Findings
- UWB+LiDAR+odometry pose-graph fusion improved relative translational accuracy 44% vs UWB-only (static robot), and 13.5% translation / 36% rotation (moving robot); UWB gives up to cm-level ranging in LOS — [Shalihan et al., arXiv 2310.10289](https://arxiv.org/abs/2310.10289v1)
- UWB + single-line LiDAR following method reduced tracking error by 55% in experiments — [SPIE Proc. 13214 (2024)](https://neurophotonics.spiedigitallibrary.org/conference-proceedings-of-spie/13214/132141Y/Mobile-robot-following-method-based-on-UWB-and-single-line/10.1117/12.3033318.full)
- Hybrid UWB + monocular vision human tracking: 2D RMS 7.4 cm, sufficient for human following — [TUM](https://portal.fis.tum.de/en/publications/a-hybrid-human-tracking-system-using-uwb-sensors-and-monocular-vi/)
- Target-following robot with one tag and four robot-mounted DWM1001 anchors; DWM1001 ranging error ~20 cm; component-wise error correction proposed — [Sensors, PMC8838499](https://pmc.ncbi.nlm.nih.gov/articles/PMC8838499)
- Low-speed following platform (Sensors 2025): ranging within ~3 cm at 2 m; mean 8.5 cm, RMSE 10.2 cm, max 25.7 cm; errors mostly < 0.15 m in dynamic environments — [Sensors 25(22) 6869](https://www.mdpi.com/1424-8220/25/22/6869)
- UWB-AoA vs 2D LiDAR (person following): AoA reliably detects the target but is very noisy; 2D LiDAR has lower error but misidentifies the target more often — [J. Intell. Robot. Syst. 2023](https://link.springer.com/content/pdf/10.1007/s10846-023-02037-4.pdf)
- UWB + gait recognition for following under occlusion (2025) — [Sensors 25(19) 6172](https://www.mdpi.com/1424-8220/25/19/6172)
- DW1000 measured accuracy 10-20 cm; a three-anchor system reported ~5 cm average — [NSF PAR](https://par.nsf.gov/servlets/purl/10343337)
- Two DWM1000 anchors on a robot give two solutions (front/behind); history-based disambiguation fails near the anchor baseline — [Hackaday.io log](https://hackaday.io/project/25406/log/152597), [Arduino forum](https://forum.arduino.cc/t/triangulation-with-3-dwm1000-modules/940841)
- Single UWB tag tracking from a drone: 10 cm average position error at ~4 m with per-unit calibration — [ETH AIT UWB tracker](https://ait.ethz.ch/uwb-tracker)
- Qorvo DW3110: ~10 cm ranging, ±5° angle (two chips required for AoA per spec table); QM33120W has two antenna ports for single-chip PDoA; DWM3001CDK ~$29.50 (qty 1-24, distributor) — [Qorvo DW3110](https://www.qorvo.com/products/p/DW3110), [QM33120W](https://www.qorvo.com/products/p/QM33120W), [RFMW DWM3001CDK](https://rfmw.com/products/detail/dwm3001cdk-qorvo-part-of-skyworks/692466/). Conflict: DW3110 page both lists PDoA "No" and mentions PDoA support.
- BLE vs UWB for mobile robots (2025): BLE error 191.7 cm static / 340.1 cm moving vs UWB 13.1 cm / 29.9 cm; RSSI-only BLE degraded by reflections — [Sensors 25(7) 2209, PMC11991048](https://pmc.ncbi.nlm.nih.gov/articles/PMC11991048)
- BLE fingerprinting: median 0.87 m robot error, 0.4 m walking person (furnished apartment) — [PMC8473432](https://pmc.ncbi.nlm.nih.gov/articles/PMC8473432); "hot-cold" RSSI following scheme aimed at staying in range, not precise localisation — [arXiv 1811.10439](https://arxiv.org/pdf/1811.10439); body shadowing distorts BLE RSSI — [PMC7085643](https://pmc.ncbi.nlm.nih.gov/articles/PMC7085643)
- BLE AoA in a FollowMe robot: theoretically sub-degree, but high noise and poor accuracy in practice — [BeaconZone blog](https://www.beaconzone.co.uk/blog/?p=9903)
- Nooploop LinkTrack is used in ArduPilot beacon positioning — [ArduPilot forum](https://discuss.ardupilot.org/t/use-nooploop-for-beacon-fly-in-loiter-mode/112244)

### Inferences
- Recommended fallback: 3 DWM1001/DWM3001C anchors on the robot (triangle, ~0.3-0.5 m baseline) + 1 tag worn by the farmer (≈ 4 × $25-30 ≈ $100-130 ≈ 3,500-4,500 THB), or a single PDoA anchor (QM33120W-based kit) + tag for range+bearing. Use UWB bearing/range as the controller input when vision confidence drops, and as an identity check (gate vision tracks whose position disagrees with UWB by > ~0.5 m) to prevent target switching.
- ROS 2 integration: publish tag position as geometry_msgs/PointStamped (robot frame) from a serial reader node; fuse with LiDAR leg/cluster in a simple EKF (robot_localization or custom); CPU cost negligible. No official Humble driver for DWM1001/Nooploop was verified this session (Nooploop provides a ROS driver historically; unverified).
- Outdoors, body shadowing (tag on the far side of the person) and NLOS inflate UWB range by tens of cm; wear tag on the front/top (hat/shoulder) and apply NLOS outlier rejection.

### Gaps
- Nooploop LinkTrack (P-A / AoA) price and accuracy figures not found from primary source.
- No outdoor-farm UWB-following field trial with numbers found.
- ROS 2 Humble driver availability for DWM1001/DWM3001C/LinkTrack not verified.
