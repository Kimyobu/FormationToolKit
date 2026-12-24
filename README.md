# Formation Toolkit · ซอร์ส v4.2.14

**ภาษาไทย** · [English](README.en.md)　|　Blender 5.3 · Windows x64

| ดาวน์โหลดด่วน | ใช้เมื่อไหร่ |
|---|---|
| [**Formation Toolkit 4.2.13 + GroundView ↓**](https://github.com/Kimyobu/FormationToolKit/releases/download/v4.2.13/FormationToolkit_4.2.13_Windows_x64.zip) | ติดตั้งเป็นลำดับที่ 2 หรือใช้ไฟล์นี้อัปเดต Toolkit |
| [**RCSA EDU · RCSA UI Design ↓**](https://github.com/Kimyobu/FormationToolKit/releases/download/v4.1.0/RCSA_UI_Design_V1.zip) | ติดตั้งเป็นลำดับแรกเพื่อสร้างโดรนใน Blender |
| [**GroundView ↗**](https://github.com/Kimyobu/GroundView) | ดูโปรเจกต์จำลองมุมผู้ชม โปรแกรมรวมอยู่ใน Toolkit แล้ว |

[วิธีติดตั้ง](#install) · [แก้ MOTIONS](#motions) · [ลองทำโชว์](#first-show) · [เลือกโมดูล](#modules) · [แก้ปัญหา](#help) · [รุ่นล่าสุดบน GitHub](https://github.com/Kimyobu/FormationToolKit/releases/latest)

## 1. Formation Toolkit ใช้ทำอะไร

Formation Toolkit เป็นส่วนเสริม Blender สำหรับออกแบบโชว์โดรนร่วมกับ RCSA EDU คุณสร้างโดรนใน **RCSA Tool** แล้วใช้ **Formation** จัดเป็นตัวอักษร รูปทรง หรือภาพเคลื่อนไหว กำหนดสีไฟ และตรวจเส้นทางระหว่างรูปขบวนได้ในฉากเดียวกัน

ตัวอย่างเช่น เลือกโดรนเฉพาะแถวหน้าให้เปลี่ยนเป็นวงกลมโดยคงจุดศูนย์กลางเดิม ใช้ **Fix Timeline** ตรวจช่วงเปลี่ยนรูป แล้วกด **Preview in Game** เพื่อเดินดูโชว์ใน GroundView จากตำแหน่งผู้ชม

โครงการนี้พัฒนาโดยอิสระจาก [RCSA](https://www.rcsadrone.com/index_th.php) ส่วนเสริมทั้งสองตัวต้องติดตั้งและเปิดใช้งานแยกกัน

<a id="install"></a>
## 2. วิธีติดตั้งและอัปเดต

| สถานการณ์ | เลือกวิธี |
|---|---|
| เครื่องใหม่ หรือย้ายมาใช้ Blender 5.3 | [ติดตั้งครั้งแรก](#fresh) |
| ใช้รุ่น 4.2.9 ขึ้นไปและเปิด Toolkit ได้ | [อัปเดตจาก GitHub](#online) |
| ใช้รุ่น 4.2.8 หรือเครื่องปลายทางออฟไลน์ | [อัปเดตจาก ZIP](#zip) |
| เปิดส่วนเสริมไม่ได้ หรือเจอข้อความว่าไม่มี MOTIONS | [ถอนการติดตั้งแล้วเริ่ม Blender ใหม่](#motions) |

<a id="fresh"></a>
### 2.1 ติดตั้งครั้งแรก

1. ติดตั้ง [Blender 5.3 สำหรับ Windows x64](https://download.blender.org/release/Blender5.3/) แล้วเปิดโปรแกรม
2. ดาวน์โหลด ZIP สองไฟล์จากตารางด้านบน เก็บไว้ทั้งไฟล์โดยไม่ต้องแตก ZIP หากติดตั้งหลายเครื่อง ให้คัดลอกสองไฟล์นี้ไปที่แต่ละเครื่อง
3. ไปที่ **Edit → Preferences → Add-ons** กดลูกศรมุมขวาบน เลือก **Install from Disk…** แล้วเลือก `RCSA_UI_Design_V1.zip` ค้นหา **RCSA UI Design** และติ๊กเปิดใช้งาน
4. ทำซ้ำด้วย `FormationToolkit_4.2.13_Windows_x64.zip` แล้วเปิด **RCSA Formation Toolkit**
5. ปิด Preferences เลื่อนเมาส์ไปเหนือ **3D Viewport** แล้วกด **N** ถ้าแถบด้านขวาปิดอยู่ เมื่อติดตั้งสำเร็จจะเห็นทั้ง **RCSA Tool** และ **Formation**

> เลือกไฟล์ Windows x64 จากหน้า Releases เท่านั้นสำหรับ Toolkit ไฟล์ **Source code (zip)** และ **Code → Download ZIP** เป็นซอร์สโค้ดซึ่งไม่มี GroundView ที่แพ็กพร้อมใช้ ส่วน `FormationToolkit-update.json` เป็นข้อมูลสำหรับระบบอัปเดต

<a id="online"></a>
### 2.2 อัปเดตจาก GitHub ด้วยตัวเองหรืออัตโนมัติ

บันทึกฉาก หยุดเล่น Timeline และปิด GroundView ก่อนอัปเดต เปิด **Allow Online Access** ใน Preferences ของ Blender แล้วไปที่ **Formation → 12 Setting**

- **อัปเดตทันที** กด **Check for Updates** อ่าน **What's New** แล้วกด **Download & Install** เมื่อพบรุ่นใหม่
- **ตรวจอัตโนมัติ** เปิด **Automatic checks** แล้วเลือก **Check interval** ได้ทุก 15 นาที, 1 ชั่วโมง (ค่าเริ่มต้น), 6 หรือ 24 ชั่วโมง ขณะที่ Blender เปิดอยู่
- **ติดตั้งอัตโนมัติ** เปิด **Auto Install** เพิ่มหากต้องการให้ติดตั้งเมื่อการตรวจอัตโนมัติพบรุ่นใหม่ ค่าเริ่มต้นปิดอยู่ ควรบันทึกงานและกลับไปที่ Object Mode ก่อน
- **ช่องทางอัปเดต** ใช้ **Stable** สำหรับทีม เลือก **Beta** เมื่อต้องการรวมรุ่นทดลอง

GroundView จะอัปเดตพร้อม Toolkit ทุกครั้ง ส่วน RCSA EDU ติดตั้งแยก

<a id="zip"></a>
### 2.3 อัปเดตจาก ZIP หรือออฟไลน์

1. ดาวน์โหลด ZIP ของ Toolkit จาก [หน้า Releases](https://github.com/Kimyobu/FormationToolKit/releases/latest) บนเครื่องที่มีอินเทอร์เน็ต แล้วคัดลอกไปเครื่องปลายทาง
2. บันทึกฉาก หยุดเล่น และปิด GroundView จากนั้นเปิด **Formation → 12 Setting → Update from ZIP** ถ้าใช้รุ่นเก่าที่ไม่มีแท็บ Setting ให้มองหา **Update from ZIP** ในแผง Formation
3. เลือก ZIP ของ Toolkit ยืนยัน แล้วตรวจเลขเวอร์ชันบนแผง Formation หากไม่มีปุ่มนี้ให้ใช้วิธี 2.4

<a id="motions"></a>
### 2.4 ย้ายจากรุ่นเก่าที่ไม่มี MOTIONS หรือเปิดส่วนเสริมไม่ได้

ซอร์สโค้ด 4.2.14 โหลดโมดูลย่อยของ Toolkit ใหม่เมื่อ Blender โหลดแพ็กเกจใหม่หลังติดตั้งทับ เพื่อลดปัญหาโมดูลรุ่นเก่าค้างอยู่ หากยังเปิดไม่ได้ให้ทำตามขั้นตอนด้านล่าง

หากติดตั้งทับรุ่นเก่าแล้วพบข้อความนี้ ให้ถอน Toolkit เดิมและ **ปิด Blender ทุกหน้าต่างก่อนติดตั้งใหม่** วิธีนี้แก้ปัญหาได้จริงบนเครื่องที่พบอาการ

```text
AttributeError: module 'formation_fix_rcsa.selection' has no attribute 'MOTIONS'
```

1. สำรองไฟล์ `.blend` แล้วไปที่ **Edit → Preferences → Add-ons**
2. ค้นหา **RCSA Formation Toolkit** ขยายรายละเอียดแล้วเลือก **Remove** หรือ **Uninstall** เฉพาะ Toolkit เก็บ **RCSA UI Design** ไว้
3. **ปิด Blender ทุกหน้าต่าง แล้วเปิดโปรแกรมใหม่** ขั้นนี้ช่วยล้างโมดูล Python รุ่นเก่าที่อาจค้างอยู่ การปิดแล้วเปิดเครื่องหมายถูกอย่างเดียวอาจไม่พอ
4. ใช้ **Install from Disk…** เลือก ZIP ของ Toolkit จากตารางด้านบน เปิดใช้งาน แล้วตรวจว่าเข้า **Formation → 09 Model & Animation** ได้

<a id="first-show"></a>
## 3. ลองทำโชว์แรกในสองคีย์เฟรม

1. เปิดฉากฝึก สร้างโดรนใน **RCSA Tool** แล้วเลือกกลุ่มที่ต้องการ
2. ที่เฟรม 1 เปิด **Formation → 04 Shapes** เปิด **Selected Drones** และ **Keep Original Center** เลือกวงกลม แล้วกด **Key Selected Drones**
3. ที่เฟรม 121 เลือกโดรนกลุ่มเดิม เปลี่ยนรูปทรง แล้วกด **Key Selected Drones** อีกครั้ง
4. เลื่อนไปเฟรม 60 เปิด **07 Fix Timeline → Preview** อ่านผลระยะห่างและความเร็วก่อนยืนยันการแก้ไข
5. กด **Preview in Game** เพื่อดูจากลานผู้ชมใน GroundView กด **P** เพื่อหยุดหรือเล่นต่อ คลิก **?** เพื่อดูปุ่มควบคุมในเกม

เฟรมเหล่านี้เป็นตัวอย่างฝึกเท่านั้น หากค่าที่ตั้งใช้ไม่ได้ ลอง **Find Suggestion** ในโมดูลที่รองรับ แล้วกด **Apply Suggestion** เพื่อกรอกค่าที่แนะนำ คุณยังตรวจและแก้ค่าได้ก่อนสั่งสร้างรูปจริง

<a id="modules"></a>
## 4. เลือกโมดูลให้ตรงกับงาน

| โมดูล | ใช้ทำอะไร |
|---|---|
| 01 Grid & Text · 02 Lines / XYZ | จัดตาราง แปรอักษร หรือเรียงโดรนตามแนวแกน |
| 03 Image · 04 Shapes · 05 Model | สร้างรูปจากภาพ รูปทรง หรือโมเดล 3 มิติ |
| 06 Check · 07 Fix Timeline | ตรวจรูปขบวนและดูผลการแก้ช่วงเปลี่ยนรูป |
| 08 Drone Brush | เลือก **Plane → View** เพื่อวาดตามมุมมอง กดปุ่ม Backtick ขณะวาดเพื่อเปิด View Pie |
| 09 Model & Animation | ทำคลื่น กระพือปีก หรือเคลื่อนไหวตามแกนที่เลือก |
| 10 LED & Groups · 11 Light Effects | แบ่งกลุ่ม ตั้งสี และสร้างเอฟเฟกต์ไฟ การแก้จานสีร่วมจะมีผลกับ RCSA ด้วย |
| 12 Setting | ตั้งภาษาเมนู **UI Lang** และคำอธิบาย **Doc Lang** แยกกัน รวมถึงจัดการอัปเดต |

<a id="help"></a>
## 5. แก้ปัญหาและตรวจงานก่อนส่ง

| อาการ | สิ่งที่ควรตรวจ |
|---|---|
| ไม่เห็นแท็บ Formation | ตรวจว่าเปิดทั้งสองส่วนเสริมแล้ว วางเมาส์เหนือ 3D Viewport และกด **N** |
| เลือกโดรนแล้วจัดรูปไม่ได้ | ตรวจว่าเป็นโดรนที่สร้างด้วย RCSA EDU และอยู่ในกลุ่มเป้าหมาย |
| เปิดไม่ได้เพราะไม่มี MOTIONS | ทำตาม [ขั้นตอน 2.4](#motions) โดยเฉพาะการเริ่ม Blender ใหม่ |
| GitHub unavailable | ตรวจ **Allow Online Access** และ **12 Setting → Network Diagnostics** ในรุ่น 4.2.13 หากยังไม่ได้ให้ใช้ [ZIP](#zip) |
| ต้องการย้อนรุ่น | ใช้ **Roll Back** เมื่อระบบมีสำเนาก่อนอัปเดต หากไม่มี ให้ใช้ไฟล์จาก [รุ่นก่อนหน้า](https://github.com/Kimyobu/FormationToolKit/releases) ตามวิธี 2.4 |

**ก่อนนำไปใช้งาน** การจัดรูปตรวจระยะที่เฟรมเป้าหมาย ส่วน Fix Timeline ตรวจช่วงที่เลือก ควรตรวจช่วงข้างเคียงและเล่นซ้ำทั้งโชว์ ตรวจข้อกำหนดการแข่งขันจากผู้จัดโดยตรง ผลจำลองไม่รับรองความปลอดภัยในการบินจริง

[คู่มือขั้นสูง](ADVANCED.md) · [ผลทดสอบประสิทธิภาพ](BENCHMARK.md) · [ผลทดสอบ Auto Update](UPDATE_BENCHMARK.md) · [ความปลอดภัย](SECURITY.md)
