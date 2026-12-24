# ผลทดสอบ Auto Update 4.2.13

ทดสอบกับ Python ของ Blender 5.3 บน Windows โดยสลับลำดับรุ่นในแต่ละรอบ ใช้ Stable ตรวจ GitHub ที่มี v4.2.12 เป็น Latest รวมเวลารอลองใหม่ การจับเวลาใช้เฉพาะส่วนตรวจรุ่น ไม่รวมติดตั้ง ตัวทดสอบใช้ข้อมูลรุ่นก่อนหน้าระหว่างรอบสำหรับ ETag ใน 4.2.13

| รอบ | 4.2.12 (วินาที) | 4.2.13 (วินาที) |
|---|---:|---:|
| 1 | 26.60 | 10.57 |
| 2 | 0.63 | 0.17 |
| 3 | 0.54 | 56.34 |
| 4 | 28.08 | 10.43 |
| 5 | 3.40 | 10.32 |
| 6 | 0.39 | 10.30 |

| ตัวชี้วัด | 4.2.12 | 4.2.13 |
|---|---:|---:|
| สำเร็จ | 6/6 | 6/6 |
| มัธยฐาน | 2.02 | 10.38 |
| เฉลี่ย | 9.94 | 16.36 |

4.2.13 พบ API timeout 5 รอบ โดย curl ช่วยได้ 4 รอบ และอีก 1 รอบใช้ JSON สำรอง การรอ timeout ก่อนสลับช่องทางเพิ่มเวลาตรวจได้ ตัวอย่างเล็กและเครือข่ายเปลี่ยนระหว่างรอบ จึงยังสรุปไม่ได้ว่ารุ่นใหม่เสถียรกว่าในภาพรวม

## จำลองเหตุขัดข้องตั้งแต่ตรวจรุ่นถึงตรวจ ZIP

| สถานการณ์ | 4.2.12 | 4.2.13 |
|---|---|---|
| ปกติ | ผ่าน | ผ่าน |
| API ใช้ไม่ได้ | ผ่าน | ผ่าน |
| urllib ขัดข้อง แต่ curl ใช้ได้ | หยุด | ผ่าน |
| github.com ขัดข้อง แต่ API และเซิร์ฟเวอร์ไฟล์ทำงาน | หยุด | ผ่าน |
| SHA-256 ผิด | ปฏิเสธ | ปฏิเสธ |

ทดสอบแยกด้วย curl บนไฟล์จริง v4.2.12 ได้ครบ 38,815,654 ไบต์ใน 15.49 วินาทีรวมการลองใหม่ 1 ครั้ง SHA-256 ตรงกัน การอัปเกรดจาก ZIP ทดสอบใน Blender 5.3.1 โปรไฟล์แยก และจำลองการส่งไฟล์สำหรับ Auto Install

รัน python tests/bench_updater.py จากราก Git repository ที่มี commit 674387f เพิ่ม --live เพื่อเรียก GitHub จริง

## บันทึกการตรวจรุ่น

```
1 old4212 26.6 v4.2.12 ['Checking GitHub (1/4)', 'Checking backup release information']
1 release_client 10.57 v4.2.12 ['GitHub API (1/4)', 'API: timeout', 'Trying Windows curl']
2 release_client 0.17 v4.2.12 ['GitHub API (1/4)']
2 old4212 0.63 v4.2.12 ['Checking GitHub (1/4)']
3 old4212 0.54 v4.2.12 ['Checking GitHub (1/4)']
3 release_client 56.34 v4.2.12 ['GitHub API (1/4)', 'API: timeout', 'Trying Windows curl', 'Checking GitHub JSON backup']
4 release_client 10.43 v4.2.12 ['GitHub API (1/4)', 'API: timeout', 'Trying Windows curl']
4 old4212 28.08 v4.2.12 ['Checking GitHub (1/4)', 'Checking backup release information']
5 old4212 3.4 v4.2.12 ['Checking GitHub (1/4)']
5 release_client 10.32 v4.2.12 ['GitHub API (1/4)', 'API: timeout', 'Trying Windows curl']
6 release_client 10.3 v4.2.12 ['GitHub API (1/4)', 'API: timeout', 'Trying Windows curl']
6 old4212 0.39 v4.2.12 ['Checking GitHub (1/4)']
```
