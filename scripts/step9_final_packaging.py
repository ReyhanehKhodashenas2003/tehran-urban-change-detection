import os
import shutil
import json
import datetime

print("--- شروع مرحله 6: بسته‌بندی و مستندسازی نهایی ---")

# 1. ساخت پوشه processed برای تحویل به تسک 4 (اگر وجود نداره)
processed_dir = "processed"
os.makedirs(processed_dir, exist_ok=True)

# کپی کردن فایل‌های نهایی به پوشه processed
files_to_copy = [
    "aligned_Tehran22_S2_2026_July_20m_Harmonized.tif",
    "common_valid_mask.tif",
    "radiometric_config.json"
]

for file in files_to_copy:
    if os.path.exists(file):
        shutil.copy(file, os.path.join(processed_dir, file))
        print(f"✅ فایل {file} به پوشه processed منتقل شد.")
    else:
        print(f"⚠️ فایل {file} پیدا نشد!")

# 2. ساخت فایل manifest.json
print("در حال ساخت فایل manifest برای تسک 4...")
manifest_data = {
    "task": "Task 3 - Radiometric Harmonization Outputs",
    "date_created": datetime.datetime.now().isoformat(),
    "files_provided": {
        "harmonized_image_2026": "aligned_Tehran22_S2_2026_July_20m_Harmonized.tif",
        "common_valid_mask": "common_valid_mask.tif",
        "config_file": "radiometric_config.json"
    },
    "bands_info": {
        "band_order": ["B2", "B3", "B4", "B8", "B11", "B12"],
        "total_bands": 6,
        "scl_layer": "باند هفتم در تصاویر اصلی تسک 2 موجود بوده و در خروجی نهایی حذف شده است."
    },
    "notes_for_task_4": "برای مدل‌سازی، از تصویر Harmonized سال 2026 و ماسک معتبر مشترک استفاده شود. داده‌های سال 2017 به عنوان مرجع دست‌نخورده هستند."
}

with open("manifest.json", "w", encoding="utf-8") as f:
    json.dump(manifest_data, f, ensure_ascii=False, indent=4)
print("✅ فایل manifest.json ساخته شد.")

# 3. تغییر نام draft به نسخه نهایی QA
if os.path.exists("draft_radiometric_QA.md"):
    # اگر فایل مقصد از قبل وجود داره، اول پاکش میکنیم تا با خطا مواجه نشیم
    if os.path.exists("radiometric_QA_report.md"):
        os.remove("radiometric_QA_report.md")
        
    os.rename("draft_radiometric_QA.md", "radiometric_QA_report.md")
    print("✅ فایل draft_radiometric_QA.md به نام نهایی radiometric_QA_report.md تغییر یافت و جایگزین فایل قبلی شد.")
else:
    print("⚠️ فایل draft_radiometric_QA.md یافت نشد. (احتمالاً قبلاً تغییر نام داده شده است)")

print("\n--- پایان مرحله 6 ---")
print("🎉 تمام فایل‌های نهایی برای تحویل به تسک 4 آماده هستند!")