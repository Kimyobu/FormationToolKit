"""Panel localization. Display properties forward edits to the original RNA settings."""
import bpy

# key | Thai label | English help | Thai help
FIELDS = """
tool|โมดูล|Choose a toolkit module. Other module settings are retained.|เลือกโมดูลโดยเก็บค่าของโมดูลอื่นไว้
margin|ระยะเผื่อขอบ (ม.)|Inset the flight boundary from every side, measured from drone centers.|เว้นระยะจากขอบพื้นที่บินทุกด้านโดยวัดจากศูนย์กลางโดรน
anim_start|เฟรมเริ่ม|First frame of the selected operation.|เฟรมแรกของช่วงที่ต้องการทำงาน
anim_end|เฟรมจบ|Last frame, after the start frame.|เฟรมสุดท้าย ต้องมากกว่าเฟรมเริ่ม
motion_kind|รูปแบบการเคลื่อนที่|Choose a motion for selected drones. Start and end poses match.|เลือกท่าบินของโดรนที่เลือก เมื่อจบจะกลับมาที่ท่าเริ่มต้น
motion_amp|แอมพลิจูด (ม.)|Requested displacement scale in meters before speed limiting.|ขนาดการขยับเป็นเมตรก่อนจำกัดความเร็ว
motion_cycles|จำนวนรอบ|Complete motion cycles. Allow at least eight frames per cycle.|จำนวนรอบการเคลื่อนที่ ใช้อย่างน้อย 8 เฟรมต่อรอบ
motion_axis|แกนเคลื่อนที่|Axis of drone displacement, independent of wave propagation.|แกนที่โดรนขยับ แยกจากทิศที่คลื่นเดินทาง
motion_length|ความยาวคลื่น (ม.)|Distance in meters for one spatial wave cycle.|ระยะทางหนึ่งรอบคลื่น ยิ่งมากคลื่นยิ่งกว้าง
motion_seed|ค่าเริ่มสุ่มคลื่น|Repeat the noise pattern with the same seed and formation.|ใช้ค่าเดิมกับรูปขบวนเดิมเพื่อสร้างคลื่นสุ่มแบบเดิม
motion_flex|ความยืดหยุ่นปีก|Increase phase lag toward the wing tips.|เพิ่มความล่าช้าของปลายปีกเทียบกับโคนปีก
motion_limit|จำกัดความเร็วอัตโนมัติ|Reduce displacement to meet the RCSA speed limit within the requested frames.|ลดขนาดการขยับเพื่อควบคุมความเร็วภายในช่วงเฟรมเดิม
fx_tab|ประเภทงานไฟ|Choose direct color controls, RCSA effects or Toolkit effects.|เลือกตั้งสี ใช้เอฟเฟกต์ RCSA หรือเอฟเฟกต์เสริม
fx_palette|ใช้ชุดสี RCSA|Edit the shared RCSA palette directly. Disable to use the Set Color ramp.|แก้ชุดสีร่วมกับ RCSA โดยตรง ปิดเพื่อใช้แถบสีของหน้าตั้งสี
fx_gradient|ไล่สีเอง|Map effect intensity or rainbow phase to a color ramp.|ใช้แถบสีแทนคู่สีหรือสีรุ้งตามจังหวะเอฟเฟกต์
fx_scope|โดรน|Apply LED keys to selected drones, all drones or a tagged group.|กำหนดคีย์ไฟให้โดรนที่เลือก ทุกลำ หรือกลุ่มตามป้าย
fx_kind|เอฟเฟกต์|Choose the LED pattern. Positions are sampled at the start frame.|เลือกรูปแบบไฟโดยอิงตำแหน่งโดรนที่เฟรมเริ่ม
fx_axis|แกนเคลื่อนที่|Spread the light pattern along world X, Y or Z. Choose an axis with visible separation. Drone positions stay fixed.|ไล่ไฟตามแกนโลก X Y หรือ Z ที่โดรนกระจายตัวอยู่ โดยไม่เปลี่ยนตำแหน่งบิน
fx_cycles|จำนวนรอบ|Number of light cycles across the frame range.|จำนวนรอบไฟในช่วงเฟรมที่กำหนด
fx_bands|จำนวนแถบ|Increase the spatial frequency of the pattern or the number of radar beams.|เพิ่มความถี่ของแถบสีหรือจำนวนลำแสงเรดาร์
fx_brightness|ความสว่าง|Multiply LED output. Zero gives black.|ปรับสัดส่วนความสว่าง ค่า 0 คือไฟดับ
fx_fade|เฟดเข้าออก (เฟรม)|Frames to fade at each end, capped at half the duration.|จำนวนเฟรมที่ค่อย ๆ เปิดและปิดไฟแต่ละด้าน ไม่เกินครึ่งช่วง
fx_reverse|ย้อนทิศ|Run the effect phase backward.|กลับทิศเวลาของเอฟเฟกต์ไฟ
fx_replace|เขียนทับคีย์ภายใน|Allow existing LED keys inside the interval to be replaced. Endpoints are always written.|อนุญาตให้แทนคีย์ไฟระหว่างช่วง คีย์หัวท้ายจะถูกเขียนเสมอ
fx_seed|ค่าเริ่มสุ่มไฟ|Change which drones twinkle together.|เปลี่ยนกลุ่มโดรนที่กะพริบพร้อมกัน
anim_count|จำนวนกลุ่ม A|Assign this many drones to A and the rest to B by number.|แบ่งตามหมายเลขให้กลุ่ม A ตามจำนวนนี้ ที่เหลือเป็น B
anim_from|จากกลุ่ม|Group that fades out.|กลุ่มที่ค่อย ๆ ดับไฟ
anim_to|ไปกลุ่ม|Group that fades in.|กลุ่มที่ค่อย ๆ เปิดไฟ
target|จำนวนเป้าหมาย|Desired total or number to append. Zero uses source count for formations. Check compares the expected count.|จำนวนรวม หรือจำนวนที่จะเพิ่ม ใส่ 0 เพื่อใช้จำนวนจากต้นแบบเมื่อจัดรูป ในโหมดตรวจใช้เทียบจำนวน
fix_selected|แก้เฉพาะลำที่เลือก|Keep other drones as moving obstacles without editing them.|คงเส้นทางโดรนอื่นไว้และตรวจเป็นสิ่งกีดขวาง
optimize_assignment|จับคู่ตำแหน่งใหม่|Try reassigning final targets between drones of the same color.|ลองสลับเป้าหมายท่าสุดท้ายระหว่างโดรนสีเดียวกัน
repair_precision|แก้ความคลาดเคลื่อน|Correct tiny endpoint spacing errors caused by rounding. Preview first.|ปรับจุดปลายที่ระยะขาดเล็กน้อยจากการปัดเศษ ดูผลก่อนใช้
avoidance|วิธีหลบ|Choose how the solver may offset paths to avoid close approaches.|เลือกรูปแบบที่อนุญาตให้ปรับเส้นทางเพื่อหลบกัน
depth_axis|แกนความลึก|Axis used for depth offsets or the normal to the movement plane.|แกนที่ใช้หลบแนวลึกหรือแกนตั้งฉากกับระนาบที่ต้องการคงไว้
depth_limit|ความลึกสูงสุด (ม.)|Bound additional depth displacement in meters.|ระยะเบี่ยงออกตามแกนความลึกที่อนุญาตเป็นเมตร
smart_timing|แนะนำเวลา|Preview timing changes for confirmation before shifting keys.|แสดงช่วงเวลาใหม่ให้ยืนยันก่อนเลื่อนคีย์
fix_duration|เฟรมขั้นต่ำ (0 อัตโนมัติ)|Minimum transition length. Zero lets the solver choose.|จำนวนเฟรมขั้นต่ำของการเปลี่ยนรูป ใส่ 0 เพื่อหาอัตโนมัติ
fix_keep_frames|คงเฟรมเดิม|Solve within the existing interval without shifting later keys.|แก้ภายในเฟรมเดิมโดยไม่เลื่อนคีย์ถัดไป
selected_only|เฉพาะลำที่เลือก|Insert position keys for selected drones only. Preserve sizes and colors.|ลงคีย์ตำแหน่งเฉพาะลำที่เลือก คงสีและขนาด
selection_center|คงศูนย์กลางเดิม|Keep the average XYZ of selected drones at this frame.|คงค่าเฉลี่ยตำแหน่ง XYZ ของลำที่เลือกในเฟรมนี้
append|เพิ่มกลุ่ม|Add drones without replacing the current formation.|เพิ่มโดรนกลุ่มใหม่และเก็บกลุ่มเดิมไว้
gap|ระยะขั้นต่ำ (ม.)|Scale to the nearest pair distance. Zero preserves formation size. Brush uses stroke spacing and Check uses a warning threshold.|ย่อขยายตามระยะคู่ใกล้สุด ใส่ 0 เพื่อคงขนาด ในแปรงใช้เว้นจุด ในการตรวจใช้เป็นเกณฑ์เตือน
center|จุดกลาง|Reference position in world meters. For paths this is an offset.|ตำแหน่งอ้างอิงในโลกเป็นเมตร สำหรับเส้นใช้เป็นระยะเลื่อน
color|สี|Base LED color for new points without a source color.|สีไฟพื้นฐานเมื่อจุดไม่มีสีจากต้นแบบ
radius|รัศมีโดรน (ม.)|Display radius of the drone mesh, independent of safety checks.|รัศมีโมเดลที่แสดงในฉาก แยกจากเกณฑ์ตรวจระยะปลอดภัย
keyframe|ลงคีย์|Record the formation at the current frame.|บันทึกรูปขบวนที่เฟรมปัจจุบัน
maximum|จำนวนเพิ่มสูงสุด|Stop if more new drones are needed. Zero disables the cap.|หยุดถ้าต้องสร้างโดรนใหม่เกินจำนวนนี้ ใส่ 0 เพื่อไม่จำกัด
brush_plane|ระนาบวาด|View faces the viewport. XY, XZ and YZ use fixed world planes.|เลือกตามมุมมองเพื่อวาดจากทุกด้าน หรือกำหนดระนาบโลกเอง
brush_center|ศูนย์กลางระนาบ|World XYZ point on the drawing plane. The plane follows the view between strokes.|พิกัด XYZ ที่ระนาบวาดผ่าน หมุนมุมมองระหว่างเส้นเพื่อเปลี่ยนด้าน
plane|ระนาบ|World plane used for two-dimensional input.|ระนาบสำหรับวางข้อมูลสองมิติ
text|ข้อความ|Use A-Z, digits, spaces, + or -. Clear to use the grid.|ใช้ A-Z ตัวเลข ช่องว่าง + หรือ - ลบข้อความเพื่อใช้ตาราง
grid|ตาราง|Separate rows with / and leave empty cells with a dot.|ใช้ / ขึ้นแถวใหม่ และจุดแทนช่องว่าง
source|บล็อกข้อความ|Read data from a Blender Text block instead of the inline field. No code runs.|อ่านข้อมูลจาก Text ใน Blender แทนช่องกรอก โดยไม่รันโค้ด
palette|ตารางสี|Optional dictionary mapping grid symbols to RGB values.|กำหนดคู่สัญลักษณ์ในตารางกับสี RGB ในรูปแบบพจนานุกรม
spacing|ระยะช่อง|Distance between adjacent grid cells in meters.|ระยะระหว่างช่องตารางที่ติดกันเป็นเมตร
paths|เส้นทาง|List of paths containing XY or XYZ coordinates.|รายการเส้นที่ประกอบด้วยคู่พิกัดสองมิติหรือพิกัด XYZ
unit|ตัวคูณระยะ|Meters per coordinate unit.|จำนวนเมตรต่อหนึ่งหน่วยพิกัด
points|เฉพาะจุด|Use input vertices without filling the segments.|ใช้เฉพาะจุดที่ระบุโดยไม่เติมจุดบนเส้น
file|ไฟล์ภาพ|Choose an image or leave empty to use the selected image empty.|เลือกไฟล์ภาพหรือเว้นว่างเพื่อใช้วัตถุภาพที่เลือก
image_mode|วิธีอ่านภาพ|Trace edges, fill foreground or use separate dot centers.|วางตามขอบ เติมพื้นที่ หรือหาศูนย์กลางจุดแยก
background|พื้นหลัง|Choose how to distinguish the subject from its background.|เลือกวิธีแยกภาพออกจากพื้นหลัง
threshold|เกณฑ์แยกภาพ|Increase to exclude weaker foreground pixels.|เพิ่มค่าเพื่อตัดพิกเซลจางออก
pixels|พิกเซลขั้นต่ำ|Ignore connected regions smaller than this pixel count.|ข้ามพื้นที่ต่อเนื่องที่เล็กกว่าจำนวนพิกเซลนี้
image_color|ใช้สีจากภาพ|Sample LED colors from the source image.|ใช้สีไฟจากพิกเซลในภาพ
size|ขนาด|Fit the longest dimension to this many meters.|ปรับด้านที่ยาวที่สุดให้เท่ากับจำนวนเมตรนี้
shape|รูปทรง|Choose a flat or three-dimensional formation.|เลือกรูปขบวนสองหรือสามมิติ
sides|จำนวนด้าน|Polygon sides or star tips.|จำนวนด้านของรูปหลายเหลี่ยมหรือแฉกดาว
turns|จำนวนรอบเกลียว|Number of turns in a spiral or helix.|จำนวนรอบของเกลียวแบนหรือเกลียวสามมิติ
model_mode|วิธีอ่านโมเดล|Sample edges, unique vertices, open boundaries or faces.|เก็บจุดตามขอบ จุดยอดที่ไม่ซ้ำ ขอบเปิด หรือพื้นผิว
as_is|พิกัดโลก|Use original model coordinates. Set minimum distance to zero for exact scale.|ใช้พิกัดโลกของโมเดล ตั้งระยะขั้นต่ำเป็น 0 เพื่อรักษาขนาด
count|จำนวนจุดตัวอย่าง|Number of samples when no target count is set.|จำนวนจุดที่จะสุ่มเมื่อไม่กำหนดจำนวนเป้าหมาย
advanced|เพิ่มเติม|Show mesh radius and creation limit.|แสดงรัศมีโมเดลและเพดานการสร้าง
mode|วิธีวาด|Live creates drones as you draw. Hold keeps a draft until Generate.|Live สร้างทันทีที่วาด ส่วน Hold เก็บร่างจนกดสร้าง
kind|แปรง|Choose the drawing or erasing gesture.|เลือกวิธีวาดหรือลบ
depth|ความลึก|Position along the axis perpendicular to the drawing plane.|ตำแหน่งบนแกนตั้งฉากกับระนาบวาด
stabilizer|ลดการสั่น|Filter small hand movements during freehand drawing.|กรองการสั่นขณะลากเส้นอิสระ
smooth|ความเรียบ|Smooth the freehand stroke.|ปรับเส้นที่วาดอิสระให้เรียบ
mirror|วาดสะท้อน|Duplicate strokes across the mirror coordinate.|วาดสำเนาสะท้อนอีกฝั่งของแนวกระจก
mirror_at|แนวสะท้อน|Coordinate of the mirror plane.|พิกัดแนวกระจก
snap|จับกริด|Round cursor coordinates to the grid.|ปรับตำแหน่งเมาส์ให้ตรงกริด
grid_step|ช่องกริด (ม.)|Distance between snap points.|ระยะระหว่างจุดกริด
scope|ขอบเขตการลบ|Choose eligible drones. Finishing can delete existing drones across all frames.|เลือกกลุ่มที่ลบได้ เมื่อจบอาจลบโดรนเดิมทุกเฟรม
eraser|ยางลบ (ม.)|Radius removed per erase gesture.|รัศมีที่ลบในแต่ละครั้ง
avoid|ป้องกันจุดซ้อน|Reject points too close to existing positions.|ข้ามจุดที่ใกล้ตำแหน่งเดิมเกินไป
lock|จำกัดพื้นที่บิน|Reject drawn points outside the flight area.|ข้ามจุดที่วาดนอกพื้นที่บิน
"""
INFO={k:(label,en,th) for k,label,en,th in (line.split("|") for line in FIELDS.strip().splitlines())}


