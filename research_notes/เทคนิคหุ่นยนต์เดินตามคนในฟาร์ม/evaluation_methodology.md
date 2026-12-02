# Evaluation Methodology for Person-Following Robots (for a low-cost outdoor farm follower: monocular camera + 2D LiDAR, Bayesian identity confidence, ROS 2)

Research date: 2026-12-02. About 18 tool calls. Several full texts (Koide & Miura RAS 2016, the MDPI Robotics 2026 Spot paper, the RL-DWA UWB paper, the Francis et al. metric sections) could not be fetched; anything taken from them is listed under Gaps rather than reported as fact.

## 1. Metrics used in person-following papers (definitions, measurement, typical values)

### Takeaway
No single standard metric exists. Recent work combines (a) perception or identity metrics (correct-tracking rate, wrong-tracking or ID-switch counts, MOTA/IDF1/HOTA for multi-person tracking), (b) following metrics (distance error, following success or target-visibility ratio, target-lost rate, re-acquisition success within a time limit), and (c) safety and comfort metrics (collision-free rate, time in personal or private zones, jerk, planning time). Follow-Bench (T-ASE 2026) is the most complete current catalogue and also shows good statistical practice.

### Cited Findings
**Following-quality metrics**
- Distance Error (DE) is the difference between the tracker's distance estimate and the ground-truth distance. Following Success (FS, in [0,1)) compares the distance travelled by the robot with the distance travelled by the target, so losing the target early gives a low FS. The authors argue that distance error and trajectory matching, which most prior work used, are "insufficient, especially with distractors". — [Ghimire et al. 2022, arXiv:2205.10553](https://arxiv.org/html/2205.10553v1)
- Typical values from that study: DE about 0.5 m with no distractor; above 1.2 m for state-of-the-art 2D trackers with distractors; about 0.6 m for the proposed DTRD tracker with two crossing distractors. FS is about 0.2 for 2D trackers and about 0.6 for DTRD with distractors. FPS should stay above 20 (KeepTrack about 13 FPS fails this). Exact values appear only in figures. — [Ghimire et al. 2022](https://arxiv.org/html/2205.10553v1)
- Follow-Bench metric set:
  - Avoidance Success Rate: % of runs with no collision.
  - Search Success Rate: % of runs where the target is re-found within a time limit after loss.
  - SPL: search success weighted by path length.
  - Overall Success Rate: no collision and tracking resumed before the run ends.
  - Target Visibility Ratio: fraction of time the target is visible.
  - Path length, average velocity, acceleration, and jerk (m/s³, from velocities sampled at 0.1 s).
  - TinTPerson: fraction of time within the target's personal zone, 0.45–1.2 m.
  - TinPrivate: fraction of time inside another pedestrian's private zone, below 0.45 m.
  - Angle deviation from the preferred following angle.
  - Following distance: surface to surface, default 1.5 m.
  - Planning time in ms.

  — [Ye et al., Follow-Bench, arXiv:2509.10796, accepted T-ASE 2026](https://arxiv.org/html/2509.10796)
- Typical Follow-Bench simulation numbers in hard settings (20–30 pedestrians, 100 trials each): success rate 44–52% for MPC variants; TinTPerson 36–50%; jerk 19–29 m/s³. Mean planning time ranges from 0.1 ms (SFM) to 94 ms (MPC with trajectory prediction). — [Follow-Bench](https://arxiv.org/html/2509.10796)
- Other success definitions in the literature:
  - "Following rate": the fraction of steps where the robot is 1–2 m from the human and facing them. — [arXiv:2404.11327](https://arxiv.org/html/2404.11327)
  - "Target lost rate": episodes where robot–target distance exceeds a validity threshold at any time, reported together with average following distance. — [arXiv:2608.10056](https://arxiv.org/pdf/2608.10056)
  - Task success rate, collision rate, SPL, search success within 5 s of occlusion, and navigation time. The authors warn that path length and time must be read together with success, because failed episodes give shorter paths. — [PPO-GAT-Follow, PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC13468753/)
- A University of Toronto thesis groups person-following metrics into three areas: tracking quality (for example, success rate and number of losses), quality of following behaviour, and quality of interaction. — [U. Toronto thesis](https://utoronto.scholaris.ca/server/api/core/bitstreams/0cc68521-80fd-4e3f-83e4-c1075823c85e/content)
- Older long-range outdoor work reported cumulative following distance: a 3D-LiDAR follower covered 3.5 km in total over three test drives. — [Autonomous Person Following with 3D LIDAR in Outdoor Environments](https://www.researchgate.net/publication/282323215_Autonomous_Person_Following_with_3D_LIDAR_in_Outdoor_Environments)

**Identity and tracking metrics**
- Frame-level decision states:
  - Correct Tracking (CT): following the right person.
  - Correct Loss (CL): correctly reporting the target as lost.
  - Wrong Tracking (WT): following the wrong person.
  - Wrong Loss (WL): reporting loss although the target is visible.

  "CT + CL" is the system's correct-decision rate. The paper also reports a ReID success rate (share of re-identification events matched to the correct ID) and per-frame processing time. — [Shen et al. 2026, MAKE 8(2):39](https://www.mdpi.com/2504-4990/8/2/39)
- HOTA is the geometric mean of Detection Accuracy (DetA) and Association Accuracy (AssA), averaged over localisation thresholds. The paper argues that MOTA (Bernardin & Stiefelhagen 2008) overweights detection, IDF1 (Ristani et al. 2016) overweights association, and neither measures localisation. — [Luiten et al., IJCV 129(2):548–578, 2021](https://link.springer.com/article/10.1007/s11263-020-01375-2)
- JRDB (JackRabbot) provides 2D boxes from 5 cameras and a panorama, 3D boxes from two LiDARs, 2D–3D links and tracks: about 2.3–2.4 M boxes, 1.8 M 3D cuboids, and more than 3,500 trajectories. It benchmarks detection, 3D orientation and multi-object tracking. It is indoor and outdoor on a university campus, not agricultural. — [Martín-Martín et al., JRDB, arXiv:1910.11792 (TPAMI 2021)](https://arxiv.org/pdf/1910.11792)

**Latency**
- Follow-Bench reports planner computation time (ms). Ghimire et al. treat tracker FPS above 20 as a requirement. Shen et al. report about 20 ms per frame for obstacle perception. — [Follow-Bench](https://arxiv.org/html/2509.10796); [Ghimire 2022](https://arxiv.org/html/2205.10553v1); [Shen 2026](https://www.mdpi.com/2504-4990/8/2/39)

**Crowd and social-navigation metrics that can be reused**
- The CrowdBot simulation benchmark (Grzeskowiak et al., ICRA 2021) defines seven metrics in three groups: path efficiency, effect on crowd flow, and crowd proximity. — [arXiv:2104.14177](https://arxiv.org/pdf/2104.14177)
- Paez-Granados et al. (IROS 2022) note that earlier work mainly used collisions, success rate and time to goal. They add metrics for efficiency, controller response and crowd interaction, across low, medium and high crowd densities and sparse, flow and mixed crowd types. — [arXiv:2208.02121](https://arxiv.org/abs/2208.02121v1)
- Francis et al. say social navigation has no single reference metric like SPL, so several metrics are reported. Their guideline M1 is "Report widely used metrics". They distinguish task-wise metrics (suited to benchmarking) from step-wise metrics, and name success rate, SPL and personal-space compliance (PSC). They recommend ablations, which are often run in simulation. — [Francis et al., ACM THRI 2025, arXiv:2306.16740](https://arxiv.org/abs/2306.16740)

### Inferences
- Suggested reporting set for this robot, mapped to the planned experiments:
  - E5: report per frame CT/CL/WT/WL and wrong-target switches. Optionally report IDF1/HOTA on annotated bag replays, because IDF1 directly rewards keeping the right identity.
  - E6: report following-distance mean, RMSE and P95 against the set distance; FS or target-visibility ratio; target-lost events per run and per km; time-to-reacquire with search success within T seconds (e.g. 5 s, as PPO-GAT-Follow uses); minimum separation to the target and to bystanders; interventions or e-stops per run and per km; and jerk.
  - E2: report the end-to-end latency distribution (median, P95, max), not only the mean.
- Under Follow-Bench's definitions, "0 contacts" in the twin corresponds to Avoidance Success Rate. The twin's 107/110-style pass counts correspond to overall SR.

### Gaps
- I did not find a published, standardised definition of "interventions per km" for person followers. Field-robotics papers use it informally; I have no citable source.
- I could not retrieve the exact formula for Ghimire's FS, beyond the comparison of travel distances.

## 2. Ground-truth methods on a budget

### Takeaway
Labs use motion capture (OptiTrack), which is impractical outdoors on a farm. Outdoor studies use an onboard 3D LiDAR as reference, RTK-GPS trajectories, UWB anchor systems, or a total station. For a 2D-LiDAR + monocular system, a credible low-cost stack is: tape or grid marks for static E1/E3; a reference sensor more accurate than the one under test for dynamic runs (RTK-GPS on person and robot, or a few UWB anchors); and manually annotated video or bag frames for identity.

### Cited Findings
- OptiTrack motion capture gave ground truth for robot and person positions in Ghimire et al.'s indoor person-following evaluation. — [arXiv:2205.10553](https://arxiv.org/html/2205.10553v1)
- An orchard/vineyard follower:
  - Ground truth: a 16-line LiDAR's target positions gave localisation ground truth for a RealSense camera, and RTK-GPS recorded robot and target trajectories.
  - Accuracy over three trials: mean 0.071 m, max 0.217 m, SD 0.051 m, P95 0.172 m.
  - Caveat: the paper does not say how the LiDAR and camera frames were aligned.

  — [Shen et al. 2026](https://www.mdpi.com/2504-4990/8/2/39)
- UWB as reference: one person-following study placed four UWB anchors around the test area for reference data and reported angular error, RMSE and MAE. (Taken from a search snippet; full text not verified.) — [Eirale et al. 2022, arXiv:2211.04993](https://arxiv.org/abs/2211.04993)
- UWB accuracy is limited:
  - Average dynamic errors on a mobile robot were 0.3–0.4 m for Pozyx and 0.1–0.2 m for GoT. (Search snippet.) — [Sensors 22:2927 (AAU)](https://vbn.aau.dk/ws/files/482474789/sensors_22_02927.pdf)
  - UWB+vision fusion gave 0.14 m average error. (Search snippet.) — [J. Intell. Robot. Syst. 2023](https://link.springer.com/content/pdf/10.1007/s10846-023-02037-4.pdf)
- A total station (about 1 mm accuracy) has been used as the reference for UWB evaluation. NIST-related work reviews UWB, indoor GPS and camera motion capture as human-tracking ground truth. (Search snippets.) — [UWB/NLOS paper arXiv:2205.05939](https://arxiv.org/pdf/2205.05939); [core.ac.uk 357608487](https://core.ac.uk/download/357608487.pdf)

### Inferences
- A reference should be several times more accurate than the error being measured. UWB (0.1–0.4 m) is therefore too coarse as ground truth for the follow-distance error of a 2D LiDAR (typically centimetre-level range), but adequate for counting target-loss and wrong-target events.
- Recommended stack for this robot:
  - E1 and E3: tape marks on a radial grid every 1 m and every 15–30°, with a person standing on marks. Report bias, SD and RMSE per range bin.
  - E6: the robot's own 2D LiDAR range to the target is not independent ground truth. Use an independent reference: an overhead or tripod video of ground marks, RTK-GPS (about 2 cm) on both robot and person, or a total station if one can be borrowed.
  - E5: human annotation of the camera bag (target ID per frame) as identity ground truth, so CT/WT/IDF1 can be computed.

### Gaps
- No found paper reports an overhead-drone or tripod-video ground-truth protocol specifically for person following outdoors.
- No found paper reports RTK-GPS accuracy validation in a person-following context.

## 3. Standard scenario sets, datasets and outdoor agricultural HRI studies

### Takeaway
Scenario taxonomies converge on four kinds of target motion and four kinds of disturbance:
- Target motion: straight, turns or U-turns, stop-and-go or back-and-forth, figure-eight or curved.
- Disturbances: occlusion by a crosser, parallel walkers, look-alike distractors, and short disappearance followed by reappearance.

Islam et al. (IJRR 2019) is the reference taxonomy survey. Follow-Bench gives the most complete scenario grid. The closest agricultural analogue is the 2026 orchard-transport follower.

### Cited Findings
- Islam, Hong & Sattar, "Person-following by autonomous robots: A categorical overview", IJRR 38(14):1581–1618, 2019. It categorises ground, underwater and aerial followers by perception, planning, control and interaction, and compares methods qualitatively (no benchmark numbers). — [arXiv:1803.08202](https://arxiv.org/abs/1803.08202v4); [UMN record](https://experts.umn.edu/en/publications/person-following-by-autonomous-robots-a-categorical-overview/)
- Eirale, Martini & Chiaberge extend Islam et al.'s survey to robot guiding. — [POLITO IRIS](https://iris.polito.it/retrieve/handle/11583/2998224/797020)
- Follow-Bench scenarios (16 types):
  - Target trajectories: two-triangle, two-square, U-turn, figure-eight, L-turns at 30/45/60°, and back-and-forth.
  - Crowds of 5–30 pedestrians: circular, random, parallel crossing and perpendicular crossing.
  - Layouts: corridor, doorway, intersection and cluttered space.
  - Variants: back- versus side-following at 1.0, 1.5, 2.0 and 2.5 m.

  — [Follow-Bench](https://arxiv.org/html/2509.10796)
- Ghimire et al.'s distractor protocol: no distractor; one crossing distractor; two crossing distractors; two distractors walking in parallel. 2 subjects × 6 trackers × 3 trials. — [arXiv:2205.10553](https://arxiv.org/html/2205.10553v1)
- Agricultural follower protocol (vineyard in Kunshan, China):
  - Participants: one target and six distractors, some in similar clothing.
  - Walking speeds: about 0.6, 1.0 and 1.5 m/s, with the person at most 6 m from the robot.
  - Interference: occlusion, target switching, short disappearance and reappearance, and pose changes, under illumination changes between tree rows and open areas.
  - Trial counts: 3 localisation trials; 9 × 20 = 180 static ReID trials; 5 dynamic scenarios; and a 25 min long-term run.
  - Results: correct-tracking rate above 94% at all speeds, best 98.5%; ReID success 92.8% static and 93.3% at critical moments.
  - Statistics: the authors used a Wilcoxon signed-rank test against DIMP, SORT and DeepSORT baselines.
  - Limitations they state: one site, seven people, and no adverse weather or night tests.

  — [Shen et al., MAKE 2026](https://www.mdpi.com/2504-4990/8/2/39)
- JRDB covers 2D-camera plus LiDAR people detection and tracking from a social robot. It is the nearest public benchmark to a camera+LiDAR people tracker, but uses 3D LiDAR on a campus. — [JRDB](https://arxiv.org/pdf/1910.11792)
- CrowdBot dataset: an outdoor crowd dataset classified by crowd type and density. — [CrowdBot dataset](https://motion-planning-workshop.kavrakilab.org/papers/crowdbot-dataset.pdf)
- Camera-only outdoor following on Boston Dynamics Spot (MDPI Robotics 2026): outdoor tests showed frequent invalid or unstable depth readings, so the final controller used bounding-box monocular ranging. (Search snippet; full text timed out.) — [Robotics 15(11):214](https://doi.org/10.3390/robotics15110214)

### Inferences
- E5 lines up with standard distractor categories (crossing, parallel, look-alike), and E6 lines up with Follow-Bench's trajectory categories (straight, L/U-turn, stop-and-go). Naming the scenarios with these published labels makes comparison easier.
- Shen et al. is the strongest direct comparison: an agricultural follower with similar-clothing distractors and a per-frame CT/WT/CL/WL scheme. Adopting the same four-state scheme would allow a side-by-side table.
- JRDB uses 3D LiDAR, so the 2D-LiDAR pipeline cannot be benchmarked on it directly. The camera branch could be checked on JRDB 2D boxes, but this is optional.

### Gaps
- I did not retrieve the SocNavBench (Biswas et al. 2022) or Arena-Rosnav metric lists in this session.
- I found no published agricultural HRI study measuring workers' perceived comfort with a follower.

## 4. Sim-to-real reporting, repeats or seeds, confidence intervals, and ablations

### Takeaway
Best current practice:
- Many randomised seeded simulation episodes per scenario (Follow-Bench uses 100).
- A smaller set of real trials (10 per scenario in Follow-Bench).
- Success rates reported with Wilson 95% CIs.
- Paired tests (McNemar with Holm correction for binary outcomes; Wilcoxon signed-rank for paired continuous ones).
- Ablations, often done in simulation.

Present the twin and the real robot in the same table with the same metric definitions, and do not pool them.

### Cited Findings
- Follow-Bench runs 100 independent trials per scenario with distinct random seeds, randomised pedestrian and obstacle placement, a 0.1 s timestep, and a maximum of 2 × N_min steps. Its real-world validation is 3 scenarios × 10 trials with 3 participants on a Scout-mini (ZED2 + MID-360). — [Follow-Bench](https://arxiv.org/html/2509.10796)
- Follow-Bench reports Wilson 95% CIs on success rate, about ±10 points at n = 100. It uses McNemar tests with Holm correction to compare planners and found no significant differences between MPC variants (adjusted p = 1.000) despite 44–52% SR differences. — [Follow-Bench](https://arxiv.org/html/2509.10796)
- Shen et al. use a Wilcoxon signed-rank test to show CT+CL improvement over tracker baselines. — [MAKE 2026](https://www.mdpi.com/2504-4990/8/2/39)
- Francis et al. recommend ablations to show the contribution of each component, noting these are often run in simulation. Their real-world guidelines are R1 (preserve safety: monitors and safety layers), R2 (respect participants: consent, IRB) and R3 (clear scientific objectives). — [Francis et al. 2023/2025](https://arxiv.org/abs/2306.16740)
- Simulation papers note that the user-preference or comfort measures they cite are not validated by the benchmark. Follow-Bench says its real-world feedback was qualitative only. — [Follow-Bench](https://arxiv.org/html/2509.10796)

### Inferences
- **Twin (22 scenarios × 5 seeds = 110 episodes).** Five seeds per scenario is thin next to Follow-Bench's 100. Per scenario, a 5/5 pass gives a Wilson 95% lower bound of only about 57%. Report the aggregate over 110 episodes (e.g. 107/110 = 97.3%, Wilson 95% CI about 92.3–99.1%). Per-scenario results should be treated as smoke tests unless more seeds are added.
- **Zero-event results.** Use the "rule of three": 0 events in n trials gives a 95% upper bound of about 3/n. For E6 replay at 0/420, the 95% upper bound on the failure rate is about 0.7%. State it this way instead of "never fails".
- **Real-robot trials.** Aim for at least 10 per condition, following Follow-Bench. For paired comparisons on the same runs (e.g. fusion versus no fusion via bag replay), use McNemar for binary success and Wilcoxon for distance error. Correct for multiple comparisons with Holm.
- **Ablations for this system:**
  - Camera-only versus LiDAR-only versus fusion.
  - Colour feature on versus off.
  - Bayesian identity confidence versus nearest-track gating.
  - Re-acquisition logic on versus off.

  Offline bag replay makes these paired and cheap, which is a strong methodological point to highlight.
- **Sim-to-real table.** Use rows for metrics and columns for twin, replay and real, with the n for each. Add a "sim-to-real gap" column showing the difference and whether CIs overlap.

### Gaps
- I did not retrieve Francis et al.'s specific statistical guidance (sections VI-E, VIII) because the fetch was truncated.
- I found no person-following paper that formally quantifies a sim-to-real gap metric.

## 5. Typical reported numbers for comparison

### Takeaway
Comparable published numbers:
- Correct-tracking or identity rates of about 93–98.5% in agricultural field tests.
- Localisation error of about 0.07 m mean (P95 0.17 m) with a LiDAR reference.
- Following distance error of about 0.5 m without distractors and 0.6 to above 1.2 m with distractors (indoor, mocap).
- Simulation success rates of 44–52% in dense crowds; real-world collision-free rates that are often high but rarely reported with CIs.
- Perception rates of at least 20 FPS (or at most 50 ms) treated as adequate.

### Cited Findings
- Orchard follower (2026): correct tracking above 94% at all speeds, best 98.5%; localisation error mean 0.071 m, SD 0.051 m, P95 0.172 m, max 0.217 m; ReID success 92.8–93.3%; obstacle perception 100% at about 20 ms per frame. — [Shen et al.](https://www.mdpi.com/2504-4990/8/2/39)
- Indoor distractor study (2022): DE about 0.5 m with no distractor; about 0.6 m (proposed) versus above 1.2 m (state of the art) with distractors; FS about 0.6 versus about 0.2. — [Ghimire et al.](https://arxiv.org/html/2205.10553v1)
- Follow-Bench simulation SR is 44–52% in crowded settings, and side-following SR can fall below 30%. — [Follow-Bench](https://arxiv.org/html/2509.10796)
- UWB+vision person localisation reaches 0.14 m average error at 0.21 m/s walking speed, with 66.67% lower angular error than UWB alone. (Search snippet.) — [JINT 2023](https://link.springer.com/content/pdf/10.1007/s10846-023-02037-4.pdf)
- ToF-sensor + monocular fusion follower: the minimum LiDAR tracking distance was 0.3124 m. (Search snippet; venue not confirmed.) — [ResearchGate](https://www.researchgate.net/publication/377955082_Fusion_of_Time-of-Flight_Based_Sensors_with_Monocular_Cameras_for_a_Robotic_Person_Follower)
- Orchard path-tracking reference values, which are not person following but are useful for setting accuracy expectations on farms: sprayer RMSE 7–9 cm, max below 30 cm. — [PMC8747573](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8747573/)

### Inferences
- The twin's 97–98% episode success and 0-contact results are in the same range as Shen et al.'s 94–98.5% correct tracking. They are not directly comparable, though: those are per-frame field rates and the twin's are per-episode simulation rates. Report both per-frame and per-run rates on the real robot to allow a fair comparison.
- For a 2D LiDAR follower, a following-distance RMSE of 0.1–0.3 m about the set distance would be competitive. This is an inference from the localisation numbers above, not a published benchmark.
- A defensible headline should include n, CI, scenario mix and ground-truth method. Most papers omit CIs, so including Wilson CIs would put this thesis above typical practice.

### Gaps
- The Koide & Miura RAS 2016/2020 identification accuracy figures could not be fetched (server refused). They are commonly cited baselines for colour/height/gait identification among similar-looking people.
- I found no survey that aggregates typical master's-thesis numbers. The values above come from individual papers.
