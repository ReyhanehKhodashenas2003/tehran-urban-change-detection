import rasterio
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import os

# خواندن مسیرها
img_2017_path = "aligned_Tehran22_S2_2017_July_20m_AllBands.tif"
img_2026_path = "aligned_Tehran22_S2_2026_July_20m_AllBands.tif"
img_2026_harmonized_path = "aligned_Tehran22_S2_2026_July_20m_Harmonized.tif"
mask_path = "common_valid_mask.tif"
bands = ["B2", "B3", "B4", "B8", "B11", "B12"]

print("در حال بارگذاری تصاویر برای اعتبارسنجی...")
with rasterio.open(mask_path) as src:
    valid_mask = src.read(1).astype(bool)

with rasterio.open(img_2017_path) as src:
    img_2017 = src.read(list(range(1, 7))).astype(np.float32)

with rasterio.open(img_2026_path) as src:
    img_2026 = src.read(list(range(1, 7))).astype(np.float32)

with rasterio.open(img_2026_harmonized_path) as src:
    img_2026_harmonized = src.read().astype(np.float32)

# 1. تولید گزارش آماری قبل و بعد
print("در حال محاسبه آمار قبل و بعد از نرمال‌سازی...")
stats_list = []

for i in range(6):
    # داده‌های قبل از نرمال‌سازی
    pixels_2017 = img_2017[i][valid_mask]
    pixels_2026_raw = img_2026[i][valid_mask]
    
    # داده‌های بعد از نرمال‌سازی
    pixels_2026_harm = img_2026_harmonized[i][valid_mask]
    
    # فیلتر کردن NaN
    valid_2017 = pixels_2017[np.isfinite(pixels_2017)]
    valid_2026_raw = pixels_2026_raw[np.isfinite(pixels_2026_raw)]
    valid_2026_harm = pixels_2026_harm[np.isfinite(pixels_2026_harm)]
    
    # محاسبه تفاضل میانگین‌ها (که با نرمال‌سازی باید کمتر بشه)
    mean_diff_raw = abs(np.mean(valid_2017) - np.mean(valid_2026_raw))
    mean_diff_harm = abs(np.mean(valid_2017) - np.mean(valid_2026_harm))
    
    stats_list.append({
        "Band": bands[i],
        "Mean_2017": np.mean(valid_2017),
        "Mean_2026_Raw": np.mean(valid_2026_raw),
        "Mean_2026_Harmonized": np.mean(valid_2026_harm),
        "Mean_Diff_Before": mean_diff_raw,
        "Mean_Diff_After": mean_diff_harm
    })

df_stats = pd.DataFrame(stats_list)
df_stats.to_csv("band_stats_harmonized.csv", index=False)
print("✅ فایل band_stats_harmonized.csv ساخته شد.")

# 2. تولید نمودارها
print("در حال تولید نمودارها...")
os.makedirs("outputs/figures", exist_ok=True)

fig, axes = plt.subplots(2, 3, figsize=(15, 8))
axes = axes.flatten()

for i in range(6):
    ax = axes[i]
    # برای خوانایی نمودار، از نمونه‌گیری تصادفی استفاده می‌کنیم (حداکثر 50 هزار پیکسل)
    idx = np.random.choice(np.sum(valid_mask), size=min(50000, np.sum(valid_mask)), replace=False)
    
    data_2017 = img_2017[i][valid_mask][idx]
    data_2026_raw = img_2026[i][valid_mask][idx]
    data_2026_harm = img_2026_harmonized[i][valid_mask][idx]
    
    # فیلتر کردن داده‌های نامعتبر
    mask_valid = np.isfinite(data_2017) & np.isfinite(data_2026_raw) & np.isfinite(data_2026_harm)
    
    ax.hist(data_2017[mask_valid], bins=50, alpha=0.5, label='2017 (Ref)', color='blue', density=True)
    ax.hist(data_2026_raw[mask_valid], bins=50, alpha=0.5, label='2026 (Raw)', color='red', density=True)
    ax.hist(data_2026_harm[mask_valid], bins=50, alpha=0.5, label='2026 (Harmonized)', color='green', density=True, linestyle='dashed')
    
    ax.set_title(f"Band {bands[i]}")
    ax.set_xlabel("Reflectance")
    ax.set_ylabel("Density")
    if i == 0:
        ax.legend(fontsize='small')

plt.tight_layout()
plt.savefig("outputs/figures/histograms_before_after.png", dpi=150)
print("✅ نمودار هیستوگرام در outputs/figures/histograms_before_after.png ذخیره شد.")

# نمودار میله‌ای مقایسه تفاضل میانگین‌ها
fig2, ax2 = plt.subplots(figsize=(10, 6))
x = np.arange(len(bands))
width = 0.35

ax2.bar(x - width/2, df_stats['Mean_Diff_Before'], width, label='Before Harmonization', color='salmon')
ax2.bar(x + width/2, df_stats['Mean_Diff_After'], width, label='After Harmonization', color='mediumseagreen')

ax2.set_ylabel('Absolute Difference in Mean Reflectance')
ax2.set_title('Effect of Harmonization on Band Differences')
ax2.set_xticks(x)
ax2.set_xticklabels(bands)
ax2.legend()

plt.tight_layout()
plt.savefig("outputs/figures/mean_difference_comparison.png", dpi=150)
print("✅ نمودار تفاضل میانگین‌ها در outputs/figures/mean_difference_comparison.png ذخیره شد.")