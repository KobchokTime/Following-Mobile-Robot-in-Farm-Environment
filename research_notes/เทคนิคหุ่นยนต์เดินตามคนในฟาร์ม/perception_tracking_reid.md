# Camera-side person detection, multi-object tracking and re-identification for a low-cost outdoor person-following robot

Scope: the robot uses a monocular Logitech C922 (~70 deg HFOV) mounted low, YOLOv8n on OpenVINO on a CPU-only UP Board (~5.8 detections/s), and ROS 2 Humble. Target identity is kept by a Bayesian confidence model over YCbCr clothing colour, bounding-box size and LiDAR range. Two failure modes are covered: (1) the box is lost when the target is closer than ~0.6 m, and (5) identity switches with look-alike people and with sun/shade changes.

Research notes, 2026-12-02. Every Cited Finding was taken from a page fetched or searched in this session. Anything not verified is under Inferences or Gaps.

## Q1. Which trackers (ByteTrack, OC-SORT, BoT-SORT, DeepSORT, StrongSORT, Deep OC-SORT, Ultralytics built-ins) handle ~6 Hz, occlusion and re-entry best, and which run on a CPU?

### Takeaway
Motion-only trackers (ByteTrack, OC-SORT) are almost free on a CPU, but IoU/Kalman association falls apart at low frame rates. At ~6 Hz with a single target, the deciding factors are ReID-gated association plus a long lost-track buffer, not the choice of SORT variant. Ultralytics ships BoT-SORT, ByteTrack, OC-SORT, Deep OC-SORT, FastTracker and TrackTrack built in. BoT-SORT's ReID is off by default and can use the detector's own features at "minimal overhead". The ROS 2 wrapper `yolo_ros` (Humble) exposes the Ultralytics trackers.

