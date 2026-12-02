# Embedded inference speed-up for person detection on a CPU-only UP Board (failure mode 7: slow CPU inference)

Baseline system: YOLOv8n exported to OpenVINO on an UP Board (Atom/Celeron x86). It runs at about 5.8 detections/s, with a median capture-to-detection latency of about 150–184 ms after the image queue was cut to depth 1. Stack: ROS 2 Humble, Logitech C922.

Research date: 2026-12-02. Notes give the year and hardware for each benchmark. Very little published benchmark data exists for Atom/Celeron-class chips, so many numbers below come from faster Intel parts. Treat them as relative guidance, not predictions.

---

## Q1. OpenVINO-level options: INT8 (NNCF) PTQ, FP16, iGPU plugin on UP Boards, async/throughput mode, OpenVINO version

### Takeaway
INT8 post-training quantization (NNCF, via Ultralytics `quantize=8`) is the cheapest software win on an Intel CPU. Ultralytics' 2026 Core Ultra numbers show about a 1.4x speed-up over OpenVINO FP32 for a nano model, at a cost of about 0.1–0.5 mAP points. FP16 does almost nothing on CPU. Whether the iGPU is usable depends on the board. The original UP Board (Atom x5-Z8350, Gen8 HD 400) is effectively unsupported by the OpenVINO GPU plugin. Gen9 parts (UP Squared, Apollo Lake HD 500/505) only work with Intel's frozen "legacy1" OpenCL runtime. Newer UP boards with Gen12 graphics are the only ones with mainline iGPU support. For a follower robot, use the LATENCY hint with one infer request, not throughput mode.

