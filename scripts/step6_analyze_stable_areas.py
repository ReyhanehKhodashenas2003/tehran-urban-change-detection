import rasterio
import numpy as np
import pandas as pd
import geopandas as gpd

print("در حال تحلیل نوع کاربری نواحی پایدار...")

# خواندن داده‌ها
gdf = gpd.read_file("stable_areas.gpkg")
img_2017_path = "aligned_Tehran22_S2_2017_July_20m_AllBands.tif"

with rasterio.open(img_2017_path) as src:
    # خواندن باندهای لازم برای NDBI و NDVI
    # باند 4=NIR, باند 3=Red, باند 5=SWIR1 (با توجه به ترتیب: B2, B3, B4, B8, B11, B12)
    img = src.read([4, 3, 5]).astype(np.float32)
    transform = src.transform

# محاسبه شاخص‌ها برای کل تصویر
ndvi = (img[0] - img[1]) / (img[0] + img[1] + 1e-6)
ndbi = (img[2] - img[0]) / (img[2] + img[0] + 1e-6)

# تحلیل مرکز هر پلیگون
analysis_results = []

for idx, row in gdf.iterrows():
    # پیدا کردن مرکز پلیگون
    centroid = row.geometry.centroid
    col, row_pix = ~transform * (centroid.x, centroid.y)
    col, row_pix = int(col), int(row_pix)
    
    if 0 <= row_pix < ndvi.shape[0] and 0 <= col < ndvi.shape[1]:
        ndvi_val = ndvi[row_pix, col]
        ndbi_val = ndbi[row_pix, col]
        
        # دسته‌بندی بر اساس شاخص‌ها
        if ndbi_val > 0.1:
            land_cover = "سطوح مصنوعی / ساخت‌وساز"
        elif ndvi_val > 0.2:
            land_cover = "پوشش گیاهی (احتمالاً باغ)"
        else:
            land_cover = "خاک بایر / زمین بدون پوشش"
            
        analysis_results.append({
            "geometry": row.geometry,
            "mean_delta_ndvi": row.mean_delta_ndvi,
            "ndvi_2017": ndvi_val,
            "ndbi_2017": ndbi_val,
            "land_cover": land_cover
        })

# ذخیره تحلیل جدید
gdf_analyzed = gpd.GeoDataFrame(analysis_results, crs=gdf.crs)
gdf_analyzed.to_file("stable_areas_analyzed.gpkg", driver="GPKG")

# به‌روزرسانی گزارش
report_text = f"""# گزارش انتخاب و تحلیل نواحی پایدار (Stable Area Selection)

## 1. روش‌شناسی
- **شاخص تغییر اولیه:** تفاضل مطلق NDVI بین سال‌های ۲۰۱۷ و ۲۰۲۶.
- **شبکه‌بندی:** تصویر به پنجره‌های 10x10 پیکسلی تقسیم شد.
- **آستانه پایداری:** میانگین تفاضل NDVI کمتر از 0.05.
- **تحلیل تکمیلی:** بررسی شاخص‌های NDVI و NDBI در سال ۲۰۱۷ برای تشخیص نوع کاربری.

## 2. نتایج
- **تعداد کل نواحی پایدار:** {len(gdf_analyzed)} ناحیه.
- **تفکیک کاربری:**
  - سطوح مصنوعی / ساخت‌وساز: {sum(gdf_analyzed['land_cover'] == 'سطوح مصنوعی / ساخت‌وساز')} ناحیه
  - پوشش گیاهی (احتمالاً باغ): {sum(gdf_analyzed['land_cover'] == 'پوشش گیاهی (احتمالاً باغ)')} ناحیه
  - خاک بایر / زمین بدون پوشش: {sum(gdf_analyzed['land_cover'] == 'خاک بایر / زمین بدون پوشش')} ناحیه

## 3. توصیه‌ها برای تیم (رضا و فرهاد)
- نواحی با کاربری **«سطوح مصنوعی / ساخت‌وساز»** بهترین گزینه برای کالیبراسیون رادیومتریک هستند (زیرا تغییرات فصلی ندارند).
- نواحی با کاربری **«پوشش گیاهی»** باید با احتیاط استفاده شوند، زیرا ممکن است تغییرات فصلی (برگ‌ریزان یا رشد) در آن‌ها وجود داشته باشد.
- فایل `stable_areas_analyzed.gpkg` شامل هندسه، شاخص‌ها و برچسب کاربری هر ناحیه است.

## 4. محدودیت‌ها
- تحلیل صرفاً بر اساس مقادیر پیکسلی سال ۲۰۱۷ انجام شده و ممکن است نیاز به بازدید میدانی یا بررسی چشمی توسط رضا داشته باشد.
"""

with open("stable_area_selection.md", "w", encoding="utf-8") as f:
    f.write(report_text)

print(f"✅ تحلیل انجام شد. فایل stable_areas_analyzed.gpkg ذخیره شد.")
print("✅ گزارش stable_area_selection.md به‌روزرسانی شد.")