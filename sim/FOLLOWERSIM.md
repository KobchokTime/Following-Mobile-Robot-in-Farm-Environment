# FollowerSim R4 และ R5

[ดัชนีผลทดลอง](FollowerSim_R5/EXPERIMENT_INDEX.md) · [สรุป R−I / S−C / T](FollowerSim_R5/identityRICT100/README.md) · [CSV 300 แถว](FollowerSim_R5/identityRICT100/results.csv) · [โจทย์สำหรับ Claude](FollowerSim_R5/CLAUDE_REVIEW_T.md) · [ดาวน์โหลดข้อมูลดิบ](https://github.com/KobchokTime/Following-Mobile-Robot-in-Farm-Environment/releases/tag/followersim-r4-r5-20261225)

**เริ่มอ่านได้ทันที** จาก CSV, summary, audit และรายงานใน Git ทั้งหมดเป็นผลจำลอง มีทั้งชุดหลัก ชุดที่รันไม่ครบ ชุดตรวจซ้ำ และชุดที่มีรุ่นแก้ไขแล้ว เลือกตามดัชนีและ manifest ของแต่ละชุด อย่ารวมจำนวนแถวข้ามโฟลเดอร์เป็นจำนวนการทดลองอิสระ

| ส่วน | ใช้ทำอะไร |
|---|---|
| [FollowerSim_R4](FollowerSim_R4/README.md) | MuJoCo, ช่วงล่างและพื้นขรุขระ, ภาพกล้องจำลอง, YOLOv8n OpenVINO, LiDAR fusion และ [ที่มาของไฟล์](FollowerSim_R4/provenance.txt) |
| [FollowerSim_R5](FollowerSim_R5/README.md) | รันหลายฉาก, Monte Carlo, holdout, tracking, ablation, วางเส้นทางและดู ADAS ย้อนหลัง |
| [รายการไฟล์และ SHA-256](followersim-assets.json) | ชี้ตำแหน่ง 4,801 ไฟล์จาก 41 โฟลเดอร์ใน 48 ZIP รวม 7.83 GB เมื่อบีบอัด |

## เปิดงานใน Claude Code บน Windows

จาก repo เดิม ใช้ PowerShell สร้าง worktree ใหม่โดยไม่สลับ branch ของงานที่เปิดอยู่ ใช้ชื่อโฟลเดอร์และ branch ที่ยังว่าง จากนั้นเปิดโฟลเดอร์ `Following-Sim-Claude` ใน Claude Code แบบ Local

```powershell
git fetch origin tag followersim-r4-r5-20261225
git worktree add -b claude/research/followersim-review ../Following-Sim-Claude followersim-r4-r5-20261225
cd ../Following-Sim-Claude
```

ใช้ repo เต็มที่ tag นี้ เก็บ R4 กับ R5 ไว้ข้างกันใน `sim/` และเรียกคำสั่งต่อไปนี้จาก root ของ worktree

## เปิดรีเพลย์โดยไม่ต้องรันโมเดลใหม่

ใช้ Python 3.10 ขึ้นไป เฉพาะ standard library ไม่ต้องติดตั้ง ROS หรือใส่ API key ตัวอย่างนี้โหลดชุด T ประมาณ 241 MB แล้วเปิดรอบที่ 62 ในเบราว์เซอร์

```powershell
python sim/restore_followersim.py --list
python sim/restore_followersim.py identityRICT100
python sim/restore_followersim.py --verify identityRICT100
Start-Process (([uri](Resolve-Path sim/FollowerSim_R5/identityRICT100/review.html).Path).AbsoluteUri + '#62')
```

หรือเปิด `sim/FollowerSim_R5/identityRICT100/review.html` ด้วย Chrome หรือ Edge โดยตรง ลิงก์ review.html ในรายงานใช้เมื่อเปิดจากไฟล์ในเครื่องหลังโหลดชุดนั้นแล้ว หน้า localhost ในเอกสารเดิมต้องใช้เซิร์ฟเวอร์ของชุดที่ระบุ

สำหรับการเทียบข้อมูลดิบรายเฟรมกับ R−I และ S−C ให้โหลดอีกสองชุด

```powershell
python sim/restore_followersim.py R_ablation100 S_ablation100
```

หากจะตรวจ protocol ย้อนถึงรอบแรก ให้โหลดทุกชุด เผื่อพื้นที่ว่างอย่างน้อย 11 GB สำหรับผลและไฟล์ชั่วคราว ยังไม่รวมแพ็กเกจรันซิม

```powershell
python sim/restore_followersim.py --all
python sim/restore_followersim.py --all --verify
```

ถ้ามี ZIP อยู่แล้ว เพิ่ม `--from-dir D:\SimZips` เพื่ออ่านแบบออฟไลน์ สคริปต์ตรวจ SHA-256 ของ ZIP และแต่ละไฟล์ ข้ามไฟล์ที่ตรงกัน และหยุดเมื่อเจอไฟล์เดิมที่ต่างกัน เปิด worktree ใหม่หากต้องการเก็บงานที่แก้ไว้ ดาวน์โหลดซ้ำได้เฉพาะส่วนที่ขาด โฟลเดอร์ที่มีหลาย ZIP ต้องใช้ครบทุกส่วน

## เตรียมซิมสำหรับพัฒนาต่อ

ใช้ Python 3.12 x64 บน Windows ตรงกับเครื่องต้นทาง หากต้องการเฉพาะ R4 ใช้ `--r4` แบบออฟไลน์ คำสั่งโหลดชุดข้อมูลข้างต้นเตรียม R4 ให้ด้วยแล้ว

```powershell
python sim/restore_followersim.py --r4
python -m pip install --only-binary=:all: --target sim/FollowerSim_R4/deps -r sim/FollowerSim_R4/requirements.txt
python -m pip install --only-binary=:all: --no-deps --target sim/FollowerSim_R5/identity_deps lap==0.5.12
python -B sim/FollowerSim_R5/test_planner_t.py
```

สคริปต์ใช้บรรทัดค่าเริ่มต้นของโมเดลจาก `ros2_yolo_ws/scripts/ros2_yolo_live.py` ที่ root ร่วมกับเทมเพลต `.py.in` เพื่อคืนไฟล์ R4 ในเครื่อง แล้วตรวจทุก hash ตาม provenance เดิม ในซิม [pipeline.py](FollowerSim_R4/pipeline.py) กำหนดให้ใช้โมเดลภายใน R4 แยกจากค่าเริ่มต้นดังกล่าว ห้ามเปลี่ยน line endings ของไฟล์ที่ใช้ตรวจ hash

ชุดนี้ไม่รวมโฟลเดอร์แพ็กเกจที่ติดตั้งไว้ แคช การตั้งค่าส่วนตัว และ ZIP เดิมที่มีแต่ไฟล์ซ้ำ โมเดลอยู่ใน R4 และ R5 แล้ว การรันใหม่และคำสั่งสร้างรายงานบางตัวเขียนทับผลได้ ให้แยก worktree สำหรับการทดลองใหม่ เก็บต้นฉบับไว้ตรวจเทียบ

## จุดเริ่มต้นสำหรับรอบถัดไป

จาก [ผลเปรียบเทียบรายคู่](FollowerSim_R5/identityRICT100/paired.json) และ [ผลตรวจ](FollowerSim_R5/identityRICT100/audit.json) ใช้ R−I เป็นฐาน ทั้ง R−I และ S−C ผ่าน 199/300 ส่วน T ผ่าน 198/300 ฉากต้นไม้ผ่าน 3, 3 และ 2 จาก 100 ตามลำดับ ตรวจรอบ 2, 34, 53, 62 และ 82 เทียบเวลาเริ่มต่างของคำสั่งกับการสูญเสียเป้าและการปฏิเสธเส้นทาง อ่านข้อจำกัดของภาพรอบ 73 ในรายงานก่อนสรุปสาเหตุ
