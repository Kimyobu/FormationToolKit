# Formation Toolkit

**สาขาเบตา · 4.2 Beta 7** · [คู่มือ Animation](ADVANCED.md) · [กลับไปที่ main](https://github.com/Kimyobu/FormationToolKit/tree/main)

**ภาษาไทย** · [English](README.en.md)

## 11 Light Effects

ใน Extra FX เปิด **Custom Gradient → Use RCSA Palette** แล้วเลือกแถวจากตัวอย่าง 7 สี การแก้สีจะเปลี่ยน Palette ของ RCSA ด้วย ถ้าต้องการแก้แยก กด **Copy to Set Color** แล้วปิด **Use RCSA Palette** ใช้ **Save as RCSA Palette** เพื่อบันทึกเป็นชุดใหม่

**Flip** กลับทิศสี · **Pick** ลากดูดสีจากหน้าจอ · **Reset** คืนค่าไล่จากดำไปขาว

เลือกโดรนก่อนใช้ **Set Color** และ **RCSA** ทั้งสองส่วนใช้เครื่องมือและค่าร่วมกับ RCSA EDU โดยตรง ส่วน **Extra FX** ใช้สีคู่เดียวกันและช่วง Start/End ร่วมกัน เลือก Selected, All หรือกลุ่ม A/B/C ได้ เปิด Custom Gradient เพื่อใช้ Color Ramp ร่วมกับ RCSA Set Color ทั้ง 7 เอฟเฟกต์ หากยังไม่มีให้กด Create Color Ramp เมื่อปิดตัวเลือกนี้ Rainbow จะใช้สเปกตรัมเดิม

กด Check Lights ก่อน Bake Light Effects ระบบใช้ตำแหน่งเฟรมเริ่มเป็นต้นแบบแล้วเขียนคีย์สีรายเฟรม โดยแทนคีย์ที่ขอบช่วง หากต้องการแทนคีย์สีภายในช่วงด้วยให้เปิด Replace Interior Keys ควรสำรองงานก่อนใช้ ปุ่ม Bloom ทุกแท็บควบคุม RCSA ที่อาจสร้าง Compositor ใหม่

## Find Suggestion
กด **Find Suggestion** เพื่อดูค่าเดิมและค่าที่เสนอ จากนั้นกด **Apply Suggestion** เพื่อเติมในช่องตั้งค่าเท่านั้น ตรวจ Preview แล้วจึงกด Apply หรือ Bake เอง หากเปลี่ยนฉากหรือค่าระหว่างนั้นให้ค้นใหม่

- **09 Model & Animation** คงเอฟเฟกต์ ช่วงเฟรม และ Move Axis เสมอ ปรับ Amplitude บนแกนเดิม ลดรอบเฉพาะกรณีมีไม่ถึง 8 เฟรมต่อรอบ
- **01–05** รักษาต้นแบบและจำนวนโดรน ลองเปลี่ยนระยะห่าง ตรวจเฉพาะรูปปลายทาง
- **07 Fix Timeline** ลองซ่อมทศนิยม จับคู่ใหม่ หรือปรับการหลบก่อนยืดเวลา ค่า Min frames เป็นจำนวนเฟรมขั้นต่ำ ตั้ง 0 เพื่อกลับเป็นอัตโนมัติ ปุ่ม Apply Suggested Timing เดิมเขียนคีย์จริง
- **08 Drone Brush** แนะนำค่าเริ่มต้นสำหรับเส้นถัดไปเท่านั้น **10 LED & Groups** คงจุดเริ่มและหลบคีย์สีภายในช่วง ตรวจคีย์ปลายช่วงก่อนสร้างจริง


Formation Toolkit เป็นส่วนเสริมของ Blender สำหรับออกแบบโชว์โดรนแปรอักษรร่วมกับ RCSA EDU คุณเลือกโดรนบางส่วนมาจัดเป็นรูปใหม่ได้ เช่น ให้โดรนกลุ่มหนึ่งเปลี่ยนจากแถวตรงเป็นวงกลม ขณะที่กลุ่มอื่นยังอยู่ที่เดิม จากนั้นใช้ **Fix Timeline** ตรวจช่วงเปลี่ยนรูป และเปิด **GroundView** เพื่อดูโชว์จากมุมผู้ชม

## รู้จัก RCSA และ RCSA EDU

[RCSA หรือสมาคมกีฬาเครื่องบินจำลองและวิทยุบังคับ](https://www.rcsadrone.com/index_th.php) ส่งเสริมกีฬาเครื่องบินจำลองและวิทยุบังคับ ส่วน **RCSA EDU** เป็นส่วนเสริมสำหรับเรียนรู้การสร้างโดรนจำลองใน Blender การกำหนดสีและการเคลื่อนไหว รวมถึงการตรวจสอบเบื้องต้น

Formation Toolkit เป็นโครงการอิสระที่ทำงานกับโดรนที่สร้างด้วย RCSA EDU จึงต้องติดตั้งและเปิดใช้งานส่วนเสริมทั้งสองตัวแยกกัน โครงการนี้ไม่มีความเกี่ยวข้องอย่างเป็นทางการกับสมาคม

## การติดตั้งบน Windows 64 บิต

คู่มือนี้ใช้ **Blender 5.3** และ [Formation Toolkit v4.1.0](https://github.com/Kimyobu/FormationToolKit/releases/tag/v4.1.0) ในหน้า Releases ให้เลือกไฟล์ทั้งสองจาก **Assets** เก็บไว้เป็น ZIP โดยไม่ต้องแตกไฟล์ และข้ามไฟล์ Source code

### 1. ติดตั้ง Blender

1. เปิด [หน้าดาวน์โหลด Blender](https://www.blender.org/download/) เลือกตัวติดตั้ง Blender 5.3 สำหรับ Windows x64 หากหน้าหลักแสดงรุ่นอื่น ให้ดูที่ [คลังรุ่นของ Blender](https://download.blender.org/release/)
2. เปิดไฟล์ติดตั้ง ทำตามขั้นตอนบนหน้าจอ แล้วเปิด Blender เลือก **File → New → General**

### 2. ติดตั้ง RCSA EDU

1. ดาวน์โหลด [RCSA_UI_Design_V1.zip](https://github.com/Kimyobu/FormationToolKit/releases/download/v4.1.0/RCSA_UI_Design_V1.zip)
2. เปิด **Edit → Preferences → Add-ons** คลิกเมนูลูกศรลงด้านขวาบน แล้วเลือก **Install from Disk…**
3. เลือกไฟล์ ZIP ที่ดาวน์โหลดมาแล้วกดยืนยัน ค้นหา **RCSA UI Design** ในรายการ Add-ons แล้วตรวจว่าติ๊กเปิดใช้งานแล้ว
4. ปิด Preferences เลื่อนเมาส์ไปบนพื้นที่แสดงฉาก **3D Viewport** แล้วกด **N** หากแถบด้านขวายังปิดอยู่ ตรวจว่ามีแท็บ **RCSA Tool**, **Model & Animation** และ **Safety Check**

### 3. ติดตั้ง Formation Toolkit

1. ดาวน์โหลด [FormationToolkit_4.1.0_Windows_x64.zip](https://github.com/Kimyobu/FormationToolKit/releases/download/v4.1.0/FormationToolkit_4.1.0_Windows_x64.zip) ซึ่งรวม GroundView ไว้แล้ว
2. กลับไปที่ **Edit → Preferences → Add-ons → เมนูลูกศรลง → Install from Disk…** เลือก ZIP ของ Toolkit แล้วกดยืนยัน
3. ค้นหา **RCSA Formation Toolkit** แล้วตรวจว่าเปิดใช้งานอยู่ ปิด Preferences แล้วเปิดแถบด้านขวาของ **3D Viewport** หากเห็นแท็บ **Formation** ควบคู่กับ **RCSA Tool** ก็พร้อมเริ่มใช้งาน

## ลองจัดรูปครั้งแรก

1. เปิดฉากทดลอง ใช้ **RCSA Tool** สร้างโดรน แล้วเลือกกลุ่มที่ต้องการจัดรูป
2. เลื่อนไปยังเฟรมที่ต้องการ เปิด **Formation** เลือก **Selected Drones** แล้วเลือกรูปทรง เปิด **Keep Original Center** ไว้หากต้องการให้รูปใหม่อยู่รอบจุดกึ่งกลางเดิมของกลุ่ม
3. กด **Apply** เพื่อบันทึกตำแหน่งในเฟรมนี้ อ่านคำเตือนระยะห่าง แล้วเลื่อนไปอีกเฟรมเพื่อสร้างรูปที่สองด้วยโดรนกลุ่มเดิม
4. เลื่อนหัวอ่านไปอยู่ระหว่างคีย์เฟรมทั้งสอง ใช้ **Preview** ในส่วน **Fix Timeline** เพื่อตรวจผลก่อนแก้ไข แล้วเลือก **Formation → Preview in Game** เพื่อดูภาพรวมใน GroundView

> สำรองไฟล์ก่อนแก้ไขไทม์ไลน์หรืออัปเดตส่วนเสริม **Apply** ตรวจระยะห่างที่เฟรมจัดรูป ส่วน **Fix Timeline** ตรวจเฉพาะช่วงที่เลือก ควรตรวจช่วงข้างเคียงและโชว์ทั้งหมดอีกครั้ง ผลจำลองไม่รับรองความปลอดภัยในการบินจริง

หากไม่เห็นแท็บ ให้ตรวจว่าเมาส์อยู่ใน **3D Viewport** ขณะกด **N** และส่วนเสริมทั้งสองเปิดอยู่ หากเห็นแท็บแต่จัดรูปไม่ได้ ให้ตรวจว่าเลือกโดรนที่สร้างด้วย RCSA EDU แล้ว

## อ่านต่อ

- [คู่มือขั้นสูงและการอัปเดต (อังกฤษ)](ADVANCED.md) รวมวิธีใช้ Smart Timing และฟีเจอร์ทดลอง Animation ในซอร์สโค้ด 4.2 Beta 1 ซึ่งยังไม่มีใน v4.1.0
- [ผลทดสอบประสิทธิภาพและวิธีทดสอบ](BENCHMARK.md) · [ซอร์สโค้ด GroundView](https://github.com/Kimyobu/GroundView)