WORDS = dict(line.split("|",1) for line in """
Use a hold without interior XYZ keys|ใช้ช่วงค้างที่ไม่มีคีย์ XYZ แทรก
Enable RCSA EDU first|เปิด RCSA EDU ก่อน
Enable RCSA EDU|เปิด RCSA EDU
Select drones before starting|เลือกโดรนก่อนเริ่ม
Draft only. Use Live for objects.|ลบเฉพาะร่าง ใช้โหมดสดเพื่อลบวัตถุ
Choose RCSA Target Folder|เลือกโฟลเดอร์เป้าหมาย RCSA
Moving neighbors sampled at ¼ frame|ตรวจลำอื่นทุกหนึ่งในสี่เฟรม
Set distance 0 for exact XYZ|ตั้งระยะเป็น 0 เพื่อคงพิกัด XYZ
/ = next row   . = empty|/ ขึ้นแถวใหม่   . ช่องว่าง
Drag handles, Enter to finish|ลากจุดควบคุม กด Enter เมื่อจบ
Click corners, C to close|คลิกมุม กด C ปิดเส้น
Drag  •  Shift = 45°|ลาก • Shift ล็อกมุม 45°
Grid & Text|ตารางและข้อความ
Lines / XYZ|เส้นและพิกัด XYZ
Image|ภาพ
Shapes|รูปทรง
Model|โมเดล
Check|ตรวจสอบ
Fix Timeline|แก้ไทม์ไลน์
Drone Brush|แปรงโดรน
Model & Animation|โมเดลและการเคลื่อนไหว
LED & Groups|ไฟและกลุ่ม
Light Effects|เอฟเฟกต์แสง
Setting|ตั้งค่า
Check for Updates|ตรวจสอบอัปเดต
Download & Install|ดาวน์โหลดและติดตั้ง
Cancel Download|ยกเลิกการดาวน์โหลด
Roll Back|ย้อนกลับรุ่นก่อน
What's New|มีอะไรใหม่
Update Channel|ช่องทางอัปเดต
Network Diagnostics|การเชื่อมต่อล่าสุด
Automatic checks|ตรวจรุ่นอัตโนมัติ
Check interval|ความถี่ในการตรวจ
Auto Install|ติดตั้งอัตโนมัติ
Updates|การอัปเดต
Language|ภาษา
New update available|มีรุ่นใหม่พร้อมติดตั้ง
Includes GroundView|รวม GroundView แล้ว
Up to date|เป็นรุ่นล่าสุดแล้ว
Checking GitHub|กำลังตรวจสอบ GitHub
Last check: up to date|ผลตรวจล่าสุดเป็นรุ่นปัจจุบัน
Downloading Toolkit with GroundView|กำลังดาวน์โหลดพร้อม GroundView
Installing verified package|กำลังติดตั้งไฟล์ที่ตรวจแล้ว
Blender online access disabled|Blender ปิดการเชื่อมต่อออนไลน์
Canceled|ยกเลิกแล้ว
Set Color|ตั้งสี
Extra FX|เอฟเฟกต์เสริม
Preview in Game|ดูตัวอย่างในเกม
Update from ZIP|อัปเดตจาก ZIP
Preview|ดูตัวอย่าง
Check Drones|ตรวจโดรน
Key Selected Drones|ลงคีย์ลำที่เลือก
Append Group|เพิ่มกลุ่ม
Apply Formation|จัดรูปขบวน
Find Suggestion|หาค่าแนะนำ
Apply Suggestion|ใช้ค่าแนะนำ
Start|เริ่ม
End|จบ
Mode|รูปแบบ
Apply 1|ใช้สี 1
Apply 2|ใช้สี 2
Fade to|ไล่ไปยังสี
Set Keyframe (Current)|ลงคีย์เฟรมปัจจุบัน
Bake Color Animation|บันทึกคีย์สี
Preview Motion|ดูตัวอย่างการเคลื่อนที่
Bake Motion|บันทึกคีย์การเคลื่อนที่
Check Lights|ตรวจไฟ
Bake Light Effects|บันทึกคีย์เอฟเฟกต์ไฟ
Flip|กลับทิศ
Pick|ดูดสี
Reset|คืนค่า
Save as RCSA Palette|บันทึกเป็นชุดสี RCSA
Copy to Set Color|คัดลอกไปหน้าตั้งสี
Editing shared RCSA palette|กำลังแก้ชุดสีร่วมกับ RCSA
Set Color / RCSA|ตั้งสี / RCSA
Bake replaces endpoint LED keys|บันทึกแทนคีย์ไฟหัวท้าย
Rainbow uses its own spectrum|สีรุ้งใช้ชุดสีในตัว
Custom Gradient|ไล่สีเอง
Returns to initial pose. LED unchanged.|กลับท่าเริ่มต้นและคงสีไฟ
Analyze Formation|วิเคราะห์รูปขบวน
Groups / one tag per drone|โดรนหนึ่งลำอยู่ได้หนึ่งกลุ่ม
Split all by number into A + B|แบ่งทุกลำตามหมายเลขเป็น A และ B
Assign|กำหนด
Select|เลือก
Clear selected tags|ล้างกลุ่มลำที่เลือก
Generate Crossfade|สร้างไฟสลับกลุ่ม
LED only. Pre-position both groups.|เปลี่ยนเฉพาะไฟ จัดทั้งสองกลุ่มก่อน
Uses base colors. Replaces end keys.|ใช้สีเดิม แทนคีย์หัวท้าย
Start Drawing|เริ่มวาด
Resume Drawing|วาดต่อ
Finish Live|จบการวาด
Pause Drawing|พักการวาด
Undo Stroke|ย้อนเส้นล่าสุด
Clear Session|ล้างรอบนี้
Generate Drones|สร้างโดรน
Cancel|ยกเลิก
Add limit|เพดานจำนวนเพิ่ม
Add count|จำนวนที่เพิ่ม
Spacing (m)|ระยะจุด (ม.)
Offset|ระยะเลื่อน
Bake Light|การย้ายคีย์ไฟ
Keep timing and light keys|คงจังหวะและคีย์ไฟ
Confirm time change|ยืนยันการเปลี่ยนเวลา
May shift later keys|อาจเลื่อนคีย์ถัดไป
Place playhead between pose keys|วางหัวอ่านระหว่างคีย์ท่าบิน
Save a copy before applying|บันทึกสำเนาก่อนใช้
Rematch final pose only, same colors|สลับเฉพาะท่าสุดท้ายและสีเดียวกัน
Distance overrides size|ระยะขั้นต่ำกำหนดขนาดแทน
Select a source outside Drones|เลือกต้นแบบนอกกลุ่ม Drones
Select an Image Empty|เลือกวัตถุภาพ
Adds a new group each run|เพิ่มกลุ่มใหม่ทุกครั้ง
Settings only. No keyframes.|ปรับค่าเท่านั้น ยังไม่ลงคีย์
Keeps size and color|คงขนาดและสี
Preview checks this frame only|ตรวจเฉพาะเฟรมนี้
Keep mean XYZ at current frame|คงค่าเฉลี่ย XYZ ที่เฟรมนี้
Drag to draw|ลากเพื่อวาด
Drag to erase, F for size|ลากเพื่อลบ กด F ปรับขนาด
Click to place a point|คลิกเพื่อวางจุด
Finish deletes across all frames|เมื่อจบจะลบทุกเฟรม
Esc restores earlier drones|Esc คืนโดรนเดิม
RMB erase   •   Ctrl Z undo|คลิกขวาลบ • Ctrl Z ย้อนกลับ
Enter finish   •   Esc stop|Enter จบ • Esc หยุด
Only new drones this session|เฉพาะโดรนใหม่รอบนี้
Selected|ที่เลือก
All|ทั้งหมด
Auto 3D|อัตโนมัติ 3 มิติ
Prefer Depth|เน้นแนวลึก
Keep Plane|คงระนาบ
Original|เดิม
Hold|เก็บร่าง
Live|สร้างทันที
View|ตามมุมมอง
Freehand|อิสระ
Line|เส้นตรง
Polyline|เส้นต่อเนื่อง
Bezier|โค้งเบซิเยร์
Dot|จุด
Eraser|ยางลบ
Session|รอบนี้
All Drones|ทุกลำ
Selected Only|เฉพาะที่เลือก
White|ขาว
Black|ดำ
Alpha|ความโปร่งใส
Edge|ขอบ
Fill|เติมเต็ม
Dots|จุดแยก
Verts|จุดยอด
Edges|เส้นขอบ
Border|ขอบเปิด
Surface|พื้นผิว
Cube|ลูกบาศก์
Pyramid|พีระมิด
Sphere|ทรงกลม
Helix|เกลียวสามมิติ
Cylinder|ทรงกระบอก
Cone|กรวย
Circle|วงกลม
Heart|หัวใจ
Star|ดาว
Polygon|หลายเหลี่ยม
Triangle|สามเหลี่ยม
Square|สี่เหลี่ยม
Spiral|ก้นหอย
Aurora|แสงเหนือ
Comet|ดาวหาง
Rainbow|รุ้ง
Radar|เรดาร์
Twinkle|กะพริบ
Heartbeat|ชีพจร
Ripple|ระลอกคลื่น
Sine_Wave|คลื่นไซน์
Noise_Wave|คลื่นสุ่ม
Bird_Flap|กระพือปีก
Flag|ธงโบก
Twist|บิด
Breath|หายใจ
Orbit|โคจร
Bob|ลอยขึ้นลง
Sway|แกว่ง
""".strip().splitlines())

