# 2D-LiDAR person detection, camera–LiDAR fusion, track management and re-acquisition for a low-cost outdoor person-following robot

System context assumed: YDLIDAR Tmini Pro (~10 Hz, scan plane ~0.7 m, upper-thigh height), monocular camera ~70 deg HFOV, YOLOv8n ~6 Hz, bearing-sector min-range fusion, Bayesian identity confidence, ROS 2 Humble. Target failure modes: (2) LiDAR-only track drifts onto another cluster (chair, object at image edge) after a quick side-step or when the person leaves the image; (3) target loss at blind corners and fast side-steps.

Research date: 2026-12-02. About 15 tool calls. Two key PDFs (Linder et al. ICRA 2016; Linder et al. 2D vs 3D LiDAR 2021) were downloaded but could not be parsed (no PDF text tool on the machine), so their numbers are listed as gaps. Leigh et al. ICRA 2015 and the Koide/Miura project page refused the connection.

## 1. 2D LiDAR person/leg detectors: what exists, how fast, which run on ROS 2

### Takeaway
The CPU-friendly option with a ROS 2 port is the Leigh-style leg detector: cluster the scan, score each cluster with a random forest, then track with a Kalman filter. `mowito/ros2_leg_detector` (Foxy) ports it. The deep detectors (DROW3, DR-SPAAM) are more accurate but were published with GPU timings only, the official node is ROS 1, and they were trained on scanners at ankle or knee height. A sensor at 0.7 m thigh height is outside the training data for all of these detectors.

