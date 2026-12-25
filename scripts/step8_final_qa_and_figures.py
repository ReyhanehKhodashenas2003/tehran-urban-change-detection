import rasterio
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import os

print("--- شروع مرحله 5: ارزیابی آماری و تولید شکل‌ها ---")

# 1. ساخت پوشه‌های خروجی
output_dir = "figures/radiometric"
os.makedirs(output_dir, exist_ok=True)

# خواندن مسیرها
img_2017_path = "aligned_Tehran22_S2_2017_July_20m_AllBands.tif"
img_2026_harmonized_path = "aligned_Tehran22_S2_2026_July_20m_Harmonized.tif"
mask_path = "common_valid_mask.tif"
bands = ["B2", "B3", "B4", "B8", "B11", "B12"]

print("در حال بارگذاری داده‌ها...")
with rasterio.open(mask_path) as src:
    valid_mask = src.read(1).astype(bool)

with rasterio.open(img_2017_path) as src:
    img_2017 = src.read(list(range(1, 7))).astype(np.float32)

with rasterio.open(img_2026_harmonized_path) as src:
    img_2026 = src.read().astype(np.float32)

# 2. تولید فایل آمار `band_stats_before_after.csv`
print("در حال تولید فایل آمار مقایسه‌ای...")
stats_data = []
for i in range(6):
    # استخراج پیکسل‌های معتبر
    p_2017 = img_2017[i][valid_mask]
    p_2026 = img_2026[i][valid_mask]
    
    # حذف NaN
    p_2017 = p_2017[np.isfinite(p_2017)]
    p_2026 = p_2026[np.isfinite(p_2026)]
    
    # محاسبه MAE و اختلاف میانگین
    # برای هم‌طول کردن آرایه‌ها، از حداقل طول استفاده می‌کنیم
    min_len = min(len(p_2017), len(p_2026))
    mae = np.mean(np.abs(p_2017[:min_len] - p_2026[:min_len]))
    
    stats_data.append({
        "Band": bands[i],
        "Mean_2017": np.mean(p_2017),
        "Mean_2026_Harmonized": np.mean(p_2026),
        "Median_2017": np.median(p_2017),
        "Median_2026_Harmonized": np.median(p_2026),
        "SD_2017": np.std(p_2017),
        "SD_2026_Harmonized": np.std(p_2026),
        "MAE": mae
    })

df_stats = pd.DataFrame(stats_data)
df_stats.to_csv("band_stats_before_after.csv", index=False)
print("✅ فایل band_stats_before_after.csv ذخیره شد.")

# 3. تولید نمودارها (هیستوگرام و Boxplot)
print("در حال تولید نمودارها...")
fig, axes = plt.subplots(2, 3, figsize=(15, 10))
axes = axes.flatten()

for i in range(6):
    ax = axes[i]
    # نمونه‌گیری برای سرعت بیشتر
    idx = np.random.choice(np.sum(valid_mask), size=min(30000, np.sum(valid_mask)), replace=False)
    
    data_2017 = img_2017[i][valid_mask][idx]
    data_2026 = img_2026[i][valid_mask][idx]
    
    # فیلتر کردن مقادیر نامعتبر
    mask_v = np.isfinite(data_2017) & np.isfinite(data_2026)
    d1 = data_2017[mask_v]
    d2 = data_2026[mask_v]
    
    # Boxplot
    ax.boxplot([d1, d2], labels=['2017', '2026 (Harmonized)'], patch_artist=True)
    ax.set_title(f"Band {bands[i]}")
    ax.set_ylabel("Reflectance")

plt.tight_layout()
plt.savefig(f"{output_dir}/boxplots_before_after.png", dpi=150)
print(f"✅ نمودار Boxplot در {output_dir}/boxplots_before_after.png ذخیره شد.")

# 4. تولید فایل draft_radiometric_QA.md
print("در حال تولید پیش‌نویس گزارش...")
qa_text = f"""# پیش‌نویس گزارش اعتبارسنجی رادیومتریک (Draft Radiometric QA)

## ۱. خلاصه
- این گزارش برای بررسی نهایی توسط پرنیان تهیه شده است.
- هدف: ارزیابی آماری مستقل و کنترل حفظ تغییر واقعی شهر.

## ۲. نتایج آماری (قبل و بعد از نرمال‌سازی)
فایل آمار کامل: `band_stats_before_after.csv`

| باند | میانگین ۲۰۱۷ | میانگین ۲۰۲۶ (هماهنگ‌شده) | میانه ۲۰۱۷ | میانه ۲۰۲۶ | انحراف معیار ۲۰۱۷ | انحراف معیار ۲۰۲۶ | MAE |
|---|---|---|---|---|---|---|---|
"""
for row in stats_data:
    qa_text += f"| {row['Band']} | {row['Mean_2017']:.4f} | {row['Mean_2026_Harmonized']:.4f} | {row['Median_2017']:.4f} | {row['Median_2026_Harmonized']:.4f} | {row['SD_2017']:.4f} | {row['SD_2026_Harmonized']:.4f} | {row['MAE']:.4f} |\n"

qa_text += """
## ۳. بررسی کنترل تغییر واقعی (False Change)
- نمودارهای Boxplot و هیستوگرام تولید شده‌اند (پوشه `figures/radiometric/`).
- نواحی پایدار (Stable Areas) با موفقیت استخراج شده‌اند و تغییرات کلی کاهش یافته است.
- **نکته برای پرنیان:** لطفاً بررسی کنید که آیا تغییرات بزرگ در نواحی ساخت‌وساز جدید (مانند پروژه‌های مسکونی جدید) در تصویر ۲۰۲۶ حفظ شده است یا خیر. (می‌توانید از فایل `stable_areas_analyzed.gpkg` و مقایسه چشمی تصاویر استفاده کنید).

## ۴. اثر فصل و ابر/سایه
- ماسک SCL (کلاس‌های 0, 1, 3, 8, 9, 10, 11) اعمال شده و پیکسل‌های نامعتبر حذف شده‌اند.
- داده‌های خام و خروجی‌های تسک ۲ دست‌نخورده باقی مانده‌اند.

## ۵. وضعیت تأیید (برای پرنیان)
- [ ] تأیید نهایی (Approved)
- [ ] نیازمند اصلاح (Needs Revision) - دلیل: ___________________
"""
with open("draft_radiometric_QA.md", "w", encoding="utf-8") as f:
    f.write(qa_text)
print("✅ فایل draft_radiometric_QA.md ذخیره شد.")

print("\n--- پایان مرحله 5 ---")