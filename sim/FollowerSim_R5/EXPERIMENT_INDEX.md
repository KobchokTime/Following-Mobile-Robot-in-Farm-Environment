# FollowerSim R5 · ดัชนีไฟล์ทดลองในเครื่อง

[หน้าเปรียบเทียบ T ขณะเปิดเซิร์ฟเวอร์](http://127.0.0.1:8938/#live) · [อ่านวิธีใช้ R5](README.md) · [ที่มาของโค้ดและโมเดลใน R4](../FollowerSim_R4/provenance.txt)

[คู่มือดาวน์โหลดผลจาก GitHub Release](../FOLLOWERSIM.md) เลือกชุดตามชื่อโฟลเดอร์แล้วเปิด review.html ในเครื่องด้วย Chrome หรือ Edge ลิงก์รีเพลย์ในดัชนีใช้ได้หลังดาวน์โหลดเท่านั้น ส่วนลิงก์ localhost ใช้เฉพาะตอนเปิดเซิร์ฟเวอร์ชุดนั้นอยู่

โค้ด T อยู่ใน [planner_t.py](planner_t.py) และ [t_run.py](t_run.py) ส่วนแสดงผลใช้ [t.html](t.html), [t_live.js](t_live.js) และ [t_view.js](t_view.js) ตรวจผลด้วย [t_audit.py](t_audit.py) และ [t_paired.py](t_paired.py)

ดู [CAD R3](https://github.com/KobchokTime/Following-Mobile-Robot-in-Farm-Environment/tree/codex/research/cad-r3/hardware/cad) แยกจากซิมรุ่น R4 และ R5

## ผลล่าสุดและงานวิเคราะห์เส้นทาง

| งาน | โฟลเดอร์ | เปิดไฟล์ |
|---|---|---|
| R−I / S−C / T | [identityRICT100](identityRICT100/) | [รีเพลย์](identityRICT100/review.html) · [รายงาน](identityRICT100/README.md) · [CSV](identityRICT100/results.csv) · [ตรวจผล](identityRICT100/audit.json) |
| S Ablation · ผลทดสอบแบบจับคู่ 100 seed | [S_ablation100](S_ablation100/) | [รีเพลย์](S_ablation100/review.html) · [รายงาน](S_ablation100/README.md) · [CSV](S_ablation100/results.csv) · [ตรวจผล](S_ablation100/audit.json) |
| ผลจำลอง S เทียบ R และ R−I | [identityRIS100](identityRIS100/) | [รีเพลย์](identityRIS100/review.html) · [รายงาน](identityRIS100/README.md) · [CSV](identityRIS100/results.csv) · [ตรวจผล](identityRIS100/audit.json) |
| R Ablation · ผลทดลอง 100 seed | [R_ablation100](R_ablation100/) | [รีเพลย์](R_ablation100/review.html) · [รายงาน](R_ablation100/README.md) · [CSV](R_ablation100/results.csv) · [ตรวจผล](R_ablation100/audit.json) |
| H+P / Q / R | [identityHQR100](identityHQR100/) | [รีเพลย์](identityHQR100/review.html) · [รายงาน](identityHQR100/README.md) · [CSV](identityHQR100/results.csv) · [ตรวจผล](identityHQR100/audit.json) |
| H+P / P / Q | [identityHPQ100](identityHPQ100/) | [รีเพลย์](identityHPQ100/review.html) · [รายงาน](identityHPQ100/README.md) · [CSV](identityHPQ100/results.csv) · [ตรวจผล](identityHPQ100/audit.json) |
| Monte Carlo · H+P, N, O และ P | [identityPNOP100_final](identityPNOP100_final/) | [รีเพลย์](identityPNOP100_final/review.html) · [รายงาน](identityPNOP100_final/README.md) · [CSV](identityPNOP100_final/results.csv) · [ตรวจผล](identityPNOP100_final/audit.json) |
| ทำไมหุ่นหยุดค้างข้างต้นไม้ | [arc_diagnostics](arc_diagnostics/) | [รีเพลย์](arc_diagnostics/review.html) · [รายงาน](arc_diagnostics/README.md) · [ตรวจผล](arc_diagnostics/audit.json) |
| H+P / N / O | [identityPNO100](identityPNO100/) | [รีเพลย์](identityPNO100/review.html) · [รายงาน](identityPNO100/README.md) · [CSV](identityPNO100/results.csv) · [ตรวจผล](identityPNO100/audit.json) |
| ทดลองฟังก์ชัน A, G, C ครบ 8 แบบ | [N_pairs100_verified](N_pairs100_verified/) | [รีเพลย์](N_pairs100_verified/review.html) · [รายงาน](N_pairs100_verified/README.md) · [CSV](N_pairs100_verified/results.csv) · [ตรวจผล](N_pairs100_verified/audit.json) |
| แยกทดสอบฟังก์ชันของ N บนฐาน H+P | [N_ablation100](N_ablation100/) | [รีเพลย์](N_ablation100/review.html) · [รายงาน](N_ablation100/README.md) · [CSV](N_ablation100/results.csv) · [ตรวจผล](N_ablation100/audit.json) |
| H+P / M / N | [identityPMN100_matched](identityPMN100_matched/) | [รีเพลย์](identityPMN100_matched/review.html) · [รายงาน](identityPMN100_matched/README.md) · [CSV](identityPMN100_matched/results.csv) · [ตรวจผล](identityPMN100_matched/audit.json) |
| H / H + Path Memory / M | [identityHPM100](identityHPM100/) | [รีเพลย์](identityHPM100/review.html) · [รายงาน](identityHPM100/README.md) · [CSV](identityHPM100/results.csv) · [ตรวจผล](identityHPM100/audit.json) |

## ติดตามหลายคนและทดสอบการบัง

| งาน | โฟลเดอร์ | เปิดไฟล์ |
|---|---|---|
| แยกทดสอบฟังก์ชันของ L | [L_ablation100](L_ablation100/) | [รีเพลย์](L_ablation100/review.html) · [รายงาน](L_ablation100/README.md) · [CSV](L_ablation100/results.csv) · [ตรวจผล](L_ablation100/audit.json) |
| H / K / L | [identityHKL100](identityHKL100/) | [รีเพลย์](identityHKL100/review.html) · [รายงาน](identityHKL100/README.md) · [CSV](identityHKL100/results.csv) · [ตรวจผล](identityHKL100/audit.json) |
| H กับ K บน seed เดิม | [identityHK100_final](identityHK100_final/) | [รีเพลย์](identityHK100_final/review.html) · [รายงาน](identityHK100_final/README.md) · [CSV](identityHK100_final/results.csv) · [ตรวจผล](identityHK100_final/audit.json) |
| H / I / J | [identityHIJ100](identityHIJ100/) | [รีเพลย์](identityHIJ100/review.html) · [รายงาน](identityHIJ100/README.md) · [CSV](identityHIJ100/results.csv) · [ตรวจผล](identityHIJ100/audit.json) |
| H เทียบ I | [identityHI100](identityHI100/) | [รีเพลย์](identityHI100/review.html) · [รายงาน](identityHI100/README.md) · [CSV](identityHI100/results.csv) · [ตรวจผล](identityHI100/audit.json) |
| เปรียบเทียบ G กับ H | [identityGH100](identityGH100/) | [รีเพลย์](identityGH100/review.html) · [รายงาน](identityGH100/README.md) · [CSV](identityGH100/results.csv) · [ตรวจผล](identityGH100/audit.json) |
| Ablation Study ของ G | [G_ablation100](G_ablation100/) | [รีเพลย์](G_ablation100/review.html) · [รายงาน](G_ablation100/README.md) · [CSV](G_ablation100/results.csv) · [ตรวจผล](G_ablation100/audit.json) |
| E / F / G | [identityEFG100](identityEFG100/) | [รีเพลย์](identityEFG100/review.html) · [รายงาน](identityEFG100/README.md) · [CSV](identityEFG100/results.csv) · [ตรวจผล](identityEFG100/audit.json) |
| เปรียบเทียบ E กับ F | [identityEF100](identityEF100/) | [รีเพลย์](identityEF100/review.html) · [รายงาน](identityEF100/README.md) · [CSV](identityEF100/results.csv) · [ตรวจผล](identityEF100/audit.json) |
| ผล D เทียบ E วันที่ 19 ธันวาคม 2026 | [identityDE100](identityDE100/) | [รีเพลย์](identityDE100/review.html) · [รายงาน](identityDE100/README.md) · [CSV](identityDE100/results.csv) · [ตรวจผล](identityDE100/audit.json) |
| เทียบ C กับ D เมื่อเป้าหมายถูกบัง | [identityCD100](identityCD100/) | [รีเพลย์](identityCD100/review.html) · [รายงาน](identityCD100/README.md) · [CSV](identityCD100/results.csv) · [ตรวจผล](identityCD100/audit.json) |
| เปรียบเทียบ B กับ C เมื่อมีคนสองคน | [identityBC100](identityBC100/) | [รีเพลย์](identityBC100/review.html) · [รายงาน](identityBC100/README.md) · [CSV](identityBC100/results.csv) · [ตรวจผล](identityBC100/audit.json) |
| FollowerSim R5 รุ่น B เมื่อมีคนสองคน | [crowd100](crowd100/) | [รีเพลย์](crowd100/review.html) · [รายงาน](crowd100/README.md) · [CSV](crowd100/results.csv) · [ตรวจผล](crowd100/audit.json) |

## การควบคุมและพื้นขรุขระ

| งาน | โฟลเดอร์ | เปิดไฟล์ |
|---|---|---|
| A/B บน 1,000 seed ใหม่ | [holdout1000](holdout1000/) | [รีเพลย์](holdout1000/review.html) · [รายงาน](holdout1000/README.md) · [ตรวจผล](holdout1000/audit.json) |
| ผลแยกองค์ประกอบ 2 × 2 | [ablation100](ablation100/) | [รีเพลย์](ablation100/review.html) · [รายงาน](ablation100/README.md) · [ตรวจผล](ablation100/audit.json) |
| Steering เทียบกับ Recovery + Turn Speed | [recovery100](recovery100/) | [รีเพลย์](recovery100/review.html) · [รายงาน](recovery100/README.md) · [CSV](recovery100/results.csv) · [ตรวจผล](recovery100/audit.json) |
| Adaptive Steering + LiDAR yaw compensation | [steer100](steer100/) | [รีเพลย์](steer100/review.html) · [รายงาน](steer100/README.md) · [CSV](steer100/results.csv) · [ตรวจผล](steer100/audit.json) |
| ติดตามบนพื้นขรุขระ | [rough100](rough100/) | [รีเพลย์](rough100/review.html) · [CSV](rough100/results.csv) · [ตรวจผล](rough100/audit.json) |
| Adaptive Feedforward | [adaptive100](adaptive100/) | [รีเพลย์](adaptive100/review.html) · [CSV](adaptive100/results.csv) · [ตรวจผล](adaptive100/audit.json) |
| Monte Carlo 100 | [mc100](mc100/) | [รีเพลย์](mc100/review.html) · [CSV](mc100/results.csv) · [ตรวจผล](mc100/audit.json) |

## ชุดข้อมูลอื่นในโฟลเดอร์

รายการนี้แยกจากชุดรีเพลย์ด้านบน มีทั้งการรันระหว่างพัฒนาและการตรวจหน้าแสดงผล

- [ablation-port-check](ablation-port-check/summary.json)
- [holdout-ui-check](holdout-ui-check/summary.json)
- [identityHK100](identityHK100/summary.json)
- [identityPMN100](identityPMN100/summary.json)
- [identityPNOP100](identityPNOP100/summary.json)
- [N_pairs100](N_pairs100/summary.json)
- [scan100](scan100/summary.json)
- [tracking100](tracking100/summary.json)