### Cited Findings
- Leigh, Pineau, Olmedo, Zhang, "Person Tracking and Following with 2D Laser Scanners", ICRA 2015 (Seattle). Leg detection uses a learned classifier on laser clusters plus a filtering method. A Kalman filter tracks 2D position and velocity. The scanners are mounted at leg height. The paper claims the first benchmarks of person tracking from a mobile robot with leg-height lasers (wheelchair and Clearpath Husky), and it released datasets and code — [Leigh et al. 2015 PDF](https://www.cs.mcgill.ca/~aleigh1/ICRA_2015.pdf); [search-result metadata via OpenAlex](https://api.openalex.org/works/doi:10.1109/ICRA.2015.7139259)
- The leg_tracker forks note it is "only been tuned for 7.5, 10 or 15Hz laser scanners" — [petschekr/leg_tracker](https://github.com/petschekr/leg_tracker)
- **ROS 2 port, `mowito/ros2_leg_detector` (Foxy).** It ports A. Leigh's work. It needs OpenCV 3.4.12, with a random forest (`forest_file`) scoring each cluster's chance of being a leg. Subscribes to `/scan` and `/tf`. Publishes `/people_tracked` (PersonArray with positions and velocities) and `/visualization_marker` — [mowito/ros2_leg_detector](https://github.com/mowito/ros2_leg_detector); [ROS Discourse announcement](https://discourse.ros.org/t/ros2-foxy-compatible-leg-detector/18387)
  - Parameters and defaults:
    - `cluster_dist_euclid` 0.13 m
    - `min_points_per_cluster` 3
    - `max_leg_pairing_dist` 0.8 m
    - `confidence_threshold_to_maintain_track` 0.1
    - `max_detect_distance` 10 m
    - `publish_occluded` True
    - `max_detected_clusters` -1 (unlimited)
  - Tracking rules:
    - A leg pair must travel at least 0.5 m before it becomes a person track.
    - Each track's gate is sized by `confidence_percentile` 0.9.
    - A track is deleted when the standard deviation of its covariance exceeds `max_std` 0.9.
  - Limitations:
    - The forest was trained for 0.33 deg angular resolution; other resolutions may need retraining.
    - Faster scanners should be downsampled.
    - It can be slow with many clusters (cap them with `max_detected_clusters`).
  - The README gives no date for the last update; the repo has 13 commits and 4 open issues — [mowito/ros2_leg_detector](https://github.com/mowito/ros2_leg_detector)
- **DROW3 and DR-SPAAM, official repo `VisualComputingInstitute/2D_lidar_person_detection` (GPL-3.0, PyTorch 1.6 checkpoints).** The README reports the following — [2D_lidar_person_detection README](https://github.com/VisualComputingInstitute/2D_lidar_person_detection)

  | Dataset (scan setup) | Model | AP0.3 / AP0.5 | FPS, RTX 2080 laptop | FPS, Jetson AGX Xavier |
  |---|---|---|---|---|
  | DROW (450 pts, 225 deg) | DROW3 | 0.638 / 0.659 | 115.7 | 24.9 |
  | DROW (450 pts, 225 deg) | DR-SPAAM | 0.707 / 0.723 | 99.6 | 22.5 |
  | JRDB (1091 pts, 360 deg) | DROW3 | 0.762 / 0.829 | 35.6 | 10.0 |
  | JRDB (1091 pts, 360 deg) | DR-SPAAM | 0.785 / 0.849 | 29.4 | 8.8 |

  - The README reports no CPU timing.
  - The API: `Detector(..., gpu=True)`, `set_laser_fov()`, `panoramic_scan=True` for 360 deg scans, and `stride` to downsample.
  - The official ROS node `dr_spaam_ros` is ROS 1 (catkin/roslaunch).
  - A community ROS 2 adaptation (nilum2002) is linked from the README's News section.
  - The README describes the training sensors as mounted at ankle or knee height.
- The DR-SPAAM paper (Jia, Hermans, Leibe, IROS 2020) reports DR-SPAAM is about 4x faster than the prior state of the art. It runs at 87.2 FPS on a laptop with a dedicated GPU and 22.6 FPS on a Jetson AGX — [DR-SPAAM arXiv 2004.14079](https://arxiv.org/abs/2004.14079v1)
- A follow-up study (Jia et al. 2021, "2D vs. 3D LiDAR-based Person Detection on Mobile Robots") reports that DR-SPAAM with 3x scan subsampling runs at 26.6 FPS on a Jetson AGX Xavier, losing only 1.4% AP. It also reports DR-SPAAM and CenterPoint are real-time on strong GPUs but not on embedded GPUs — [arXiv 2106.11239](https://arxiv.org/abs/2106.11239) (numbers via search-result summary; the full PDF could not be parsed)
- **SPENCER people tracking (spencer_people_tracking).**
  - It supports ROS Kinetic, Melodic and Noetic. No ROS 2 port was found.
  - Its 2D laser detector is a random forest on laser segment features (Arras-style).
  - It includes a hypothesis-oriented multi-model multi-hypothesis person and group tracker.
  - Sources: [spencer_people_tracking fork](https://github.com/yangtze1006/spencer_people_tracking); [Linder et al. ICRA 2016](https://www.vision.rwth-aachen.de/media/papers/linderICRA16.pdf)
  - A YOLO variant exists: [PhiAbs/spencer_people_tracking_yolo](https://github.com/PhiAbs/spencer_people_tracking_yolo)

### Inferences
- **The Tmini Pro scan will not match the forest's training data.**
  - The leg forest assumes 0.33 deg resolution. A Tmini Pro at 10 Hz is reportedly coarser, about 0.5 deg or more; I did not verify this in this session.
  - At 0.7 m the beam cuts the upper thigh. The two legs are often merged into one wider cluster, and with loose trousers the shape is closer to a torso.
  - So the pretrained leg forest and the DROW/DR-SPAAM checkpoints (ankle or knee height) will probably lose accuracy. Expect to retrain the forest on your own labelled scans. Labels can come cheaply from YOLO-confirmed clusters.
- **Run DR-SPAAM on CPU only if a benchmark supports it.** The JRDB 360 deg model reaches only 8.8–10 FPS even on a Jetson AGX GPU. On a small ARM CPU, a forward pass on a ~360-point scan with stride 2–3 may be feasible, but no source here confirms it. Benchmark it before committing.
- **The cheapest step that helps failure (2) is not a detector change.** Add a per-cluster "person-likeness" gate: a hand-crafted feature set or a small random forest (width, linearity, circularity, number of points, std-dev). A chair hit at 0.7 m (seat edge or backrest) is usually linear or wide, or splits into two small leg clusters about 0.4 m apart that never move. A person's thigh cluster is a roughly 0.10–0.20 m convex arc.

### Gaps
- I found no CPU (x86 or ARM) inference timing for DROW3 or DR-SPAAM.
- I did not verify that the nilum2002 ROS 2 DR-SPAAM port builds on Humble.
- I could not retrieve Leigh et al. 2015's quantitative tables (MOTA, ID switches); the server refused the connection.
- I found no published 2D-LiDAR person detector trained at about 0.7 m (thigh or hip) height.
- I did not check whether `ros2_leg_detector` builds on Humble with OpenCV 4. It targets Foxy and OpenCV 3.4.12, so expect porting effort.

## 2. Camera–LiDAR extrinsic calibration (2D LiDAR + monocular), time sync, online checking

### Takeaway
I found no maintained ROS 2 package dedicated to calibrating a 2D LiDAR against a monocular camera. The available tools are a ROS 1 2D-LiDAR tool and a ROS 2 GUI aimed at 3D point clouds. Because the current fusion maps a box bearing to an angular sector, the quantities that matter are the yaw/bearing offset and the time offset. Both can be estimated and monitored from data at runtime.

### Cited Findings
- `ehong-tl/camera_2d_lidar_calibration` is a camera to 2D LiDAR extrinsic calibration tool, tested on ROS Kinetic (ROS 1 only) — [GitHub](https://www.github.com/ehong-tl/camera_2d_lidar_calibration)
- `ros2_calib` (PyPI) is a ROS 2 GUI for LiDAR-to-camera extrinsics. It gets an initial pose with OpenCV `solvePnPRansac`, refines it with SciPy `least_squares` on reprojection error, and works offline on .mcap bags. Its workflow assumes 3D point clouds — [ros2-calib on PyPI](https://pypi.org/project/ros2-calib/)
- `lidar_camera_calibration` (ROS 1, catkin) and `velo2cam_calibration` (ROS 1; automatic, any LiDAR/camera pair) are both oriented to 3D LiDAR — [ROS index lidar_camera_calibration](https://index.ros.org/p/lidar_camera_calibration/); [velo2cam wiki](https://whiteoak.umd.edu/roswiki/velo2cam_calibration.html); [velo2cam paper arXiv 2101.04431](https://arxiv.org/pdf/2101.04431)
- An ROS Discourse thread announces a new ROS 2 multi-sensor calibration package. I did not check its details — [Discourse](https://discourse.openrobotics.org/t/new-ros-2-package-for-multi-sensor-calibration/43003.md)

### Inferences
These are engineering recommendations, not sourced.
- **Bearing calibration needs only about 2 parameters.** For sector fusion, use camera yaw relative to the LiDAR plus a lateral offset, on top of the camera intrinsics (fx, cx from the standard `camera_calibration` package).
- **Procedure.**
  1. Have a person (or a thin pole) stand at 8–10 positions across the image at 2–6 m.
  2. Record the YOLO box-centre bearing, atan((u − cx)/fx), and the bearing of the matching LiDAR cluster.
  3. Fit the offset with least squares.
  - Residuals should be below about 1 deg. At 4 m, 1 deg is about 7 cm, smaller than half a person's width.
  - The classical alternative is checkerboard plane-to-line constraints (Zhang & Pless, IROS 2004). The ehong-tl tool implements a similar point-line idea.
- **Online check.**
  - Keep a running median of (camera bearing − matched LiDAR cluster bearing) over confirmed associations.
  - Raise a diagnostic (`diagnostic_updater`) if it drifts by more than 2 deg, for example from a bumped mount.
  - A residual that correlates with robot yaw rate is a time-sync error, not an extrinsic one.
- **Time sync.**
  - At YOLO ~6 Hz, a camera frame plus inference latency can be 150–300 ms old by the time the detection arrives. During a robot turn at 1 rad/s, 200 ms is 11 deg of bearing error. That is enough to put the sector on the wrong cluster and is a plausible contributor to failure (2).
  - Stamp detections with the image capture time, not the inference-finish time.
  - Look up the LiDAR scan (or the tracker state) at that stamp, using a short ring buffer of scans plus odometry or IMU yaw to compensate rotation.
  - `message_filters` ApproximateTimeSynchronizer is not enough on its own, because it pairs messages without compensating ego-motion.
  - Also run `laser_geometry` / scan deskew if available. The Tmini Pro's 100 ms sweep has up to about 5.7 deg internal skew at 1 rad/s.

### Gaps
- I found no paper quantifying how bearing-offset error degrades person-following identity.
- I found no ROS 2 Humble 2D-LiDAR/camera calibration package that I could verify.

## 3. Fusion architectures, gating, data association, and stopping LiDAR-only track hijacking

### Takeaway
The literature supports detection-level fusion into one tracker, with:
- Mahalanobis gating
- GNN or Hungarian association, which is usually sufficient
- track initiation and deletion logic
- a person-likeness score per cluster

Practical sources agree that the 2D LiDAR is accurate in range but prone to confusing the target with other objects. The defence against hijacking is therefore track management: confirmation from the camera, bounded LiDAR-only coasting, and shape and motion consistency checks.

### Cited Findings
- Sarmento et al. (J. Intell. Robot. Syst. 2023/24) fuse a monocular camera with 2D LiDAR for person localization. They note the 2D LiDAR has lower error but is "more prone to misidentifying the target" — [Springer JIRS PDF](https://link.springer.com/content/pdf/10.1007/s10846-023-02037-4.pdf)
- Antonucci et al. (Autonomous Robots 2023) use the camera to select and track the leader, then fuse the image with LiDAR measurements to reconstruct the target's position and headway distance. They review Kalman-filter and feature-based approaches to re-identification and recovery — [Springer AuRo 2023](https://link.springer.com/article/10.1007/s10514-023-10125-5); [PDF](https://iris.unitn.it/retrieve/4275ca50-31b4-47b7-a9f5-83e612a3d425/s10514-023-10125-5%20%281%29.pdf)
- Zhou, Fu, Wu (Industrial Robot 2024) fuse camera, LiDAR and UWB. The method recognizes the target among several people, decides whether the target is lost, and publishes its position at 20 Hz — [Emerald IR-12-2023-0319](https://emerald.com/insight/content/doi/10.1108/IR-12-2023-0319/full/html)
- Olivas et al. (ICINCO 2023) fuse several single-object trackers so that following survives cases where an individual tracker loses the target to occlusion — [SciTePress](https://www.scitepress.org/Documents/2023/121789)
- **SPENCER / Linder et al. ICRA 2016.** It uses detection-level fusion of laser (random forest on segment features) and RGB-D detectors. It notes that multi-hypothesis tracking is known to beat simple nearest-neighbour methods in radar tracking. The SPENCER framework ships both NN-style trackers with track-initiation logic and a multi-model MHT group tracker — [Linder et al. ICRA 2016](https://www.vision.rwth-aachen.de/media/papers/linderICRA16.pdf); [spencer_people_tracking](https://github.com/yangtze1006/spencer_people_tracking)
- **Leigh et al. 2015 and the ROS 2 port use a confidence-gated Kalman tracker.**
  - A track needs leg-shape confidence of at least 0.1 to start and to be kept.
  - A new track must move at least 0.5 m before it is promoted to a person.
  - The gate is set by a 0.9 confidence percentile.
  - A track is deleted when its position std exceeds 0.9 m.
  - Sources: [mowito/ros2_leg_detector](https://github.com/mowito/ros2_leg_detector); [Leigh 2015](https://www.cs.mcgill.ca/~aleigh1/ICRA_2015.pdf)
- An IMM-PDA (Interacting Multiple Model Probabilistic Data Association) tracker for 2D-laser people tracking has been evaluated with Monte Carlo simulation (UTS) — [UTS IMM-PDAF paper](https://opus.lib.uts.edu.au/bitstream/10453/173058/2/Monte%20Carlo%20Simulations%20on%202D%20LRF%20Based%20People%20Tracking%20using%20Interactive%20Multiple%20Model%20Probabilistic%20Data%20Association%20Filter%20Tracker.pdf) (numbers not extracted)
- Koide & Miura (RAS 2016) use laser range finders to track people, then identify the target with online boosting on colour, height and gait features. A 2018 version uses Convolutional Channel Features, and a 2020 version (RAS vol. 124) uses a monocular camera only. This "track everyone with LiDAR, identify with an appearance classifier" split is the reference architecture for camera + LiDAR following — [Koide RAS 2016 PDF](https://staff.aist.go.jp/k.koide/assets/pdf/ras2016.pdf); [Koide IAS 2018](https://www.aisl.cs.tut.ac.jp/~jun/pdffiles/koide-ias2018.pdf); [project page](https://staff.aist.go.jp/k.koide/assets/projects/person_following/index.html); [MDPI 2022 online-boosting follow-up](https://www.mdpi.com/1424-8220/22/21/8422/html)

### Inferences
These are concrete anti-hijack rules derived from the above. Each is CPU-trivial (O(#clusters) per scan).
1. **Track all clusters, not just the target.**
   - Today the fusion takes the minimum range in a sector, which picks whatever is closest, including a chair. Replace it with a multi-target tracker over all person-like clusters, then choose which track is the target (the Koide/Miura and SPENCER pattern).
   - Hijacking happens when a single-target tracker has only one hypothesis to update. With several tracks, the chair becomes its own static track and cannot capture the target's identity.
2. **Mahalanobis gate plus GNN/Hungarian association** (`scipy.optimize.linear_sum_assignment`).
   - Use a chi-square gate of 9.21 (99%, 2 DoF) on position.
   - Floor the gate at about 0.25 m and cap it at about 0.8 m. Without the cap, the covariance grows while coasting until the gate swallows neighbouring objects.
3. **Bound LiDAR-only coasting and decay identity confidence.**
   - Let the Bayesian identity confidence decay with time since the last camera confirmation, for example halving every 1–1.5 s.
   - After about 2–3 s with no camera confirmation (about 12–18 YOLO frames), stop letting LiDAR-only updates steer the robot towards a new cluster. Hold the robot or switch to search mode instead.
4. **Static-object veto.**
   - Keep a short-term static map: clusters whose world-frame position has varied by less than about 5 cm over the last 2–3 s while the robot moved.
   - Never associate the target with a static cluster unless the camera confirms it. A rolling occupancy grid or `costmap_2d` obstacle layer clearing can supply this.
5. **Shape consistency.**
   - Store the target cluster's running width and point-count-normalised-by-range.
   - Reject an association if the width ratio is outside [0.6, 1.6] or if linearity jumps. Chair backs and posts are linear or thin; a thigh is an arc of about 0.1–0.2 m.
6. **Velocity consistency.**
   - Reject an association that requires implied acceleration above about 3–4 m/s² or speed above about 2.5 m/s (farm walking is 0.8–1.6 m/s).
   - Also reject an association that flips the velocity direction while the camera last saw the person moving the opposite way.
7. **Camera confirmation to re-bind identity.**
   - A track that has lost the target label may regain it only from a YOLO box whose bearing (after time compensation, section 2) matches and whose appearance (colour histogram or a small re-ID embedding) matches the enrolled target.
   - Lower-cost appearance cues than deep re-ID: Koide & Miura use colour, height and gait.
8. **Image-edge rule.**
   - Within about 5 deg of the 35 deg image border, YOLO boxes are truncated, so the box-centre bearing is biased inward. Use the box's outer edge or down-weight it.
   - Also, a LiDAR cluster that has just left the FOV must not be re-labelled as the target by a box at the edge that belongs to a different cluster.
- **Detection-level vs track-level fusion.**
  - Detection-level fusion (associate camera and LiDAR measurements to one track set) suits a 10 Hz/6 Hz asynchronous setup if camera measurements are bearing-only updates. An EKF with h(x) = atan2(y, x) handles this.
  - Track-level fusion (two independent trackers, then match tracks) is more robust to calibration error but doubles the logic.
  - For a single-target follower, a single EKF over the target with asynchronous bearing-only (camera) and range+bearing (LiDAR) updates is the simplest correct option.
- **JPDA and MHT are probably unnecessary here.** With fewer than about 10 clusters in a farm row, GNN plus the vetoes above handles the chair case. JPDA/MHT help mainly in crowds. This follows the SPENCER note that MHT beats NN in harder cases, but I found no farm-specific evidence.

### Gaps
- I could not extract quantitative tracker comparisons (MOTA, ID switches, NN vs MHT) from the Linder ICRA 2016 PDF; it was not parseable.
- I found no paper reporting the optimal LiDAR-only coast time for person following. The 2–3 s above is an engineering estimate.
- I could not verify a maintained ROS 2 Humble multi-target people tracker that fuses a 2D LiDAR with a camera.

## 4. Motion models: CV Kalman, IMM, particle filters; side-steps; coast duration

### Takeaway
Constant-velocity (CV) Kalman filters are the standard (Leigh 2015). Their known weakness is that people turn, especially at corners. IMM, which mixes a stationary or high-noise model with CV, and goal-directed prediction are the documented remedies. A side-step is close to a maximum-acceleration manoeuvre, which a CV filter with small process noise will lag on.

### Cited Findings
- Leigh et al. 2015 track a person's 2D position and velocity with a Kalman filter — [Leigh 2015](https://www.cs.mcgill.ca/~aleigh1/ICRA_2015.pdf)
- Bruce & Gordon note that a constant-velocity model assumes people keep their last direction, which fails because people turn corners. They instead plan paths from the last observed position to likely goals (goal-directed motion) — [Bruce & Gordon "Better motion prediction for people-tracking"](https://www.eecs.ucf.edu/~gitars/cap6938/bruce04better.pdf)
- IMM-PDAF has been applied to 2D-LRF people tracking — [UTS IMM-PDAF](https://opus.lib.uts.edu.au/bitstream/10453/173058/2/Monte%20Carlo%20Simulations%20on%202D%20LRF%20Based%20People%20Tracking%20using%20Interactive%20Multiple%20Model%20Probabilistic%20Data%20Association%20Filter%20Tracker.pdf)
- Algabri & Choi (2021) fit a linear regression model, extended to a 2nd-order polynomial, online on the last 50 tracked positions to predict a lost target's path. They chose it over Lasso CV, Huber and VBLR as the fastest accurate model — [Applied Sciences 11(9):4165](https://mdpi.com/2076-3417/11/9/4165)
- RPF-Search's ablation shows search success drops sharply once trajectory-prediction error exceeds about 120 deg. Coarse direction prediction is enough; precision is not critical — [RPF-Search arXiv 2503.02188](https://arxiv.org/html/2503.02188v2)
- The ROS 2 leg detector deletes a track when its position std exceeds 0.9 m, which is an implicit coast limit set by covariance — [mowito/ros2_leg_detector](https://github.com/mowito/ros2_leg_detector)

### Inferences
- **Side-step physics.** A lateral step of about 0.5–0.7 m takes about 0.4–0.6 s. That is only 4–6 LiDAR scans and 2–4 YOLO frames.
  - A CV filter tuned for smooth walking (acceleration noise σa ≈ 0.5 m/s²) will lag and may associate with a nearer static cluster.
  - Use a 2-model IMM: CV with σa ≈ 0.5, plus a manoeuvre model, either CV with σa ≈ 3 m/s² or a near-constant-position model with large noise. Typical Markov switching probability is 0.05–0.1 per step.
  - CPU cost is about 2x a single KF, which is negligible.
  - `filterpy` has `IMMEstimator`. In C++, a 4-state IMM is about 50 lines of Eigen.
- **Use robot odometry.** Track in the odom frame, not the robot frame. Otherwise the robot's own turning looks like the target side-stepping, and vice versa. This can be done with `tf2` lookups of odom→base_link at the scan stamp.
- **Coast duration.**
  - The position std grows roughly as σa·t²/2. With σa = 1 m/s², std reaches about 0.5 m at 1 s and about 2 m at 2 s.
  - So LiDAR-only coasting without associations is meaningful for about 1 s. LiDAR-only tracking with associations but no camera confirmation can last longer (about 2–3 s), as long as the vetoes in section 3 hold.
- **Particle filters.** They are only worth it for map-constrained prediction (corners, crop rows), for example to propagate along row lanes. CPU cost: 500 particles at 10 Hz is trivial in numpy.

### Gaps
- I found no human side-step kinematics dataset with acceleration numbers specific to person following.
- I did not extract quantitative IMM vs CV comparisons for people tracking from the UTS paper.

## 5. Re-acquisition after loss: search behaviours, blind corners, re-ID on re-entry

### Takeaway
The documented baseline is a state machine:
1. go to the last observed position (LOP);
2. go to the predicted position;
3. rotate and scan.

It recovers in about 4–7 s at corridor corners (Algabri & Choi 2021). Field- or belief-based search (RPF-Search 2025) raises success rates to 92–100% against about 94% or less for the go-to-last-seen and particle baselines. Re-acquisition must be gated by appearance re-identification, because the main failure observed after recovery is locking onto a different person.

### Cited Findings
- **Algabri & Choi 2021 (Applied Sciences).**
  - States: LOP (navigate to last observed position), then LPP (navigate to predicted position with move_base + TEB), then Searching (rotate and scan). If the target was last seen within 1 m, the robot skips straight to searching.
  - Results:
    - In a corridor with two corners it reached the goal in 9/10 runs. The one failure was misidentifying a non-target person.
    - Recovery time was 5.52 s and 6.91 s at the two corners, with recovery distances of 2.76 m and 3.70 m.
    - In a single-corner comparison, recovery time fell from 15.6 s to 4.13 s versus their earlier work.
  - Hardware: Orbbec Astra RGB-D camera (60 deg HFOV), RPLiDAR A2M8 for navigation, onboard i5 running ROS Kinetic, SSD detector at about 25 FPS on an i7 CPU.
  - Source: [MDPI](https://mdpi.com/2076-3417/11/9/4165)
- **RPF-Search (arXiv 2503.02188, v2 July 2025).**
  - Method: a belief-guided search field scores frontiers by information gain, collision risk, target-existence probability (SVR trajectory prediction plus Gaussian propagation) and probability inheritance.
  - Baselines: GoToLostLocation, GoToPredictedLocation (each with or without next-best-view), Active Graph-SLAM, and the HB-Particle filter.
  - Results:
    - 100% success in topographic-occlusion rooms against at most 94% for the best baseline, with SPL 96–97%.
    - 92–100% success in dynamic-occlusion scenarios, 21–58% higher than the second-best baseline.
    - 10/10 in real-world trials.
  - Belief-field update: 10–26 ms.
  - Platforms: Kobuki with 2D LiDAR and RGB-D in simulation; Scout-Mini with a 120 deg stereo camera in the real world. Uses OctoMap and VIO.
  - Code: [medlartea.github.io/rpf-search](https://medlartea.github.io/rpf-search). ROS version not stated.
  - Source: [arXiv](https://arxiv.org/html/2503.02188v2)
- A Ben-Gurion University thesis (Dror Katz) implements "Search-After-Disappear": return to the person's last known position and turn in the direction computed before the loss. It also compares direct following with "history following", which drives through the person's past positions — [BGU thesis PDF](https://in.bgu.ac.il/en/robotics/thesis/DrorKatz.pdf)
- From the same search, as summarised by the search tool:
  - Hoang et al. drive quickly to the point where the target was lost and use a Kalman filter to predict where the target went.
  - Shin et al. use a "Following Field" that pushes the robot out of occluded areas while attracting it to the target.
  - Funato et al. fuse a worn IMU with a laser range finder to estimate the target's position while it is hidden.
  - Source: [Socially-aware multi-agent following, arXiv 2109.01874](https://arxiv.org/pdf/2109.01874) (secondary; these attributions come through a search summary and I did not verify them against the originals)
- A 2026 preprint (arXiv 2609.07091) combines 2D LiDAR with YOLO/DeepSORT and an EKF. When the track is lost it switches to map-based recovery, a breadth-first search projecting the last trajectory along walking lanes. I did not verify its date or content beyond the search snippet — [arXiv 2609.07091](https://arxiv.org/pdf/2609.07091)
- Koide & Miura's online-boosting identifier is the pattern for re-ID on re-entry. It handles similar-looking people and severe illumination (RAS 2016) — [Koide RAS 2016](https://staff.aist.go.jp/k.koide/assets/pdf/ras2016.pdf); [MDPI 2022](https://www.mdpi.com/1424-8220/22/21/8422/html)

### Inferences
This is a recommended lost-target policy for the farm robot. It is CPU-cheap and fits ROS 2 Humble with Nav2 or a simple local controller.
- **State LOST_SHORT (0–1 s since the last good association).**
  - Keep the IMM predicting in the odom frame.
  - Slow to about 50% speed.
  - Turn towards the predicted bearing, not the raw last bearing. For a side-step out of a 70 deg FOV, rotating towards the last side seen recovers the target within about 1 s in most cases, because the LiDAR's 360 deg view usually still holds the cluster.
  - Do not let LiDAR-only reassociation retarget onto static clusters (section 3).
- **State LOST_SEARCH (1–5 s).**
  - Drive to the last observed position, or to the predicted position if speed was above about 0.5 m/s, at reduced speed, with obstacle avoidance.
  - At a blind corner (the last bearing is next to a large occluder in the scan), go to a point offset from the corner that gives line of sight around it. This approximates RPF-Search's frontier choice.
- **State LOST_ROTATE (5–15 s).** Stop and rotate in place towards the side of the last motion, then sweep.
- **State WAIT (after 15 s).** Stop and wait for re-enrolment, for example the person standing in front of the camera. Safety first on a farm.
- **Re-entry gating.**
  - The target label is re-assigned only when the camera sees a person whose appearance score passes a threshold and whose position is plausible given elapsed time × max walking speed.
  - Appearance options: HSV histogram of the torso box, or a lightweight re-ID embedding such as OSNet-x0.25 on CPU. I did not benchmark either in this session.
  - LiDAR-only re-acquisition is allowed only if exactly one moving person-like cluster lies inside the reachable disc.
- **Bring the camera to the person.** The 70 deg FOV is the main cause of loss on side-steps. The LiDAR sees 360 deg, so rotating the base, or a cheap pan servo, to keep the target track centred is the simplest technique for failure (3). It turns many "leave the image" events into brief edge events.

### Gaps
- I found no farm or orchard-specific person-following re-acquisition study with numbers.
- I could not fetch the Islam, Hong & Sattar 2019 survey ("Person-following by autonomous robots: a categorical overview", IJRR). The arXiv ID I tried, 1812.08241, was a different paper. Its taxonomy of target-loss handling is not covered here.
- I did not quantify the cost of re-ID embeddings on a CPU in this session.

## 6. Open-source person-following and people-tracking stacks (camera + 2D LiDAR)

### Takeaway
No maintained ROS 2 Humble stack fusing a camera with a 2D LiDAR turned up in this session. The realistic path is to compose:
- `ros2_leg_detector` (ROS 2 port of Leigh), or a retrained forest or DR-SPAAM via a community ROS 2 port, as the LiDAR detector;
- the existing YOLOv8n node;
- a custom asynchronous EKF/IMM with the vetoes from section 3.

SPENCER and Koide's stacks are ROS 1 reference designs.

### Cited Findings
- `angusleigh/leg_tracker` (ROS 1, Indigo–Melodic) and the ROS 2 Foxy port `mowito/ros2_leg_detector` — [mowito](https://github.com/mowito/ros2_leg_detector); [petschekr fork](https://github.com/petschekr/leg_tracker); [ROS index leg_detector (ROS 1 wg-perception)](https://index.ros.org/p/leg_detector)
- `VisualComputingInstitute/2D_lidar_person_detection` provides DROW3 and DR-SPAAM, a ROS 1 node, and a link to a community ROS 2 adaptation — [GitHub](https://github.com/VisualComputingInstitute/2D_lidar_person_detection)
- `spencer_people_tracking` supports ROS Kinetic, Melodic and Noetic. It provides laser and RGB-D detectors, NN and MHT trackers, and group tracking — [GitHub fork](https://github.com/yangtze1006/spencer_people_tracking); [YOLO variant](https://github.com/PhiAbs/spencer_people_tracking_yolo)
- Koide & Miura person following uses LRF people tracking plus online-boosting identification, with a later monocular-only version — [project page](https://staff.aist.go.jp/k.koide/assets/projects/person_following/index.html)
- RPF-Search's code and results are linked from [medlartea.github.io/rpf-search](https://medlartea.github.io/rpf-search) (via [arXiv](https://arxiv.org/html/2503.02188v2))

### Inferences
These are background knowledge I did not verify this session; check before relying on them.
- Koide's `monocular_person_following` repo is ROS 1.
- The `ros2_people_msgs` / `people_msgs` messages are used by Nav2's social-navigation work.
- `leg_detector` in `wg-perception/people` has ROS 2 branches of the `people` stack (people_msgs) for Humble.
- Porting `ros2_leg_detector` from Foxy to Humble is mostly a build and API matter.
- Priority order for the two failure modes, by impact per effort:
  1. Ego-motion and time-stamp compensation of camera bearings.
  2. Multi-cluster tracking with static-object veto plus bounded coast and identity decay.
  3. Rotating the base to keep the target in the camera FOV.
  4. 2-model IMM.
  5. LOST state machine (LOP, then predicted, then rotate, then wait) with appearance-gated re-entry.
  6. Retrain the cluster classifier on 0.7 m-height Tmini scans.
  7. Optional: DR-SPAAM via the ROS 2 port, only if a CPU benchmark shows at least 10 Hz.

### Gaps
- I did not verify any ROS 2 Humble package for Koide-style identification or for camera + 2D-LiDAR fused people tracking.
- I did not check the activity of the community ROS 2 DR-SPAAM port (nilum2002).
