import rasterio
import numpy as np
import pandas as pd
import yaml

# 1. خواندن تنظیمات
with open("config.yaml", "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

paths = config['paths']
bands = config['bands']
scl_band_idx = config['scl_band_index']
invalid_scl = config['scl_invalid_classes']

def process_image(img_path, year):
    print(f"\n--- در حال پردازش سال {year} ---")
    with rasterio.open(img_path) as src:
        total_bands = src.count
        print(f"تعداد باندهای موجود در فایل: {total_bands}")
        
        # بررسی وجود باند SCL
        if total_bands < scl_band_idx:
            print(f"⚠️ هشدار: فایل {year} فقط {total_bands} باند داره. لایه SCL توش نیست!")
            scl = None
        else:
            print(f"✅ لایه SCL به عنوان باند {scl_band_idx} پیدا شد.")
            scl = src.read(scl_band_idx)
            
        # خواندن 6 باند اول (بازتاب)
        img = src.read(list(range(1, 7))).astype(np.float32)
        nodata_val = src.nodata
        profile = src.profile.copy()
        
    # ساخت ماسک معتبر
    if nodata_val is not None:
        valid_mask = (img[0] != nodata_val) & (~np.isnan(img[0]))
    else:
        valid_mask = ~np.isnan(img[0])
        
    # اعمال ماسک SCL در صورت وجود
    if scl is not None:
        for bad_class in invalid_scl:
            valid_mask = valid_mask & (scl != bad_class)

    # محاسبه آمار
    stats_list = []
    for i, band_name in enumerate(bands):
        band_data = img[i]
        valid_pixels = band_data[valid_mask]
        
        if len(valid_pixels) > 0:
            stats = {
                "Year": year,
                "Band": band_name,
                "Min": float(np.min(valid_pixels)),
                "Max": float(np.max(valid_pixels)),
                "Mean": float(np.mean(valid_pixels)),
                "Median": float(np.median(valid_pixels)),
                "Std": float(np.std(valid_pixels)),
                "Invalid_Percent": float((1 - (len(valid_pixels) / valid_mask.size)) * 100)
            }
        else:
            stats = {"Year": year, "Band": band_name, "Min": np.nan, "Max": np.nan, "Mean": np.nan, "Median": np.nan, "Std": np.nan, "Invalid_Percent": 100}
            
        stats_list.append(stats)
        
    return stats_list, valid_mask, profile

# اجرای کد
stats_2017, mask_2017, profile = process_image(paths['img_2017'], 2017)
stats_2026, mask_2026, _ = process_image(paths['img_2026'], 2026)

# ساخت ماسک مشترک
print("\n--- ساخت ماسک مشترک (Common Valid Mask) ---")
common_mask = mask_2017 & mask_2026
print(f"تعداد پیکسل‌های معتبر در ماسک مشترک: {np.sum(common_mask)}")

# ذخیره فایل ماسک
profile.update(dtype=rasterio.uint8, count=1, nodata=0)
with rasterio.open("common_valid_mask.tif", "w", **profile) as dst:
    dst.write(common_mask.astype(np.uint8), 1)

# ذخیره آمار در CSV
df_final = pd.DataFrame(stats_2017 + stats_2026)
df_final.to_csv("band_stats_raw.csv", index=False)

print("\n✅ فایل band_stats_raw.csv با موفقیت ساخته شد.")
print("✅ فایل common_valid_mask.tif با موفقیت ساخته شد.")