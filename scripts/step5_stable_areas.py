import rasterio
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import box
import os

print("در حال بارگذاری داده‌ها برای استخراج نواحی پایدار...")

# خواندن مسیرها
img_2017_path = "aligned_Tehran22_S2_2017_July_20m_AllBands.tif"
img_2026_path = "aligned_Tehran22_S2_2026_July_20m_AllBands.tif"
mask_path = "common_valid_mask.tif"

with rasterio.open(mask_path) as src:
    valid_mask = src.read(1).astype(bool)
    transform = src.transform
    crs = src.crs

with rasterio.open(img_2017_path) as src:
    img_2017 = src.read([4, 3, 2]).astype(np.float32) # NIR, Red, Green (برای محاسبه NDVI)

with rasterio.open(img_2026_path) as src:
    img_2026 = src.read([4, 3, 2]).astype(np.float32)

# محاسبه NDVI برای هر دو سال
ndvi_2017 = (img_2017[0] - img_2017[1]) / (img_2017[0] + img_2017[1] + 1e-6)
ndvi_2026 = (img_2026[0] - img_2026[1]) / (img_2026[0] + img_2026[1] + 1e-6)

# محاسبه تفاضل مطلق NDVI (شاخص تغییر)
delta_ndvi = np.abs(ndvi_2017 - ndvi_2026)

# ایجاد شبکه‌های 10x10 پیکسلی
window_size = 10
rows, cols = delta_ndvi.shape
stable_polygons = []
report_data = []

print("در حال بررسی شبکه‌های 10x10 پیکسلی...")

# حرکت در تصویر و محاسبه میانگین تغییرات در هر شبکه
for i in range(0, rows, window_size):
    for j in range(0, cols, window_size):
        # استخراج پنجره
        window_delta = delta_ndvi[i:i+window_size, j:j+window_size]
        window_mask = valid_mask[i:i+window_size, j:j+window_size]
        
        # فقط پیکسل‌های معتبر
        valid_deltas = window_delta[window_mask]
        
        if len(valid_deltas) > (window_size * window_size * 0.5): # حداقل 50% پیکسل معتبر باشه
            mean_delta = np.mean(valid_deltas)
            
            # اگر تغییر NDVI کمتر از 0.05 بود، یعنی ناحیه پایدار است
            if mean_delta < 0.05:
                # ساخت پلیگون مکانی
                x_min, y_min = transform * (j, i)
                x_max, y_max = transform * (j + window_size, i + window_size)
                poly = box(x_min, y_min, x_max, y_max)
                stable_polygons.append(poly)
                report_data.append({"row": i, "col": j, "mean_delta_ndvi": mean_delta})

print(f"تعداد نواحی پایدار پیدا شده: {len(stable_polygons)}")

# ذخیره به صورت فایل GeoPackage
if len(stable_polygons) > 0:
    gdf = gpd.GeoDataFrame(report_data, geometry=stable_polygons, crs=crs)
    gdf.to_file("stable_areas.gpkg", driver="GPKG")
    print("✅ فایل stable_areas.gpkg با موفقیت ذخیره شد.")

# تولید گزارش مارک‌داون
report_text = f"""# گزارش انتخاب نواحی پایدار (Stable Area Selection)

## 1. روش‌شناسی
- **شاخص تغییر:** تفاضل مطلق NDVI بین سال‌های ۲۰۱۷ و ۲۰۲۶.
- **شبکه‌بندی:** تصویر به پنجره‌های {window_size}x{window_size} پیکسلی تقسیم شد.
- **آستانه پایداری:** میانگین تفاضل NDVI کمتر از 0.05 (نواحی که تغییرات پوشش گیاهی بسیار کمی داشتند).

## 2. نتایج
- **تعداد کل نواحی پایدار:** {len(stable_polygons)} ناحیه.
- فایل خروجی: `stable_areas.gpkg`

## 3. تحلیل و محدودیت‌ها
- این نواحی برای کالیبراسیون مستقل (توسط رضا) استفاده می‌شوند.
- *نکته:* نواحی پایدار انتخاب‌شده شامل زمین‌های بایر یا سازه‌های بتنی هستند که تغییرات فصلی کمی دارند. بررسی بصری توسط رضا برای تأیید نهایی الزامی است.
"""

with open("stable_area_selection.md", "w", encoding="utf-8") as f:
    f.write(report_text)
    
print("✅ فایل stable_area_selection.md با موفقیت ذخیره شد.")