ACTIONS=dict((k,(en,th)) for k,en,th in (line.split("|") for line in """
make|Write the formation. Replacing drones can affect every frame.|จัดรูปขบวน การแทนโดรนเดิมอาจมีผลทุกเฟรม
preview|Calculate and check the result without writing keys.|คำนวณและตรวจผลโดยยังไม่เขียนคีย์
run|Write the checked transition between the two surrounding poses.|เขียนเส้นทางที่ตรวจแล้วระหว่างท่าที่คร่อมเฟรมปัจจุบัน
suggest|Search for compatible inputs without editing the scene.|ค้นหาค่าที่ใช้ได้โดยยังไม่แก้ฉาก
inputs|Copy suggested values into inputs without running Apply.|ใส่ค่าที่แนะนำในช่องตั้งค่าโดยยังไม่ทำงานจริง
preview_game|Export a temporary preview and launch GroundView.|ส่งออกตัวอย่างชั่วคราวและเปิด GroundView
bloom|Toggle RCSA Bloom. Enabling can rebuild compositor nodes.|สลับแสงฟุ้งร่วมกับ RCSA การเปิดอาจสร้างโหนดคอมโพสิตใหม่
update_zip|Install a trusted Toolkit ZIP and reload the add-on.|ติดตั้ง ZIP ของ Toolkit จากแหล่งที่เชื่อถือและโหลดส่วนเสริมใหม่
cancel|Request cancellation of the running job.|ขอยกเลิกงานที่กำลังทำ
draw|Start or resume drawing on the chosen plane. Enter finishes, Esc stops.|เริ่มหรือวาดต่อบนระนาบที่เลือก Enter จบ Esc หยุด
STOP|Finish Live edits or pause a Hold draft. Erased objects may be deleted across frames.|จบการวาดสดหรือพักร่าง โดรนที่ลบอาจหายทุกเฟรม
UNDO|Undo the last brush stroke.|ย้อนการวาดครั้งล่าสุด
CLEAR|Clear the current drawing session.|ล้างการวาดรอบนี้
GENERATE|Create drones from the held draft.|สร้างโดรนจากร่างที่เก็บไว้
PREVIEW_MOTION|Check displacement, speed and spacing before baking.|ตรวจระยะขยับ ความเร็ว และระยะห่างก่อนลงคีย์
BAKE_MOTION|Write position keys for selected drones without changing LEDs.|ลงคีย์ตำแหน่งลำที่เลือกโดยคงไฟเดิม
CHECK_FX|Validate the frame range and LED samples without writing keys.|ตรวจช่วงเฟรมและค่าสีโดยยังไม่ลงคีย์
BAKE_FX|Write LED keys including both endpoints without changing motion.|บันทึกคีย์ไฟรวมหัวท้าย ไม่แก้เส้นทาง
ANALYZE|Inspect the formation across the chosen interval.|ตรวจรูปขบวนในช่วงที่เลือก
FADE|Fade between pre-positioned groups and replace endpoint LED keys.|สลับไฟระหว่างกลุ่มที่จัดไว้และแทนคีย์ไฟหัวท้าย
SPLIT|Replace group tags on all drones by number.|แทนป้ายกลุ่มของโดรนทุกลำตามหมายเลข
SET|Assign or clear tags for selected drones.|กำหนดหรือล้างป้ายกลุ่มของลำที่เลือก
SELECT|Select drones belonging to this group.|เลือกลำที่อยู่ในกลุ่มนี้
FLIP|Mirror color stop positions.|กลับตำแหน่งจุดสีซ้ายขวา
RESET|Replace the gradient with black to white.|แทนแถบสีด้วยดำไปขาว
LOAD|Replace the Set Color gradient with a palette copy.|แทนแถบสีในหน้าตั้งสีด้วยสำเนาชุดสี
SAVE|Save the current gradient as a new shared RCSA palette.|บันทึกแถบสีเป็นชุดสีร่วมใหม่ของ RCSA
""".strip().splitlines()))

