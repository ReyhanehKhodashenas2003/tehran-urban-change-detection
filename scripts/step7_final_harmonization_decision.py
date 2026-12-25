import rasterio
import numpy as np
import pandas as pd
import json
import datetime
import os

print("--- شروع پردازش نهایی و تصمیم‌گیری (مرحله 4) ---")

# تنظیمات فایل لاگ
log_file = "processing_log.txt"
def write_log(message):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] {message}\n")
    print(message)

# پاک کردن لاگ قبلی اگر وجود داره
if os.path.exists(log_file):
    os.remove(log_file)

write_log("شروع اجرای مرحله نهایی پردازش رادیومتریک.")
write_log("ابزارهای استفاده شده: Python, rasterio, numpy, pandas")

# خواندن داده‌ها
img_2017_path = "aligned_Tehran22_S2_2017_July_20m_AllBands.tif"
img_2026_path = "aligned_Tehran22_S2_2026_July_20m_AllBands.tif"
img_2026_harmonized_path = "aligned_Tehran22_S2_2026_July_20m_Harmonized.tif"
mask_path = "common_valid_mask.tif"

with rasterio.open(mask_path) as src:
    valid_mask = src.read(1).astype(bool)

with rasterio.open(img_2017_path) as src:
    img_2017 = src.read(list(range(1, 7))).astype(np.float32)

with rasterio.open(img_2026_path) as src:
    img_2026_raw = src.read(list(range(1, 7))).astype(np.float32)

with rasterio.open(img_2026_harmonized_path) as src:
    img_2026_harm = src.read().astype(np.float32)

# ارزیابی کیفیت (محاسبه RMSE و MAE بین 2017 و 2026)
# ما فرض می‌کنیم که نواحی پایدار (PIF) نباید تغییر زیادی داشته باشن
# برای سادگی، کل ماسک رو در نظر می‌گیریم و اختلاف میانگین‌ها رو می‌سنجیم

write_log("در حال ارزیابی کیفیت قبل و بعد از نرمال‌سازی...")

def calculate_difference(img1, img2):
    # محاسبه اختلاف مطلق میانگین‌ها برای هر باند
    diffs = []
    for i in range(6):
        valid_1 = img1[i][valid_mask]
        valid_2 = img2[i][valid_mask]
        
        # حذف NaN
        valid_1 = valid_1[np.isfinite(valid_1)]
        valid_2 = valid_2[np.isfinite(valid_2)]
        
        diff = abs(np.mean(valid_1) - np.mean(valid_2))
        diffs.append(diff)
    return np.mean(diffs) # میانگین اختلاف در همه باندها

diff_before = calculate_difference(img_2017, img_2026_raw)
diff_after = calculate_difference(img_2017, img_2026_harm)

write_log(f"اختلاف میانگین قبل از نرمال‌سازی: {diff_before:.5f}")
write_log(f"اختلاف میانگین بعد از نرمال‌سازی: {diff_after:.5f}")

# تصمیم‌گیری
if diff_after < diff_before:
    decision = "اعمال نرمال‌سازی (Harmonization Applied)"
    final_image = img_2026_harm
    final_filename = "aligned_Tehran22_S2_2026_July_20m_Harmonized.tif"
    write_log("✅ نتیجه: نرمال‌سازی کیفیت را بهبود داد. نسخه Harmonized انتخاب شد.")
else:
    decision = "عدم اعمال نرمال‌سازی (Baseline Chosen)"
    final_image = img_2026_raw
    final_filename = "aligned_Tehran22_S2_2026_July_20m_AllBands.tif"
    write_log("⚠️ نتیجه: نرمال‌سازی کیفیت را بهبود نداد. نسخه اصلی (بدون اصلاح) انتخاب شد.")

# ذخیره فایل کانفیگ JSON
config_data = {
    "reference_image": img_2017_path,
    "target_image": img_2026_path,
    "harmonized_image": final_filename,
    "mask_used": mask_path,
    "decision": decision,
    "metrics": {
        "mean_diff_before": float(diff_before),
        "mean_diff_after": float(diff_after)
    },
    "parameters": {
        "method": "Linear Regression",
        "bands_corrected": ["B2", "B3", "B4", "B8", "B11", "B12"],
        "scl_invalid_classes": [0, 1, 3, 8, 9, 10, 11]
    },
    "timestamp": datetime.datetime.now().isoformat()
}

with open("radiometric_config.json", "w", encoding="utf-8") as f:
    json.dump(config_data, f, ensure_ascii=False, indent=4)

write_log("فایل radiometric_config.json ذخیره شد.")

# کپی کردن کد نهایی به عنوان فایل اصلی پروژه
# (ما کد step3 رو به عنوان کد اصلی کپی می‌کنیم)
import shutil
if os.path.exists("step3_harmonization.py"):
    shutil.copy("step3_harmonization.py", "radiometric_harmonization.py")
    write_log("فایل radiometric_harmonization.py تولید شد.")

write_log("--- پایان پردازش ---")