### Cited Findings
- **BoxMOT benchmark (mikel-brostrom/boxmot), MOT17 HOTA / MOTA / IDF1:** occluboost 71.10/78.50/85.28; BoT-SORT 69.68/78.23/82.33; BoostTrack 69.25/75.91/83.20; StrongSORT 68.05/76.19/80.76; Deep OC-SORT 67.95/75.83/80.54; ByteTrack 67.68/78.04/79.16; Hybrid-SORT 67.31/74.09/78.87; OC-SORT 66.44/74.55/77.90; SFSORT 62.65/76.87/69.18. The README reports no FPS. It offers a CPU-only install (`--extra cpu`) and a C++ backend (`--tracker-backend cpp`). — [boxmot GitHub](https://github.com/mikel-brostrom/boxmot)
- On BoxMOT's SportsMOT numbers (look-alike uniformed players, close to failure mode 5), IDF1 is: occluboost 89.36, Hybrid-SORT 81.88, StrongSORT 80.27, Deep OC-SORT 79.59, BoT-SORT 78.30, ByteTrack 76.90, OC-SORT 75.64. — [boxmot GitHub](https://github.com/mikel-brostrom/boxmot)
- OC-SORT (arXiv 2022, CVPR 2023) "runs at 700+ FPS on a single CPU" given off-the-shelf detections, and improves robustness during occlusion and non-linear motion. — [arXiv 2203.14360](https://arxiv.org/abs/2203.14360)
- ByteTrack (ECCV 2022) reports 80.3 MOTA, 77.3 IDF1 and 63.1 HOTA on the MOT17 test set at 30 FPS on a V100 GPU. It associates low-score boxes in a second stage instead of discarding them, which helps with partially occluded or clipped people. — [ByteTrack arXiv 2110.06864](https://arxiv.org/abs/2110.06864) (via search summary)
- **Frame-rate sensitivity:** ColTrack (arXiv 2308.05911, 2023) downsamples MOT17. The ByteTrack baseline IDF1 falls from about 77.5 at interval n=1 to 31.6 at n=6 (n=6 is about 5 FPS on 30 FPS video). The extracted table was garbled, so confirm the column against the PDF. The authors say these methods "rely on the Kalman filter and IOU matching" and that these are unreliable for fast-moving objects. — [ColTrack arXiv 2308.05911](https://arxiv.org/pdf/2308.05911) (via search summary)
- **StableTrack (arXiv 2511.20418, 2025), MOT17-val HOTA at 1 / 2 / 4 Hz detections:** Deep OC-SORT 42.8/52.8/59.5; StrongSORT++ 47.4/57.3/62.5; Hybrid-SORT-ReID 53.0/57.9/61.5; TrackTrack 53.3/60.6/64.8; StableTrack 64.9/64.8/65.3. From 4 Hz to 1 Hz, Deep OC-SORT loses 16.7 HOTA and StrongSORT++ loses 15.1. On MOT20-val, Hybrid-SORT-ReID drops from 64.7 to 25.5. StableTrack gates with box distance plus Re-ID similarity, then runs a second IoU stage with a looser Re-ID threshold, and uses a visual tracker (ASMS) to predict boxes between detections. The experiments use a YOLOX-X detector, which is GPU-class. No code link was found. — [StableTrack arXiv 2511.20418](https://arxiv.org/html/2511.20418)
- **Ultralytics built-in trackers:** BoT-SORT, ByteTrack, OC-SORT, Deep OC-SORT, FastTracker and TrackTrack. The current docs say the default when no tracker is passed is `tracktrack.yaml`; older versions defaulted to BoT-SORT.
  - Parameters: `track_buffer` (frames a lost track is kept), `track_high_thresh`, `new_track_thresh`, `match_thresh`, `fuse_score`. BoT-SORT only: `with_reid` (default off), `model` (`auto` or a path, which can be an OpenVINO directory), `proximity_thresh`, `appearance_thresh`, `gmc_method` (default `sparseOptFlow`, or none/orb/sift/ecc).
  - `model: auto` reuses the YOLO detector's native features "when available" at minimal overhead, and otherwise falls back to `yolo26n-cls.pt`.
  - `persist=True` keeps state between consecutive frames.
  — [Ultralytics Track docs](https://docs.ultralytics.com/modes/track/)
- A tutorial reports that ReID was integrated into Ultralytics in v8.3.114 and raises `track_buffer` to 300 for long occlusions. Older `botsort.yaml` mirrors show `track_buffer: 30` and `match_thresh: 0.8`. — [y-t-g tutorial](https://y-t-g.github.io/tutorials/yolo-reid); [botsort.yaml mirror](https://huggingface.co/spaces/hhxxhh/a1/blob/main/ultralytics/tracker/cfg/botsort.yaml)
- **ROS 2 integration:** mgonzs13/`yolo_ros` supports Humble (with Iron and Jazzy). Its tracking node uses Ultralytics tracking code with ByteTrack or BoT-SORT (default `bytetrack.yaml`) and has a pose (keypoints) mode. — [yolo_ros search summary / DeepWiki](https://deepwiki.com/mgonzs13/yolo_ros/2.2.2-trackingnode); a standalone `bytetrack_ros` also exists — [fateshelled/bytetrack_ros](https://github.com/fateshelled/bytetrack_ros)

### Inferences
- At 5.8 Hz a walking person (about 1.2 m/s) moves about 0.2 m between frames. At close range that is a large fraction of box width, so IoU matching becomes unreliable when the person is near or turning. This is consistent with the ColTrack and StableTrack degradation results.
- Because there is only one target, the existing Bayesian identity model already does the job of a MOT tracker's ReID stage. The useful additions are:
  - ByteTrack-style second-stage matching of low-confidence boxes (keeps clipped or close-range boxes).
  - OC-SORT-style observation-centric re-update after a gap.
  - A long `track_buffer` expressed in seconds, not frames: at 6 Hz, 30 frames is about 5 s.
- `track_buffer` defaults assume 30 FPS. At 6 Hz, the same number of frames covers five times longer in wall-clock time, so parameters should be retuned in time units.
- Every tracker's association cost (Hungarian matching on a few boxes) is negligible on an Atom/Celeron. The real CPU cost is the ReID network per crop (see Q2). The Ultralytics `model: auto` option, which reuses YOLO features, is the cheapest ReID path when Ultralytics is the runtime. Whether it works with an OpenVINO-exported YOLOv8n was not verified.
- The BoT-SORT camera-motion compensation (`sparseOptFlow`) costs CPU time. It may be worth it on a moving robot, but it can be disabled (`gmc_method: none`) if the LiDAR/odometry fusion already compensates ego-motion.
- DeepSORT has no fetched benchmark in this session. In BoxMOT it is superseded by StrongSORT, its improved successor.

### Gaps
- No measured FPS for any tracker plus ReID combination on an Intel Atom/Celeron board was found. BoxMOT publishes no speed numbers.
- No source benchmarked trackers at exactly 5 to 6 Hz. ColTrack's n=6 (about 5 FPS) is the closest, and its table extraction was garbled.
- BoT-SORT, ByteTrack and OC-SORT were not in the StableTrack low-frequency table.

## Q2. Lightweight ReID: what does each option cost per crop on a CPU, and how well does it work?

### Takeaway
Candidate appearance-embedding models, ordered by compute:
- OSNet x0.25: 0.08 GFLOPs, 0.2 M params, Market-1501 rank-1 91.2%.
- OpenVINO person-reidentification-retail-0288: 0.174 GFLOPs, rank-1 86.1%.
- MobileNetV2 ReID: 0.2 GFLOPs, rank-1 85.6%.
- OSNet x0.5: 0.27 GFLOPs, rank-1 92.5%.
- OpenVINO 0277: 1.99 GFLOPs, rank-1 96.2%.

All of these are a small fraction of a YOLOv8n pass, so one embedding per frame for the target plus a few candidates is affordable on the UP Board. Cross-domain accuracy is much lower than these same-domain numbers, which argues for online adaptation to the specific target (see Q3).

### Cited Findings
- **OSNet (deep-person-reid model zoo), params / GFLOPs / Market-1501 rank-1 (mAP):**

  | Model | Params | GFLOPs | Rank-1 (mAP) |
  |---|---|---|---|
  | osnet_x1_0 | 2.2 M | 0.98 | 94.2 (82.6) |
  | osnet_x0_75 | 1.3 M | 0.57 | 93.7 (81.2) |
  | osnet_x0_5 | 0.6 M | 0.27 | 92.5 (79.8) |
  | osnet_x0_25 | 0.2 M | 0.08 | 91.2 (75.0) |
  | mobilenetv2_x1_0 | 2.2 M | 0.2 | 85.6 (67.3) |
  | mobilenetv2_x1_4 | 4.3 M | 0.4 | 87.0 (68.5) |

  — [deep-person-reid MODEL_ZOO](https://github.com/KaiyangZhou/deep-person-reid/blob/master/docs/MODEL_ZOO.md)
- **Cross-domain (trained on MSMT17, tested on Market-1501), rank-1 (mAP):** osnet_x1_0 66.6 (37.5); x0_5 64.3 (34.9); x0_25 59.9 (31.0); osnet_ain_x1_0 70.1 (43.3). For Duke to Market, osnet_ain_x1_0 gets 61.0 (30.6). Instance/batch-norm "AIN" variants generalise better. — [deep-person-reid MODEL_ZOO](https://github.com/KaiyangZhou/deep-person-reid/blob/master/docs/MODEL_ZOO.md)
- **OpenVINO person-reidentification-retail-0277:** 1.993 GFLOPs, 2.103 M params, Market-1501 rank-1 96.2%, mAP 87.7%. Input 1x3x256x128 BGR. Output is a 256-d embedding compared by cosine distance. — [OpenVINO OMZ 0277](https://docs.openvino.ai/2023.3/omz_models_model_person_reidentification_retail_0277.html)
- **OpenVINO person-reidentification-retail-0288:** 0.174 GFLOPs, 0.183 M params, rank-1 86.1%, mAP 58.86%. Same 256x128 input and 256-d output. — [OpenVINO OMZ 0288](https://docs.openvino.ai/2023.3/omz_models_model_person_reidentification_retail_0288.html)
- **Colour histograms:** One paper argues that RGB, HSV or YUV histograms "will not be adequate" for an illumination-invariant representation and learns invariant colour features instead. A review notes HSV channels are the more robust of the common spaces. A hue-saturation histogram makes part of the descriptor illumination-invariant, while RGB keeps more discriminative information for dark and grey colours. Log-chromaticity space is also used for invariant ReID colour features. These findings come from CCTV benchmarks (VIPeR, PRID, CAVIAR), not robots. — [Learning Invariant Color Features, arXiv 1410.1035](https://arxiv.org/abs/1410.1035); [Review of Person ReID Techniques, arXiv 1511.02319](https://arxiv.org/pdf/1511.02319)
- Retinex preprocessing followed by an HSV histogram, paired with an illumination-tolerant texture descriptor (LOMO), is a classic hand-crafted combination. — [LOMO, arXiv 1406.4216](https://arxiv.org/pdf/1406.4216)
- Simple per-region colour features are fragile when people wear similar clothes (CARPE-ID, 2023). — [arXiv 2310.19413](https://arxiv.org/pdf/2310.19413v1)
- Ultralytics BoT-SORT can load an exported embedding model (ONNX, TensorRT engine or OpenVINO directory) through `model:`. — [Ultralytics Track docs](https://docs.ultralytics.com/modes/track/)

### Inferences
- **Cost estimate.** The YOLOv8n figure of about 8.7 GFLOPs at 640 px is the commonly published Ultralytics value; it was not fetched in this session. On that basis, an OSNet x0.25 or OMZ-0288 crop costs roughly 1 to 2% of a detector pass, OSNet x0.5 about 3%, and OMZ-0277 about 23%. At ~170 ms per YOLO frame, very rough FLOP scaling gives a few ms per crop for x0.25 or 0288 and tens of ms for 0277. These must be measured with OpenVINO `benchmark_app` on the UP Board, because small models are often memory- or overhead-bound.
- **Recommendation for failure mode 5.** Keep the YCbCr colour histogram as a cheap prior, and add a 256-d embedding (OMZ-0288 or OSNet x0.25/x0.5 exported to OpenVINO IR) computed only for the target track and candidates near the predicted target position, not every detection. Fuse cosine similarity as an extra likelihood in the existing Bayesian model.
- **Same-clothing look-alikes.** Colour alone cannot separate people in identical clothing. Combine:
  - texture or embedding features,
  - height estimated from box top or LiDAR plus camera geometry,
  - spatial-temporal continuity (LiDAR range and bearing gating).

  Algabri and Choi (Q3) show height and position features are what rescue black-shirt cases.
- Use the AIN (instance-normalisation) OSNet variants when possible, since domain shift between Market-1501 imagery and a farm is large.

### Gaps
- No measured per-crop latency was found for OSNet or OMZ ReID on Atom/Celeron (UP Board x5-z8350 / Apollo Lake) with OpenVINO.
- No gait-based ReID usable at ~6 Hz on a CPU was found. Gait typically needs higher frame rates and full-body silhouettes; this is unverified.
- No robot-specific outdoor comparison of HSV vs HS vs YCbCr vs log-chromaticity was found.

## Q3. Person-following-specific target identification: registration, online-learned classifiers, monocular person following

### Takeaway
The person-following literature converges on: register the target at start-up, then keep an online-updated classifier over appearance features, with short-term plus long-term sample memories, and fuse it with motion and geometry gating. Examples:
- Koide & Miura: CCF + online boosting (2018, 2020).
- "Following Closely": online ridge regression on a CNN descriptor (2022).
- Ye et al.: online continual learning ReID (2023/2024).
- Algabri & Choi: colour + height + position + IoU with online boosting (2022).

This is the closest analogue to the current Bayesian model. The main upgrade is an *online-learned* discriminator against the non-targets actually seen, rather than a fixed colour template.

### Cited Findings
- **koide3/monocular_person_following:** a ROS (1) framework. People are detected with tf-pose-estimation and tracked in robot space with an Unscented Kalman Filter using ground-plane information. Target identification uses Convolutional Channel Features with online boosting, which also gives re-identification. Tested on a Jetson Xavier (JetPack 4.5.1, GPU); depends on TensorFlow, dlib and flann. — [koide3/monocular_person_following](https://github.com/koide3/monocular_person_following)
- Koide, Miura and Menegatti, "Monocular Person Tracking and Identification with Online Deep Feature Selection for Person Following Robots", *Robotics and Autonomous Systems* 124:103348 (2020). The abstract claims it outperforms existing identification methods for mobile robots and works indoors and outdoors. No numbers were retrieved. — [dblp](https://dblp.dagstuhl.de/rec/html/journals/ras/KoideMM20); [project page](https://staff.aist.go.jp/k.koide/assets/projects/person_following/index.html); earlier CCF paper at IAS-15 (2018) — [ccf_person_identification](https://www.github.com/koide3/ccf_person_identification)
- **Algabri & Choi, "Online Boosting-Based Target Identification among Similar Appearance for Person-Following Robots", *Sensors* 22(21):8422 (2022):**
  - Features: upper-body clothing colour (HSV, area ratio in an ROI), height difference vs. the last frame (from RGB-D and camera height), horizontal image position difference, and a modified IoU that resists partial-occlusion drops. All are min-max normalised.
  - Classifier: OzaBoost with 40 decision stumps.
  - Successful runs out of 13 with similar-colour distractors: blue 13/13, white 12/13, black 11/13 with four features; colour+height only on black shirts, 8/13. Whole-system tracking rate was about 0.99 / 0.98 / 0.93.
  - Ran at about 24 fps on an Intel i5 CPU (MobileNet-SSD detector), ROS Kinetic.
  - Limitations: fails with identical clothing *and* similar height; cannot recover from a wrong target choice. Tested only indoors in a corridor.

  — [PMC9658503](https://pmc.ncbi.nlm.nih.gov/articles/PMC9658503/)
- **"Following Closely: A Robust Monocular Person Following System for Mobile Robot" (arXiv 2204.10540, 2022):**
  - Tracks with bounding-box *width* instead of height, because width "can be observed even at a close distance". Identifies the target with a 512-d DeepSORT-style global descriptor plus an online ridge regression classifier trained on long- and short-term samples. Detector is YOLOX.
  - Evaluated from 0.5 to 7.0 m. Mean error is about 0.35 m in the 0.5 to 1 m range.
  - Precision at a 50 px threshold on the public dataset: Koide's HEIGHT_CCF 92.0%, WIDTH_CCF 96.2%, WIDTH_GRR 97.3%.
  - Hardware: i5-10200H laptop with a GTX 1650 GPU. No FPS reported.

  — [arXiv abs](https://arxiv.org/abs/2204.10540); [HTML](https://arxiv.org/html/2204.10540)
- Ye et al., "Person Re-Identification for Robot Person Following with Online Continual Learning" (arXiv 2309.11727, RA-L 2024). The feature extractor is optimised online using short- and long-term experiences, with a memory manager for long-term samples. The authors claim it beats the state of the art under severe appearance change and visually similar distractors; no numbers were retrieved. — [arXiv 2309.11727](https://arxiv.org/abs/2309.11727)
- Other 2022 to 2023 approaches:
  - Lightweight multimodal domain-generic ReID metric for person-following robots, with impostor handling (Sensors 2023). Full text was blocked by a browser check. — [PMC9866428](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9866428/)
  - CARPE-ID, continual adaptation (2023). — [arXiv 2310.19413](https://arxiv.org/pdf/2310.19413v1)
  - 360 deg registration plus face/torso ReID (2023). — [arXiv 2309.12479](https://arxiv.org/pdf/2309.12479v1)
  - RGB-D transformer tracker for a uniform crowd (2022). — [arXiv 2205.10553](https://arxiv.org/pdf/2205.10553)
  - FollowMe: ReID plus gestures (2023). — [arXiv 2311.12992](https://arxiv.org/pdf/2311.12992)
- Survey: Islam, Hong & Sattar, "Person-following by autonomous robots: a categorical overview", *IJRR* 38(14):1581–1618 (2019). It categorises by medium, sensors, interaction, granularity and autonomy, and compares methods qualitatively. — [UMN](https://experts.umn.edu/en/publications/person-following-by-autonomous-robots-a-categorical-overview/); [arXiv 1803.08202](https://arxiv.org/abs/1803.08202v4)

### Inferences
- **Registration phase.** At start-up, have the operator stand at about 1.5 to 2 m and turn around (front, side, back) to collect positive crops and embeddings. Negatives are collected online from every non-target detection. This is the Koide, Following Closely and Srouji pattern.
- **Online classifier.** A ridge regression or logistic classifier on 256-d embeddings plus the colour histogram is cheap on a CPU (microseconds per update). Keep separate short-term and long-term buffers so that a sun/shade transition updates the short-term buffer without corrupting the long-term identity.
- Update only when confidence is high and no other person is nearby (LiDAR-gated). This avoids drift onto a look-alike, which is the failure Algabri and Choi admit they cannot recover from.
- Koide's original package is ROS 1 and needs a GPU (TensorFlow pose). Its *concepts* port to the UP Board, but the code would need re-implementation in ROS 2 with OpenVINO models.

### Gaps
- Numeric results for Koide 2020 and Ye 2023/24 were not retrieved; only the abstracts were read.
- No person-following identification paper validated on a CPU-only Atom-class board was found. The closest is Algabri on an i5 at about 24 fps.
- No open-source ROS 2 Humble port of monocular_person_following was found.

## Q4. Close-range / partial-body detection (failure mode 1, under ~0.6 m)

### Takeaway
The best-evidenced monocular fix is to stop depending on full-body height and use cues that survive close range:
- box *width* (Following Closely, tested down to 0.5 m);
- low-confidence-box association (ByteTrack second stage);
- LiDAR leg detection as the primary sensor in the near zone.

ROS 2 LiDAR leg detectors exist: a Foxy port of leg_detector, and DR-SPAAM (ROS node released). Humble compatibility of both is unverified. The cheapest system-level fix is a minimum follow distance above the camera's blind distance, plus a handover to LiDAR-only tracking below it.

### Cited Findings
- Monocular person-following systems "often fail to track the target at a close distance" because they need full-body visibility. Using width keeps tracking at close range; experiments cover 0.5 to 7.0 m, with a mean error of about 0.35 m at 0.5 to 1 m. — [Following Closely, arXiv 2204.10540](https://arxiv.org/html/2204.10540)
- Algabri and Choi use a *modified IoU* designed so that partial-occlusion drops in box size do not break the identity. — [PMC9658503](https://pmc.ncbi.nlm.nih.gov/articles/PMC9658503/)
- ByteTrack keeps low-score detection boxes for a second association stage instead of discarding them. — [ByteTrack arXiv 2110.06864](https://arxiv.org/abs/2110.06864)
- `yolo_ros` (Humble) supports YOLO pose models (keypoints) as well as boxes. — [yolo_ros DeepWiki](https://deepwiki.com/mgonzs13/yolo_ros/2.2.2-trackingnode)
- **LiDAR leg detection in ROS 2:**
  - mowito/ros2_leg_detector is a port of the ROS 1 leg_detector (A. Leigh) for Foxy. It subscribes to `/scan`, publishes tracked people, and was trained for 0.33 deg scanners, so other resolutions may need retraining. — [ros2_leg_detector](https://github.com/mowito/ros2_leg_detector); [ROS Discourse](https://discourse.ros.org/t/ros2-foxy-compatible-leg-detector/18387)
  - DR-SPAAM (2020) is a learned 2D-range person detector with a released PyTorch ROS node and pretrained models. — [arXiv 2004.14079](https://arxiv.org/pdf/2004.14079)
  - An embedded 2D-LiDAR person tracker for navigation (2024). — [arXiv 2412.15000](https://arxiv.org/pdf/2412.15000)
- Koide's package tracks people in robot space with a UKF using ground-plane constraints. This allows state propagation when the image box degrades. — [koide3/monocular_person_following](https://github.com/koide3/monocular_person_following)

### Inferences
- **Geometry check.** For a camera a few tens of cm above ground with a ~43 deg vertical FOV (C922 at 16:9 with ~70 deg HFOV), a person at 0.6 m only fills the frame up to roughly hip or thigh height. YOLOv8n trained on COCO full or upper bodies is then out of distribution. Options:
  - Tilt the camera up by about 10 to 20 deg. This trades away the far-range ground view.
  - Mount the camera higher (chest height), so the torso stays in view at 0.6 m.
  - Use a wider lens (C922 is fixed). A ~120 deg USB camera would keep more of the body in view.
  - Add a second, upward-tilted or wide camera for the near zone.

  All of these change calibration and the LiDAR-camera extrinsics.
- **Near-zone mode switch.** When the box touches the image top or bottom edge (clipped), or LiDAR range is under ~0.8 m, freeze the appearance model (no updates from clipped crops). Then track the target by LiDAR leg clusters, gated by the last fused position. Use the camera only for bearing confirmation (box centre x, or leg-region colour), and re-acquire appearance when range is above ~1 m again.
- **Minimum follow distance.** Setting the controller's stand-off to ≥1.0 to 1.2 m, larger than the camera's full-torso distance, removes most of failure mode 1 at zero compute cost. It is the safest first change for a farm transport robot, where getting closer than 0.6 m is also a collision hazard.
- **Leg / lower-body detection on the image.** YOLOv8n-pose gives hip, knee and ankle keypoints that remain visible at close range. Cost is similar to YOLOv8n-det, so it is a replacement, not an addition, on the UP Board. Alternatively, fine-tune YOLOv8n on lower-body crops labelled as "person". Both are unverified on this hardware.
- MoveNet Lightning is a single-person pose model that could run on the target crop only. No CPU numbers were retrieved in this session.

### Gaps
- No benchmark of YOLOv8n-pose or MoveNet CPU latency on Atom/Celeron with OpenVINO was retrieved.
- No paper specifically evaluating leg-only camera detection for person following below 0.6 m was found. Following Closely stops at 0.5 m.
- Humble build status of ros2_leg_detector and DR-SPAAM is unverified.

## Q5. Illumination robustness (sun/shade): chroma spaces, colour constancy, exposure, HDR, CLAHE

### Takeaway
Evidence from ReID literature: raw RGB, HSV or YUV histograms are not illumination-invariant. Hue-saturation (dropping V/Y) or log-chromaticity are partially invariant, and Retinex-style normalisation plus texture helps. Learned embeddings (OSNet-AIN) and online model updating are the stronger fix. YCbCr with Y dropped, i.e. Cb-Cr only, is analogous to HS. Camera-side settings (exposure, white balance, CLAHE) were not covered by retrieved sources.

### Cited Findings
- Using RGB, HSV or YUV histograms "will not be adequate" for illumination invariance; learned invariant colour features are proposed. — [arXiv 1410.1035](https://arxiv.org/abs/1410.1035)
- HSV channels are more robust against illumination changes than other common spaces. A hue-saturation histogram makes part of the descriptor illumination-invariant, but RGB is more discriminative for dark and grey clothing. — [arXiv 1511.02319](https://arxiv.org/pdf/1511.02319) (via search summary)
- Log-chromaticity colour space has been used for invariant ReID colour features. Retinex preprocessing followed by an HSV histogram plus an illumination-tolerant texture descriptor (LOMO). — [arXiv 1406.4216](https://arxiv.org/pdf/1406.4216) (via search summary)
- Few studies compare colour spaces for ReID. Less invariant spaces with more discriminative power can win in some conditions. — [Learning Invariant Color Features, ar5iv](https://ar5iv.labs.arxiv.org/html/1410.1035) (via search summary)
- Instance-normalised OSNet-AIN generalises better cross-domain: 70.1 vs 66.6 rank-1 for MSMT17 to Market. — [deep-person-reid MODEL_ZOO](https://github.com/KaiyangZhou/deep-person-reid/blob/master/docs/MODEL_ZOO.md)
- Online continual learning ReID was proposed specifically against domain shift from lighting and viewpoint changes. — [arXiv 2309.11727](https://arxiv.org/abs/2309.11727)

### Inferences
- **Colour features.** In the existing model, use only Cb and Cr, and normalise them, e.g. rg-chromaticity or a grey-world correction on the crop. Ignore Y, or weight it lightly. Keep separate dark/grey handling: chroma is unreliable for black, white and grey clothing, which is exactly where the Algabri black-shirt case degrades.
- **Colour constancy per frame.** Grey-world or shades-of-grey normalisation over the whole image (or the ground region) before histogramming costs well under 1 ms. It removes global sun/shade colour casts but not the shadow-on-half-the-body case.
- **CLAHE.** Applying CLAHE on Y before *detection* can help YOLO in strong backlight or shade. For *ReID colour* it should be avoided, because it alters chroma statistics locally. Not verified with sources.
- **C922 exposure and white balance.** These are exposed through v4l2 (`exposure_auto`, `exposure_absolute`, `white_balance_temperature_auto`, `backlight_compensation`), in ROS 2 via `usb_cam` or `v4l2_camera` parameters. Two options:
  - Fixed white balance prevents the camera's AWB from shifting the target's apparent colour.
  - Auto exposure with backlight compensation helps the detector.

  Unverified with sources in this session. The C922 has no true HDR sensor mode, also unverified.
- **Online updating.** A short-term appearance buffer that adapts over seconds, as in Koide, Following Closely and Ye, is the most robust remedy for sun-to-shade walking. Gate updates on high LiDAR-geometric confidence.

### Gaps
- No retrieved source quantified sun/shade effects for outdoor person-following robots, or compared YCbCr vs HSV vs chromaticity on robot data.
- No sources were retrieved on C922/UVC exposure or white-balance tuning, CLAHE for detection, or HDR, so these remain engineering recommendations.
- The Syed et al. (Sensors 2023) lightweight multimodal ReID paper, which explicitly addresses indoor/outdoor illumination, could not be read: PMC served a browser check.
