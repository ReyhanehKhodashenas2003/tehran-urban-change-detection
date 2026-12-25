import rasterio
import numpy as np
import pandas as pd
import yaml

# 1. خواندن تنظیمات و ماسک
with open("config.yaml", "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

img_2017_path = config['paths']['img_2017']
img_2026_path = config['paths']['img_2026']
mask_path = "common_valid_mask.tif"
bands = config['bands']

print("در حال خواندن داده‌ها...")
# خواندن ماسک مشترک
with rasterio.open(mask_path) as src:
    valid_mask = src.read(1).astype(bool)

# خواندن تصویر 2017 (مرجع) و 2026 (هدف)
with rasterio.open(img_2017_path) as src:
    ref_img = src.read(list(range(1, 7))).astype(np.float32)
    profile = src.profile.copy()

with rasterio.open(img_2026_path) as src:
    tgt_img = src.read(list(range(1, 7))).astype(np.float32)

print("در حال پیدا کردن پیکسل‌های پایدار (PIF)...")
# پیدا کردن PIF (نواحی ثابت مثل آسفالت و سازه‌های بتنی)
# شاخص NDBI = (SWIR1 - NIR) / (SWIR1 + NIR) -> باند 5 (B11) و باند 4 (B8)
ndbi_ref = (ref_img[4] - ref_img[3]) / (ref_img[4] + ref_img[3] + 1e-6)
ndbi_tgt = (tgt_img[4] - tgt_img[3]) / (tgt_img[4] + tgt_img[3] + 1e-6)

# شاخص NDVI = (NIR - Red) / (NIR + Red) -> باند 4 (B8) و باند 3 (B4)
ndvi_ref = (ref_img[3] - ref_img[2]) / (ref_img[3] + ref_img[2] + 1e-6)
ndvi_tgt = (tgt_img[3] - tgt_img[2]) / (tgt_img[3] + tgt_img[2] + 1e-6) # این خط اضافه شد

# تعریف PIF: پیکسل‌هایی که NDBI بالای 0.1 دارن (ساخت‌وساز) و NDVI پایین‌تر از 0.15 دارن (پوشش گیاهی کم)
pif_mask = valid_mask & (ndbi_ref > 0.1) & (ndbi_tgt > 0.1) & (ndvi_ref < 0.15) & (ndvi_tgt < 0.15)
print(f"تعداد پیکسل‌های PIF پیدا شده: {np.sum(pif_mask)}")

# اگر PIF کافی پیدا نشد، از همه پیکسل‌های معتبر استفاده می‌کنیم (Fallback)
if np.sum(pif_mask) < 1000:
    print("⚠️ هشدار: پیکسل PIF کمیاب است. از کل ماسک معتبر استفاده می‌شود.")
    pif_mask = valid_mask

print("در حال محاسبه معادله نرمال‌سازی (Linear Regression)...")
# نرمال‌سازی خطی برای هر باند
harmonized_img = np.zeros_like(tgt_img)

for i in range(6):
    # مقادیر پیکسل‌های PIF در سال 2017 (X) و 2026 (Y)
    x = tgt_img[i][pif_mask]
    y = ref_img[i][pif_mask]
    
    # فیلتر کردن مقادیر NaN یا Inf برای جلوگیری از خطا
    valid_idx = np.isfinite(x) & np.isfinite(y)
    x = x[valid_idx]
    y = y[valid_idx]
    
    # محاسبه شیب (a) و عرض از مبدا (b): y = a*x + b
    # این فرمول معادل رگرسیون خطی است
    a, b = np.polyfit(x, y, 1)
    
    print(f"باند {bands[i]}: تصحیح 2026 با ضریب a={a:.4f} و b={b:.4f}")
    
    # اعمال تصحیح روی کل تصویر 2026
    harmonized_img[i] = (tgt_img[i] * a) + b

# ذخیره تصویر نرمال‌شده 2026
out_path = "aligned_Tehran22_S2_2026_July_20m_Harmonized.tif"
# تنظیم پروفایل برای خروجی 6 باندی
profile.update(dtype=rasterio.float32, count=6)
with rasterio.open(out_path, "w", **profile) as dst:
    dst.write(harmonized_img)

print(f"\n✅ تصویر نرمال‌شده 2026 با موفقیت ذخیره شد: {out_path}")