def describe(cls, context, properties):
    key=cls.bl_idname.split(".")[-1]
    if key in {"brush_action","animation_tool","ramp"}:
        key=properties.action
    elif key in {"make","run"} and properties.preview:
        key="preview"
    elif key=="suggest" and properties.apply_inputs:
        key="inputs"
    return ACTIONS.get(key,(cls.bl_label,cls.bl_label))[settings(context).doc_lang=="TH"]


LANG=[("EN","EN","English"),("TH","TH","ไทย")]


def refresh_interval(self,context):
    from . import updater
    updater.next_check=0.0


class Preferences(bpy.types.AddonPreferences):
    bl_idname=__package__
    ui_lang: bpy.props.EnumProperty(name="UI Lang",items=LANG,default="EN",description="Panel language / ภาษาเมนู")
    doc_lang: bpy.props.EnumProperty(name="Doc Lang",items=LANG,default="EN",description="Tooltip language / ภาษาคำอธิบาย")
    check_updates: bpy.props.BoolProperty(name="Automatic checks",default=True,
        description="Check GitHub when Blender allows online access / ตรวจรุ่นเมื่อ Blender อนุญาตให้ออนไลน์")
    check_interval: bpy.props.EnumProperty(name="Check interval",items=[
        ("15","15 min",""),("60","1 hour",""),("360","6 hours",""),("1440","24 hours","")],
        default="60",update=refresh_interval)
    auto_install: bpy.props.BoolProperty(name="Auto Install",default=False,
        description="Install newer releases on automatic checks in a clean idle session / ติดตั้งรุ่นใหม่เมื่อตรวจอัตโนมัติและไม่มีงานค้าง")
    channel: bpy.props.EnumProperty(name="Update Channel",items=[
        ("STABLE","Stable","Published stable releases / รุ่นปกติ"),
        ("BETA","Beta","Also include pre-releases / รวมรุ่นทดลอง")],default="STABLE")

    def draw(self,context):
        languages(self.layout,self)