### Cited Findings
**INT8 / FP16 on CPU**
- The Ultralytics OpenVINO integration page (2026; Ultralytics 8.4.x, OpenVINO 2026.x, NNCF 3.4.0) has a YOLO26n benchmark on an **Intel Core Ultra X7 358H CPU** (COCO128). Results per image: PyTorch 29.28 ms, mAP50-95 0.4765. OpenVINO FP32 14.35 ms, 0.4734. OpenVINO FP16 14.23 ms, 0.4771. OpenVINO INT8 9.99 ms, 0.4720. So INT8 is about 1.44x faster than OpenVINO FP32 and FP16 is about 1.0x. — [Ultralytics OpenVINO integration](https://docs.ultralytics.com/integrations/openvino/)
- On a server CPU (**AMD EPYC 9655**, COCO val2017), the same page reports YOLO26n at FP32 3.41 ms / 40.9 mAP, FP16 3.33 ms / 40.9, and INT8 3.35 ms / 40.3. INT8 gave no speed-up on that AMD part and cost 0.6 mAP. INT8 benefit therefore depends on the hardware (it relies on Intel VNNI/AMX-type instructions). — [Ultralytics OpenVINO integration](https://docs.ultralytics.com/integrations/openvino/)
- Export flags in current Ultralytics: `half`/`int8` are deprecated in favour of `quantize=16` / `quantize=8`. INT8 calibration uses the `val` split of `data`. The default (`coco8.yaml`) is "too small for deployment calibration", and the export warns when fewer than 300 calibration images are used. The benchmark INT8 models were calibrated on 591 COCO train images. — [Ultralytics OpenVINO integration](https://docs.ultralytics.com/integrations/openvino/)
- Ultralytics' latency-vs-throughput guide says INT8 OpenVINO models ran "2.9 to 6.0 times faster than PyTorch on Intel Core Ultra CPUs" and calls the YOLO26n INT8 mAP drop (0.4765 to 0.4720) "a small loss of accuracy". — [Ultralytics OpenVINO latency vs throughput guide](https://docs.ultralytics.com/guides/optimizing-openvino-latency-vs-throughput-modes)
- A web-search summary attributed to Ultralytics said "On n, INT8 is rarely worth the accuracy" and quoted about 1.2x for n vs 2.9x for m. **This could not be verified**: fetching the guide did not find that sentence, and its INT8 example contradicts it. Treat it as unconfirmed. — [Ultralytics OpenVINO latency vs throughput guide](https://docs.ultralytics.com/guides/optimizing-openvino-latency-vs-throughput-modes)
- The official OpenVINO YOLOv8 notebook uses NNCF accuracy-control quantization, which keeps the most sensitive ops in FP32. The default max accuracy drop is 0.01 (absolute). In the logged yolov8n-seg example, the metric fell from about 0.366 to about 0.342. — [OpenVINO notebook: YOLOv8 quantization with accuracy control (2024)](https://docs.openvino.ai/2024/notebooks/yolov8-quantization-with-accuracy-control-with-output.html)
- A community repo (hardware not stated) reports yolov8n at about 107 FPS with OpenVINO FP32 and about 258 FPS quantized (about 2.4x). This is anecdotal, with no accuracy reported. — [CengizhanYurdakul/YOLOv8-Openvino](https://github.com/CengizhanYurdakul/YOLOv8-Openvino)
- A LattePanda Mu (**Intel N100**, 4 E-cores, Gen12 iGPU) table lists YOLOv8n detection at 7–9 FPS on CPU with OpenVINO, against 4–7 FPS with plain Ultralytics/PyTorch on the same CPU (about 2024–2025). — [DigiKey / DFRobot: YOLOv8 on LattePanda Mu N100](https://www.digikey.com/en/maker/projects/run-yolov8-on-lattepanda-mu-intel-n100-processor-with-openvino/e8bac6c250be401cb5bdfdf3ad1e1056)

**iGPU (OpenVINO GPU plugin) on UP Board models**
- The original **UP Board** (Atom x5-Z8350) has "Intel Gen 8 HD 400 with 12 Execution Units up to 500MHz", and the UP site shows a phase-out notice for it. — [UP Board specifications](https://up-board.org/up/specifications/)
- Intel forum: for the x5-Z8350, Intel staff said the CPU "is not supported by the OpenCL runtime included in Intel OpenVINO Toolkit". Other replies say HD 400 is "probably not going to work" and that HD 5xx or newer is needed. — [Intel community: GPU acceleration on HD 400](https://community.intel.com/t5/Intel-Distribution-of-OpenVINO/Can-I-use-gpu-acceleration-on-the-HD-400-Graphics-on-the-Intel/m-p/1179366)
- The **UP Squared** uses "Intel Gen 9 HD with 12 (Celeron)/18 (Pentium) Execution Units". The Pentium N4200 / Atom x7-E3950 versions have HD Graphics 505. — [UP Squared Pro](https://up-board.org/up-squared-pro/), [UP Squared datasheet](https://up-board.org/wp-content/uploads/2021/06/UP-Squared-Datasheet-v2.pdf)
- The evidence for Apollo Lake conflicts. In about 2019–20 Intel said N4200/N3350/N3450 "won't be able to run with -d GPU". A later user on an **E3950** with a newer OpenVINO reported "no issues on GPU device" in an SSD FP16 benchmark. — [Intel community: E3950 GPU inference](https://community.intel.com/t5/Intel-Distribution-of-OpenVINO/How-to-run-openvino-GPU-inference-on-E3950/m-p/1167358), [Intel community: can't run with GPU](https://community.intel.com/t5/Intel-Distribution-of-OpenVINO/Can-t-run-object-detection-sample-with-GPU/m-p/1143779)
- Since intel/compute-runtime 24.35.30872.22, mainline packages cover only **Gen12+**. "Support for Gen8, Gen9 and Gen11 devices will be delivered via packages with _legacy1_ suffix", with critical fixes only from the 24.35 branch. Version 24.39 disables pre-Tiger Lake compute by default. — [Debian copy of LEGACY_PLATFORMS.md](https://sources.debian.org/src/intel-compute-runtime/25.44.36015.8-1/LEGACY_PLATFORMS.md), [Phoronix 24.39](https://phoronix.com/news/Intel-CR-24.39.31294.12), [Arch issue](https://gitlab.archlinux.org/archlinux/packaging/packages/intel-compute-runtime/-/issues/3)
- On an UP 7000 board, a user found the iGPU was only detected by OpenVINO when a monitor was connected. Headless robots may need extra configuration. — [Intel community: iGPU only with monitor](https://community.intel.com/t5/Intel-Distribution-of-OpenVINO/openvino-detecting-igpu-only-when-connected-to-the-montior/m-p/1566588)
- On an **N100** (Gen12 iGPU), YOLO11n detection ran at 21 FPS on the iGPU, described as roughly 2–3x faster than CPU (DFRobot, Aug 2025; OpenVINO version not stated). — [DigiKey: YOLO11 7x with OpenVINO on LattePanda Mu](https://www.digikey.com/en/maker/tutorials/2025/yolo11-speed-boosted-by-7x-with-openvino-on-lattepanda-mu)
- On Core Ultra, Ultralytics reports iGPU FP32 models running "3.6 to 29.1 times faster than PyTorch on the CPU". — [Ultralytics OpenVINO latency vs throughput guide](https://docs.ultralytics.com/guides/optimizing-openvino-latency-vs-throughput-modes)

**Async / performance hints**
- The THROUGHPUT and LATENCY hints "only improve performance in an asynchronous inference pipeline". THROUGHPUT chooses the stream count. `ov::num_streams` limits parallel infer requests. THROUGHPUT takes longer to load and uses much more memory than LATENCY. The docs recommend `benchmark_app -hint latency` for testing. — [OpenVINO 2026 high-level performance hints](https://docs.openvino.ai/2026/openvino-workflow/running-inference/optimize-inference/high-level-performance-hints.html)
- OpenVINO Model Server docs say NUM_STREAMS and PERFORMANCE_HINT should not be used together. — [OVMS performance tuning](https://docs.openvino.ai/2025/model-server/ovms_docs_performance_tuning.html)
- Ultralytics: for latency, keep to one request per device because "Additional concurrency often leads to increased latency". Use the LATENCY hint and model caching. For throughput, use the async API with callbacks and multiple requests. — [Ultralytics OpenVINO latency vs throughput guide](https://docs.ultralytics.com/guides/optimizing-openvino-latency-vs-throughput-modes)

### Inferences
- **Expected gain on the UP Board CPU from INT8**: roughly 1.2–1.5x lower inference time (5.8 det/s to about 7–8.5 det/s), and maybe more if the CPU spends most of its time in convolutions. Older Atoms (Cherry Trail, Apollo Lake, Gemini Lake) lack AVX2/VNNI. On them INT8 still uses SSE4.2-era integer paths, so the gain could be smaller than on Core Ultra, or none at all. Measure it with `benchmark_app -m model.xml -d CPU -hint latency` for FP32 and INT8 before changing the ROS node. Effort: low (one export command plus about 300 calibration images, ideally farm images with people). Accuracy cost: expect about 0.5–2 mAP points on COCO. Check person recall on your own data.
- **FP16 on CPU**: no benefit. OpenVINO's CPU plugin runs FP16 IR in FP32 or BF16 internally. FP16 only helps on the iGPU.
- **iGPU**: if the board is the original UP (x5-Z8350, HD 400 Gen8), do not plan on the GPU plugin. If it is an UP Squared (Gen9), pin `intel-opencl-icd-legacy1` (24.35.x) and an OpenVINO release that still runs on it. Verify with `clinfo` and `ov.Core().available_devices` before investing effort. Gen12 UP boards (Intel N-series / Elkhart / Tiger Lake class) are the only ones with mainline iGPU support. On an N100-class iGPU, 15–25 FPS for a nano YOLO is realistic.
- **Async for latency**: one LATENCY-hint request is right for following. The one useful async pattern is pipelining. While request k runs, the node grabs and preprocesses frame k+1, then submits as soon as k returns. This hides capture and preprocessing time (often 10–30 ms on Atom) without raising inference latency. Two requests in THROUGHPUT mode raise detections/s but also per-frame latency, which is worse for control.
- **OpenVINO version**: newer releases (2024–2026) improved CPU kernels and NNCF. On old Atoms the bigger risk is iGPU driver compatibility (above) plus Ubuntu 22.04/Humble packaging. Install OpenVINO from pip in the ROS Python environment, or from the apt repository matching Ubuntu 22.04.

### Gaps
- No published YOLOv8n FP32 vs INT8 latency on an Atom x5-Z8350, x7-E3950, or Celeron N3350/J4125. The official OpenVINO YOLOv8 notebook has a benchmark_app FP32/INT8 comparison, but the docs page was too large to extract the numbers (fetch only reached the navigation).
- The exact UP Board model in this project was not confirmed. The iGPU answer depends on it.
- No verified statement on whether the OpenVINO 2025/2026 GPU plugin still officially supports Gen9 with the legacy1 runtime.

---

## Q2. Input resolution, class pruning, and smaller/alternative models (YOLOv8n vs YOLO11n vs YOLOv5n vs NanoDet vs SSD-MobileNet / OMZ person detectors)

### Takeaway
Compute scales roughly with input area. Going from 640 to 416 cuts FLOPs to about 42%, and 640 to 320 cuts them to about 25%. This is the largest single CPU lever. The cost is lower recall on small, far-away people, which matters less for a follower whose target is usually 2–5 m away. YOLO11n has fewer FLOPs than YOLOv8n (6.5 B vs about 8.7 B) with higher COCO mAP (39.5 vs 37.3). Intel's person-detection-retail-0013 is about 2.3 GFLOPs at 544x320, roughly a quarter of YOLOv8n@640, and is purpose-built for upright pedestrians. Pruning to the person class barely changes backbone compute.

### Cited Findings
- YOLO11n at 640: mAP50-95 39.5, CPU ONNX 56.1 ± 0.8 ms (CPU not named), 2.6 M params, 6.5 B FLOPs. — [Ultralytics YOLO11 docs](https://docs.ultralytics.com/models/yolo11/)
- YOLOv8n reference figures from the same Ultralytics model-table family: 640 px, mAP50-95 37.3, CPU ONNX about 80.4 ms, 3.2 M params, 8.7 B FLOPs. (These are the well-known Ultralytics table values. The page was not re-fetched in this session, so verify them.) — [Ultralytics YOLOv8 docs](https://docs.ultralytics.com/models/yolov8/)
- YOLO11 beat YOLOv8 on both the N100 CPU and the N100 iGPU for detection, segmentation and pose. YOLO11n on the iGPU was about 5–7x faster than YOLOv8 on the CPU (DFRobot, 2025). — [DigiKey: YOLO11 on LattePanda Mu](https://www.digikey.com/en/maker/tutorials/2025/yolo11-speed-boosted-by-7x-with-openvino-on-lattepanda-mu)
- **person-detection-retail-0013** (Intel OMZ): input 1x3x320x544 BGR, **2.3 GFLOPs**, **0.723 M params**, AP 88.62% (Intel's internal person dataset, not COCO). Source framework Caffe. Covers people "Standing upright, parallel to image plane" with occlusion under 50%. Minimum pedestrian height is 100 px on 1080p. — [OpenVINO OMZ person-detection-retail-0013](https://docs.openvino.ai/2023.3/omz_models_model_person_detection_retail_0013.html)
- A 2024 OpenBenchmarking result shows about 55 FPS for an OpenVINO "Person Detection FP16" CPU test (person-detection-0303 per the arguments, CPU unclear). It is not directly comparable. — [OpenBenchmarking OpenVINO 2024](https://openbenchmarking.org/result/2403078-PTS-OPENVINO47&gru&sor&rro)
- Coral/Pi data shows how strongly resolution drives latency for YOLOv8n. On a Pi 5 the INT8 model took about 380 ms at 640 px, about 68 ms at 320 px and about 28 ms at 224 px, close to the area-proportional reduction. — [StefansAI Yolov8_Rpi5_CoralUSB](https://github.com/StefansAI/Yolov8_Rpi5_CoralUSB)

### Inferences
- **Resolution (effort: trivial; `imgsz=416` or `320` at export, or a static reshape in OpenVINO)**. The C922 gives 4:3/16:9 frames, so exporting a rectangular input (e.g. 320x256 or 416x256 for 16:9 after letterboxing) avoids wasting compute on padding. Expected inference speed-up on CPU: about 1.8–2.2x at 416 and about 3–3.5x at 320, since fixed overheads such as NMS and preprocessing don't shrink. COCO mAP drops several points, mostly on small objects. Validate person recall at the follow distance and the maximum re-acquire distance.
- **Class pruning**: YOLOv8's head cost from 80 classes is small next to the backbone and neck. Retraining with `nc=1` (person) mainly cuts postprocessing/NMS time and can improve person precision. Expect only a small FLOPs gain. Larger gains come from fine-tuning on farm imagery (accuracy, not speed).
- **Model swaps**, ranked by expected CPU speed: person-detection-retail-0013 (about 2.3 GFLOPs, OpenVINO-native IR, no conversion) is fastest. Next are YOLO11n@320 (about 1.6 GFLOPs scaled) and YOLOv8n@320 (about 2.2 GFLOPs). Then YOLO11n@640 (6.5) and YOLOv8n@640 (8.7). retail-0013 is trained for upright, frontal-plane pedestrians in retail settings. Crouching farm workers, people among crops, and strong backlight may hurt it, so A/B-test it on farm footage. pedestrian-detection-adas-0002 (an automotive-view SSD) is another OMZ candidate. Its specs were not retrieved here.
- NanoDet-Plus-m, SSD-MobileNetV2, and YOLOv5n are other options. None was benchmarked on Intel CPUs in the sources found, so no claim is made.

### Gaps
- No same-hardware Intel CPU benchmark comparing YOLOv8n, YOLO11n, YOLOv5n, NanoDet, SSD-MobileNet and retail-0013 was found.
- pedestrian-detection-adas-0002 specs were not retrieved.
- No published person-only mAP figures for YOLOv8n at 320/416.

---

## Q3. Pipeline techniques: detect every N frames plus a tracker, ROI cropping, MJPEG at low resolution, zero-copy / intra-process / composable nodes, QoS depth 1 best-effort

### Takeaway
Running the detector every N frames with a cheap tracker in between is standard practice and raises the control-rate output close to camera rate. The detector's own latency stays the same. For ROS 2, composing the camera and detector in one process with intra-process `unique_ptr` publishing removes serialization copies. A 2019 study measured a 33% cut in median camera-pipeline processing time (28.7 to 20.7 ms) from this.

### Cited Findings
- Detect-every-N pattern: "object detection is run on every nth frame while the tracking algorithm is employed in the n-1 frames in between". Running detection on every frame is called "computationally limiting". — [PyImageSearch: OpenCV object tracking (2018)](https://pyimagesearch.com/2018/07/30/opencv-object-tracking/)
- KCF is faster than BOOSTING/MIL. CSRT is more accurate than KCF but slower. MOSSE is fastest. The original KCF paper reports about 172 FPS (HOG KCF, desktop CPU, 2014). — [PyImageSearch](https://pyimagesearch.com/2018/07/30/opencv-object-tracking/), [Henriques et al., KCF](https://arxiv.org/pdf/1404.7584)
- A Jetson user reported CSRT on CPU at about 20 FPS. — [NVIDIA forum](https://forums.developer.nvidia.com/t/potential-performance-and-fps-capabilities/194809)
- KCF/MIL-type trackers do not handle full occlusion well, so re-detection is required. — [LearnOpenCV object tracking](https://learnopencv.com/object-tracking-using-opencv-cpp-python/)
- ROS 2 intra-process: zero-copy needs publishing and subscribing with `std::unique_ptr`. `const &` and `shared_ptr` subscriptions do not give zero-copy. Nodes opt in with `use_intra_process_comms(true)` in NodeOptions. — [ROS 2 Intra-Process Communication demo](https://docs.ros.org/en/jazzy/Tutorials/Demos/Intra-Process-Communication.html)
- In a 2019 RoboCup study, IPC in a composed executable cut median camera-image processing time by 33%, from 28.7 to 20.7 ms, over 10,000 images. — [ROS 2 for RoboCup (arXiv 1907.00282)](https://arxiv.org/pdf/1907.00282)
- A 2023 paper on ROS 2 node composition evaluated Humble and notes tooling (Autoware_Perf on ros2_tracing) for end-to-end, intra-node and inter-node latency. — [Impact of ROS 2 Node Composition (arXiv 2305.09933)](https://ar5iv.arxiv.org/html/2305.09933)

### Inferences
- **Detect every N plus tracker (effort: medium)**. With a 150–170 ms detector, run inference asynchronously (Q1). Meanwhile, update a MOSSE/KCF tracker or Lucas-Kanade optical flow on the target box at camera rate (15–30 Hz) and publish that box to the controller. Re-seed the tracker on every detection. Expected result: target-state rate rises from about 6 Hz to camera rate, with per-frame tracker cost of a few ms at 320x240 crops on Atom (an estimate, not measured). Safety note: tracker drift during occlusion must trigger a stop or re-detect. Gate tracker confidence (PSR / flow residual) and cap the frames without detection.
- **ROI cropping (effort: medium)**. Run the detector on a crop around the predicted target (e.g. 1.5–2x the box), resized to 320. This gives more pixels on target at low compute. Fall back to the full frame every K frames or on loss. This conflicts with safety checks that need full-frame awareness of other people, so keep a periodic full-frame pass.
- **Camera settings (effort: trivial)**. Run the C922 in MJPEG at 640x480 (or 424x240), not 1080p, so decode and resize cost on the Atom stays small. YUYV at high resolution is limited by USB 2.0 bandwidth. Set fixed exposure if lighting allows, to avoid frame-rate drops in low light (auto-exposure can halve the fps). These are general UVC behaviours, not sourced here.
- **ROS 2 plumbing (effort: low–medium)**. Use a component container (`rclcpp_components`) for camera plus detector, or put capture and inference in one Python node. rclpy has no intra-process zero-copy, so a Python detector node gains most by reading the camera directly with cv2/V4L2, not through a ROS image topic. Use sensor-data QoS (best-effort, KEEP_LAST depth 1) on image topics, and a single-threaded callback that always processes the newest frame.

### Gaps
- No published benchmark of detect-every-N plus KCF/MOSSE on an Atom-class CPU, and no recommended N for person following.
- No Humble-specific measurement of composable-node latency gains for image pipelines on low-end x86.

---

## Q4. Hardware accelerator upgrade path: NCS2, Hailo-8L, Coral USB, Jetson Orin Nano

### Takeaway
NCS2 is discontinued. Only OpenVINO 2022.3 LTS supports it, so it is a dead end for a 2026 build. Coral USB only helps YOLOv8n at small inputs (about 27–33 ms at 320 px) and gives no gain at 640. Hailo-8L (about $70 AI HAT+, but it needs PCIe M.2, not USB, on an x86 board) and Jetson Orin Nano Super (about 225 FPS YOLOv8n TensorRT FP16, unofficial) are the two credible upgrades. Both are well over 10x faster than the current 5.8 det/s.

### Cited Findings
- **NCS2**: Intel says OpenVINO supports the NCS2 "until version 2022.3", after which support stays on the 2022.3.x LTS line. Last order date was 28 Feb 2022, last shipment 30 Jun 2022, technical support ended 30 Jun 2023, and warranty ended 30 Jun 2024. — [Intel support article 000093181](https://www.intel.com/content/www/us/en/support/articles/000093181.html), [Intel NCS discontinuation FAQ](https://intel.com/content/www/us/en/support/articles/000033258.html)
- **Coral Edge TPU (USB)**, Ultralytics guide: YOLOv8n Edge TPU inference is 32.2 ms at 320 px and 73.5 ms at 512 px (26.7 / 60.7 ms in max-frequency mode), excluding pre and post processing. — [Ultralytics Coral Edge TPU on Raspberry Pi](https://docs.ultralytics.com/guides/coral-edge-tpu-on-raspberry-pi)
- On a Pi 5 with a USB Coral, YOLOv8n INT8 at 640 px took about 383 ms on the TPU vs about 380 ms on CPU (no gain), about 68 ms at 320 and about 28 ms at 224. The model file must be named `_edgetpu.tflite`. — [StefansAI/Yolov8_Rpi5_CoralUSB](https://github.com/StefansAI/Yolov8_Rpi5_CoralUSB)
- **Hailo-8L** on Pi 5: YOLOv8n raw throughput 121.4 FPS (batch 8) in a community report, and 136.7 FPS at batch 8, 640x640 per Seeed. Hailo staff say Model Zoo numbers are raw chip throughput, not application FPS. — [Hailo community](https://community.hailo.ai/t/raspberry-pi-5-with-hailo-8l-benchmark/746), [Seeed wiki](https://wiki.seeedstudio.com/benchmark_on_rpi5_and_cm4_running_yolov8s_with_rpi_ai_kit/), [Hailo community: YOLOv8n real performance](https://community.hailo.ai/t/yolov8n-real-performance-didnt-expected-from-hailo-model-zoo-documentation/18904)
- Hailo-8L AI HAT+ (13 TOPS) is listed at $70, and the earlier AI Kit is discontinued (Sixfab, 2026). End-to-end YOLOv8n at 1080p reaches about 30 FPS on Pi 5 plus Hailo-8L, limited by CPU preprocessing (2026 review, methodology unclear). — [Sixfab Pi 5 AI HAT benchmark](https://sixfab.com/?p=202764), [SpecPicks 2026 review](https://specpicks.com/reviews/hailo-8-vs-hailo-8l-vs-coral-tpu-pi-5-2026)
- **Jetson Orin Nano Super** (MAXN_SUPER), unofficial GitHub suite, YOLOv8n 640 batch 1: TensorRT FP16 about 4.43 ms (about 225 FPS), FP32 about 120 FPS, INT8 about 286 FPS, PyTorch FP32 about 48 FPS. — [hokwangchoi/jetson-orin-nano-benchmarks](https://github.com/hokwangchoi/jetson-orin-nano-benchmarks)
- Ultralytics (8.4.33) reports YOLO26n at 4.57 ms TensorRT FP16 on Orin Nano Super. An older non-Super Orin Nano project reports yolov8n FP16 at 60 FPS and INT8 at 63 FPS end-to-end. — [Ultralytics Jetson vs Pi blog](https://www.ultralytics.com/it/blog/jetson-vs-raspberry-pi-5), [Qengineering YoloV8-TensorRT](https://github.com/Qengineering/YoloV8-TensorRT-Jetson_Nano)

### Inferences
- For an UP Board (x86, USB 3.0, sometimes mPCIe/M.2 depending on model), the drop-in options are Coral USB (inference only, small-input YOLO, TFLite runtime, about $60 historically, price not sourced here) or a Hailo-8/8L M.2 module if the board has a suitable M.2 slot. Hailo publishes x86 drivers and HailoRT. Jetson Orin Nano Super (dev kit, $249 at the 2024 launch, price not sourced here) would replace the UP Board and support ROS 2 Humble natively via JetPack 6 / Isaac ROS. It is the most robust path if the board is ever replaced.
- Even with an accelerator, end-to-end latency is set by capture, USB transfer, preprocessing on the host, and the ROS hops. So the Q3 and Q5 measures still apply.

### Gaps
- Current street prices for Coral USB and Jetson Orin Nano Super were not verified in this session.
- No benchmark of Hailo-8L on an x86 Atom/Celeron host was found.

---

## Q5. Measuring latency properly (capture timestamp to /cmd_vel)

### Takeaway
Stamp each image at capture time (driver `header.stamp`, ideally the V4L2 buffer timestamp converted to ROS time). Carry that stamp through the detection and target messages into the controller. Log `now() - stamp` at each stage, including when `/cmd_vel` is published. ros2_tracing (and Autoware_Perf-style analysis built on it) can give end-to-end, intra-node and inter-node latency in Humble.

### Cited Findings
- Autoware_Perf builds on ros2_tracing to measure end-to-end, intra-node and inter-node latency in Humble-era systems. It does not account for intra- vs inter-process communication. — [Impact of ROS 2 Node Composition (arXiv 2305.09933)](https://ar5iv.arxiv.org/html/2305.09933)
- Stereolabs' ROS 2 topic benchmark tool (Humble-supported) measures topic latency and frequency to quantify composition/IPC gains. It needs a typed subscription for latency. — [ZED Topic Benchmark Tool](https://docs.stereolabs.com/docs/integrations/ros-2/topic-benchmark-tool)
- Verify zero-copy by printing message addresses on the publisher and subscriber sides. — [ROS 2 Intra-Process Communication demo](https://docs.ros.org/en/jazzy/Tutorials/Demos/Intra-Process-Communication.html)

### Inferences
- Recommended instrumentation: (1) camera stamp (t0); (2) detector start and end (t1, t2), giving queue wait t1−t0 and inference t2−t1; (3) target/tracker publish (t3); (4) `/cmd_vel` publish (t4), copying t0 into a stamped Twist (`geometry_msgs/TwistStamped`) or a diagnostics topic. Report median, p95 and max, not just the mean, because the safety question is the tail. Also log dropped/skipped frames. The USB camera's own exposure and transfer delay (often 30–60 ms for a UVC webcam) sits before t0 and is only visible with an external method, such as an LED or screen-timer filmed by the camera. This delay is a general known effect, not sourced here.
- Use `benchmark_app` (inference only) and the in-pipeline t2−t1 together. A big gap between them means preprocessing, copies, or thread contention, not model compute.

### Gaps
- No source found that gives the C922's intrinsic capture-to-buffer latency.
- No Humble-specific worked example of capture-to-/cmd_vel latency for a person follower.

---

## Summary table (for report writer)

| Technique | Fixes | Expected effect (evidence) | Accuracy cost | Effort | ROS 2 Humble integration |
|---|---|---|---|---|---|
| INT8 PTQ (NNCF, `quantize=8`) | Inference time | 1.44x vs OV FP32 on Core Ultra (2026). ~1x on EPYC. Unknown on Atom | −0.05 to −0.6 mAP (YOLO26n) | Low | Swap IR file |
| FP16 IR on CPU | — | ~1.0x | ~0 | Trivial | — |
| iGPU plugin | Offload | 2–3x vs CPU on N100 Gen12. Not viable on HD 400 (Gen8). Legacy driver needed on Gen9 | ~0 | Low–high (driver) | `device="GPU"` |
| LATENCY hint + 1 request + pipelined capture | Latency | Hides preprocessing. Throughput mode raises latency | 0 | Low | Async infer in node |
| imgsz 640→416/320 | Inference time | FLOPs to ~42% / ~25% | Small-object recall | Trivial | Re-export |
| YOLO11n instead of YOLOv8n | Inference time | 6.5 vs ~8.7 GFLOPs, +2.2 mAP | Better | Low | Re-export |
| person-detection-retail-0013 | Inference time | 2.3 GFLOPs @544x320 | Domain risk (upright, retail) | Low–medium | New decoder |
| Detect every N + tracker | Control rate | Output at camera rate. Detector latency unchanged | Drift risk | Medium | Tracker in detector node |
| Composable nodes + IPC | Copy overhead | −33% median processing (2019 study) | 0 | Medium (C++) | rclcpp_components |
| Coral USB | Accelerator | ~27–33 ms @320. No gain @640 | INT8 | Medium | TFLite node |
| Hailo-8L (M.2) | Accelerator | ~120–137 FPS raw YOLOv8n, ~$70 | INT8 | Medium–high | HailoRT node |
| Jetson Orin Nano Super | Platform swap | ~225 FPS YOLOv8n TRT FP16 (unofficial) | ~0 | High | Native JetPack / Isaac ROS |
| NCS2 | — | Discontinued. OpenVINO 2022.3 LTS only | — | — | Not recommended |
