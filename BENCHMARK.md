# Formation Toolkit 4.0.0 | ผลทดสอบ 14 ธันวาคม 2026

ทดสอบบนเครื่อง Windows x64 เครื่องเดียวกัน ใช้ Blender 5.3.1 และ RCSA EDU ที่ติดตั้งในเครื่อง เปรียบเทียบกับโค้ด 3.7.0 จาก 712c81c ตัวเลขเป็นการวัดรอบเดียวต่อขนาดบนเครื่องที่มีโปรแกรมอื่นทำงานอยู่ จึงใช้ประเมินแนวโน้มเท่านั้น

## Apply Formation

| ลำ | 3.7 วินาที | 4.0 วินาที | ช่วงทำงานต่อเนื่องยาวสุด 4.0 (ms) | Peak Working Set 4.0 (MiB) |
|---:|---:|---:|---:|---:|
|100|1.017|0.036|16|211|
|500|23.961|0.178|87|233|
|1,000|110.502|0.368|163|264|
|2,000|464.725|0.793|367|327|

สร้างวงกลมขนาด 50 ที่เฟรม 0 ใช้ gap 0 เพื่อวัดการสร้างวัตถุ มีคู่ที่ใกล้กว่าเกณฑ์ RCSA จึงห้ามนำฉากนี้ไปบินจริง วัดเวลาภายใน Blender แบบ background ไม่รวมการวาดหน้าจอหรือรอ timer รุ่น 3.7 เรียกงานครั้งเดียวจนจบ รุ่น 4.0 วัดช่วงยาวสุดระหว่างการคืนการควบคุมของ generator และรวมขั้นตอนจบงานด้วย RAM เป็นค่าสูงสุดสะสมของ Blender ระหว่างทดสอบเรียงจากเล็กไปใหญ่ ตัววัด RAM รอบ Apply 3.7 คืนศูนย์ผิดปกติ จึงตัดค่านั้นออก

ทดสอบหน้าต่าง Blender แยกที่ 500 ลำ เรียก Cancel ระหว่าง Apply แล้วเริ่มใหม่สำเร็จ ตัวจับเวลาที่ตั้งทุก 20 ms มีช่วงห่างสูงสุด 203 ms รวมการเริ่มและยกเลิก งานบางช่วงยังทำให้หน้าต่างหน่วงได้ โดยเฉพาะการอ่านภาพ โมเดล การคัดลอก Action และอัปเดตฉาก

## Fix Timeline เฉพาะตัววางเส้นทาง

| ลำ | 3.7 วินาที | 4.0 วินาที | 3.7 MiB | 4.0 MiB |
|---:|---:|---:|---:|---:|
|100|0.1050|0.0966|33.9|33.3|
|500|0.5152|0.2755|60.1|33.9|
|1,000|1.7262|0.4758|140.7|34.8|
|2,000|6.9589|0.8711|462.2|36.9|

ใช้ Python ของ Blender แยก process ต่อขนาด วัด Peak Working Set รวม Python และ NumPy จับเวลาเฉพาะ plan ไม่รวมการเปิด process อ่านฉากหรือเขียนคีย์เฟรม ตารางห่าง 2 เมตร ขยับพร้อมกัน (1,0,1) ใน 60 เฟรม กำหนดระยะ 1.8 เมตร และขยับได้ 0.5 เมตรต่อเฟรม ไม่มีสิ่งกีดขวาง ทั้งสองรุ่นได้ระยะต่ำสุดประมาณ 1.999996 เมตรและสัดส่วนความเร็ว 0.047141 เหมือนกัน เส้นทางตัดกันจำนวนมากอาจใช้เวลามากกว่านี้

## วิธีทดสอบซ้ำ

รันจากรากโครงการ ใช้ python.exe ที่มากับ Blender แทน python และติดตั้ง RCSA ในโปรไฟล์ทดสอบ เปลี่ยนจุดหลัง -- หรือหลัง planbench.py เป็นโฟลเดอร์รุ่น 3.7 เพื่อวัดรุ่นเดิม ใช้ process ใหม่ทุกครั้งที่เปลี่ยนจำนวนสำหรับ planbench

~~~text
python checks.py
python tests/test_spatial.py
blender -b --factory-startup --python-exit-code 1 -P tests/blender_smoke.py
blender -b --factory-startup --python-exit-code 1 -P tests/bench4.py -- . 100,500,1000,2000
python tests/planbench.py . 2000
~~~

ตรวจเทียบการคัดคู่กับทุกคู่ที่ 2, 120, 192 และ 501 ลำ รวมตำแหน่งนิ่ง การเคลื่อนที่เร็ว คู่สลับตำแหน่ง และสิ่งกีดขวางเคลื่อนที่ ไม่พบคู่ต่ำกว่าเกณฑ์ที่ถูกคัดทิ้งในชุดนี้ ทดสอบกรณีไม่มีคำตอบในหนึ่งเฟรมแล้ว ระบบปฏิเสธเส้นทาง ตรวจการยกเลิกระหว่างคำนวณและเขียนคีย์ การเปลี่ยนฉากก่อนเขียน โหมดล็อกเวลา ยืดเวลา เลือกบางลำ และเครื่องมือสร้างรูปทั้ง 5 แบบใน Blender แล้ว การตรวจเพื่อนบ้านเคลื่อนที่อาศัยตัวอย่างทุก 0.25 เฟรม อาจพลาดความโค้งระหว่างตัวอย่าง ผลนี้ใช้กับการจำลองเท่านั้น

## 4.1 Auto 3D

Same grid translation benchmark as above (one run per size, planner only, excluding assignment and Blender I/O).

| Drones | Seconds | Peak MiB |
|---:|---:|---:|
|100|0.0948|33.0|
|300|0.1528|33.4|
|500|0.1734|34.2|
|1000|0.4985|35.3|
|2000|0.9086|37.9|

Separate 300-drone planar transition reconstructed in Blender 5.3.1 at 10 fps. At 1.8 m/s the original fixed destinations need at least 313 frames by straight-line distance. Rematching reduces the lower bound to 61 frames. The shortest validated result found was 62 frames with precision repair enabled. All 44,850 pairs checked continuously across each of 12 linear segments after reading back keyframes. Minimum separation 2.00009699 m, peak speed 1.79997048 m/s, maximum depth deviation 1.259 m. This is a simulation benchmark, not a flight clearance.