def settings(context):
    addon=context.preferences.addons.get(__package__)
    return addon.preferences if addon and addon.preferences else context.window_manager.formation_language


def languages(layout,p):
    for key in ("ui_lang","doc_lang"):
        row=layout.row(align=True)
        row.label(text="UI Lang" if key=="ui_lang" else "Doc Lang")
        row.prop(p,key,expand=True)


class SessionLanguage(bpy.types.PropertyGroup):
    # Standalone script registration has no entry in Blender preferences.
    __annotations__=Preferences.__annotations__.copy()


class Display(bpy.types.PropertyGroup):
    __annotations__={}


def external(owner,key,kind,options,en,th):
    """Expose shared fields with localized help without modifying RCSA registration."""
    def target(self):
        return self.id_data if owner=="scene" else bpy.context.window_manager
    def read(self):
        value=getattr(target(self),key)
        return int(value=="KEEP") if key=="formation_light" else value
    def write(self,value):
        setattr(target(self),key,("STRETCH","KEEP")[value] if key=="formation_light" else value)
    for ui in ("EN","TH"):
        for doc in ("EN","TH"):
            tip=en if doc=="EN" else th
            if key=="formation_light":
                options={"items":[("STRETCH","Stretch" if ui=="EN" else "ยืดตาม",tip),
                                  ("KEEP","Keep" if ui=="EN" else "คงเดิม",tip)]}
            Display.__annotations__[ui+doc+"_"+key]=kind(
                description=tip,get=read,set=write,options={'SKIP_SAVE'},**options)


