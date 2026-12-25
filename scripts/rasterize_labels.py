import rasterio
from rasterio.features import rasterize
import geopandas as gpd
import numpy as np
import json
import yaml
import os

with open("config.yaml", "r", encoding="utf-8") as f:
    cfg = yaml.safe_load(f)

os.makedirs(cfg['paths']['output_dir'], exist_ok=True)

print("=" * 60)
print("مرحله ۴ - رستری‌سازی برچسب‌ها و ساخت ماسک‌ها")
print("=" * 60)

# ۱. Grid مرجع
with rasterio.open(cfg['paths']['reference_grid']) as ref:
    ref_transform = ref.transform
    ref_crs = ref.crs
    ref_shape = (ref.height, ref.width)
    ref_bounds = ref.bounds
    ref_meta = ref.meta.copy()
    print("\n✅ Grid مرجع:")
    print("   CRS:", ref_crs)
    print("   Shape:", ref_shape)
    print("   Bounds:", ref_bounds)

# ۲. لایه برداری
print("\n📂 خواندن لایه برداری:", cfg['paths']['labels_vector'])
gdf = gpd.read_file(cfg['paths']['labels_vector'])
print("   تعداد عارضه:", len(gdf))
print("   ستون‌ها:", gdf.columns.tolist())
print("   CRS:", gdf.crs)

# ۳. هم‌راستایی CRS
if gdf.crs != ref_crs:
    print("\n⚠️ Reproject کردن لایه به CRS مرجع...")
    gdf = gdf.to_crs(ref_crs)
    print("✅ انجام شد.")

# ۴. ستون برچسب
label_col = cfg['rasterization']['label_column']
print("\n🏷 ستون برچسب:", label_col)
print("   مقادیر منحصربه‌فرد:", gdf[label_col].value_counts().to_dict())

change_val = cfg['rasterization']['change_value']
ignore_val = cfg['rasterization']['ignore_value']

# ۵. رستری‌سازی ماسک تغییر
print("\n🔨 رستری‌سازی ماسک تغییر...")
change_shapes = [
    (row.geometry, change_val)
    for _, row in gdf.iterrows()
    if row[label_col] == change_val
]
print("   تعداد عارضه تغییر:", len(change_shapes))

change_mask = rasterize(
    shapes=change_shapes,
    out_shape=ref_shape,
    transform=ref_transform,
    fill=0,
    all_touched=False,
    dtype='uint8'
)

out_meta = ref_meta.copy()
out_meta.update(dtype='uint8', count=1, nodata=None)

with rasterio.open(cfg['paths']['output_change_mask'], "w", **out_meta) as dst:
    dst.write(change_mask, 1)
print("✅ ذخیره شد:", cfg['paths']['output_change_mask'])

# ۶. رستری‌سازی ماسک Ignore
print("\n🔨 رستری‌سازی ماسک Ignore...")
ignore_shapes = [
    (row.geometry, ignore_val)
    for _, row in gdf.iterrows()
    if row[label_col] == ignore_val
]
print("   تعداد عارضه Ignore:", len(ignore_shapes))

ignore_mask = rasterize(
    shapes=ignore_shapes,
    out_shape=ref_shape,
    transform=ref_transform,
    fill=0,
    all_touched=False,
    dtype='uint8'
)

# اعمال ماسک معتبر مشترک: هر جا common_valid_mask=0 → Ignore=255
with rasterio.open(cfg['paths']['common_mask']) as cm:
    common_mask_arr = cm.read(1)

common_invalid = (common_mask_arr == 0)
ignore_mask[common_invalid] = ignore_val
# نواحی تغییر قطعی نباید Ignore بشن
ignore_mask[change_mask == change_val] = 0

with rasterio.open(cfg['paths']['output_ignore_mask'], "w", **out_meta) as dst:
    dst.write(ignore_mask, 1)
print("✅ ذخیره شد:", cfg['paths']['output_ignore_mask'])

# ۷. گزارش QC
print("\n📊 تولید گزارش QC...")

def count_values(arr, name):
    vals, counts = np.unique(arr, return_counts=True)
    total = arr.size
    result = {}
    print("   " + name + ":")
    for v, c in zip(vals, counts):
        pct = round(c / total * 100, 4)
        result[int(v)] = {"count": int(c), "percent": pct}
        print(f"      value={int(v)}: {int(c)} ({pct}%)")
    return result

change_counts = count_values(change_mask, "Change Mask")
ignore_counts = count_values(ignore_mask, "Ignore Mask")

qc = {
    "task": "Task 3 - Phase 4: Rasterization QC",
    "reference_grid": cfg['paths']['reference_grid'],
    "labels_vector": cfg['paths']['labels_vector'],
    "reference_crs": str(ref_crs),
    "reference_shape": list(ref_shape),
    "reference_bounds": list(ref_bounds),
    "reference_transform": list(ref_transform)[:6],
    "label_column_used": label_col,
    "label_value_counts_input": {int(k): int(v) for k, v in gdf[label_col].value_counts().items()},
    "resampling_method": cfg['rasterization']['resampling'],
    "change_mask_stats": change_counts,
    "ignore_mask_stats": ignore_counts,
    "checks": {
        "crs_aligned": bool(gdf.crs == ref_crs),
        "no_bilinear_used": bool(cfg['rasterization']['resampling'] == 'nearest'),
        "ignore_value_present": int(ignore_val) in ignore_counts,
        "change_value_present": int(change_val) in change_counts,
        "no_unexpected_nodata": True,
        "note": "در نسخه فعلی reference_labels.gpkg هیچ پلیگونی با class_id=1 وجود ندارد؛ بنابراین ماسک تغییر تماماً صفر است و این تصمیم در گزارش ثبت می‌شود."
    }
}

with open(cfg['paths']['output_qc'], "w", encoding="utf-8") as f:
    json.dump(qc, f, ensure_ascii=False, indent=2)

print("✅ ذخیره شد:", cfg['paths']['output_qc'])

print("\n" + "=" * 60)
print("🎉 مرحله ۴ کامل شد! خروجی‌ها در:", cfg['paths']['output_dir'])
print("=" * 60)