external("wm","formation_light",bpy.props.EnumProperty,{},
         "Stretch LED timing with the transition or keep the original LED frames.",
         "ยืดเวลาไฟตามการเปลี่ยนรูป หรือเก็บคีย์ไฟที่เฟรมเดิม")
for field,source in (("rcsa_light_start_frame","anim_start"),("rcsa_light_end_frame","anim_end")):
    external("scene",field,bpy.props.IntProperty,{},*INFO[source][1:])


def field_key(group,key):
    return "brush_plane" if group=="drone_brush" and key=="plane" else "grid_step" if group=="drone_brush" and key=="grid" else key


def proxy(group,key,definition):
    """Forward translated widgets to canonical settings, never store duplicate values."""
    options=definition.keywords.copy()
    items=options.get("items")
    ids=[i[0] for i in items] if items else []
    def read(self):
        value=getattr(getattr(self.id_data,group),key)
        return ids.index(value) if ids else value
    def write(self,value):
        setattr(getattr(self.id_data,group),key,ids[value] if ids else value)
    label,en,th=INFO[field_key(group,key)]
    options.update(get=read,set=write,options={'SKIP_SAVE'},description=th)
    if items:
        for ui,doc in (("EN","TH"),("TH","TH"),("TH","EN")):
            translated=[]
            for ident,name,tip in items:
                prefix=name[:5] if key=="tool" else ""
                caption=prefix+WORDS.get(name[len(prefix):],name[len(prefix):]) if ui=="TH" else name
                translated.append((ident,caption,th if doc=="TH" else tip or en))
            options.update(items=translated,description=th if doc=="TH" else en)
            Display.__annotations__[ui+doc+"_"+field_key(group,key)]=definition.function(**options)
    else:
        Display.__annotations__["doc_"+field_key(group,key)]=definition.function(**options)


def prepare(main,brush,classes):
    from . import brush as drawing
    for cls in (*classes,drawing.FORMATION_OT_draw,drawing.FORMATION_OT_brush_action):
        if issubclass(cls,bpy.types.Operator):
            cls.description=classmethod(describe)
    for cls,group in ((main,"formation_kit"),(brush,"drone_brush")):
        for key,definition in cls.__annotations__.items():
            label,en,th=INFO[field_key(group,key)]
            if key=="source":
                definition.keywords["description"]=en+" / "+th
                continue
            definition.keywords["description"]=en
            proxy(group,key,definition)


def register():
    for cls in (Preferences,SessionLanguage,Display):
        bpy.utils.register_class(cls)
    bpy.types.Scene.formation_display=bpy.props.PointerProperty(type=Display)
    bpy.types.WindowManager.formation_language=bpy.props.PointerProperty(type=SessionLanguage)


def unregister():
    del bpy.types.WindowManager.formation_language
    del bpy.types.Scene.formation_display
    for cls in (Display,SessionLanguage,Preferences):
        bpy.utils.unregister_class(cls)


class Layout:
    """Localize Toolkit controls while forwarding native Blender layout state."""
    def __init__(self,layout,ui,doc):
        self.__dict__.update(raw=layout,ui=ui,doc=doc)

    def __setattr__(self,key,value):
        setattr(self.raw,key,value)

    def __getattr__(self,key):
        fn=getattr(self.raw,key)
        if key in {"box","row","column","split","grid_flow"}:
            return lambda *a,**kw: Layout(fn(*a,**kw),self.ui,self.doc)
        return fn

    def translate(self,text):
        return WORDS.get(text,text) if self.ui=="TH" else text

    def label(self,*,text="",**kw):
        self.raw.label(text=self.translate(text),**kw)

    def operator(self,ident,**kw):
        if "text" in kw:
            kw["text"]=self.translate(kw["text"])
        elif self.ui=="TH" and ident in {"formation_fix.preview_game","formation_fix.update_zip","formation_fix.cancel"}:
            kw["text"]=self.translate({"formation_fix.preview_game":"Preview in Game","formation_fix.update_zip":"Update from ZIP","formation_fix.cancel":"Cancel"}[ident])
        return self.raw.operator(ident,**kw)

    def prop(self,data,key,**kw):
        group={"FORMATION_Settings":"formation_kit","BrushSettings":"drone_brush"}.get(data.bl_rna.identifier)
        if group:
            field=field_key(group,key)
            prop=data.bl_rna.properties[key]
            text=kw.get("text",prop.name)
            if self.ui=="TH" and text and not kw.get("expand"):
                prefix=next((s for s in ("Depth ","Mirror at ") if text.startswith(s)),None)
                kw["text"]=WORDS.get(text,INFO[field][0])+((" "+text[-1]) if prefix else "")
            if prop.type=="ENUM" and (self.ui,self.doc)!=("EN","EN"):
                data,key=data.id_data.formation_display,self.ui+self.doc+"_"+field
            elif prop.type not in {"ENUM","POINTER"} and self.doc=="TH":
                data,key=data.id_data.formation_display,"doc_"+field
        elif key in {"formation_light","rcsa_light_start_frame","rcsa_light_end_frame"}:
            scene=data if key!="formation_light" else bpy.context.scene
            data,key=scene.formation_display,self.ui+self.doc+"_"+key
            kw["text"]=self.translate(kw.get("text",""))
        elif "text" in kw:
            kw["text"]=self.translate(kw["text"])
        self.raw.prop(data,key,**kw)


def panel(layout,context):
    prefs=settings(context)
    return Layout(layout,prefs.ui_lang,prefs.doc_lang)
