import os
import json
import csv
import datetime
import rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
from rasterio.enums import Resampling as ResampleEnum

# ==========================================
# تنظیمات اولیه
# ==========================================
OUTPUT_DIR = "processed"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ورودی‌ها با مشخصات دقیق (پاسخ به سوال ۵)
rasters_to_process = [
    {"filename": "Tehran22_S2_2017_July_10m_B2_B3_B4_B8.tif", "resolution": 10, "bands_desc": "B2, B3, B4, B8"},
    {"filename": "Tehran22_S2_2017_July_20m_AllBands.tif", "resolution": 20, "bands_desc": "B11, B8, B4, B3, B2, B12, SCL"},
    {"filename": "Tehran22_S2_2026_July_10m_B2_B3_B4_B8.tif", "resolution": 10, "bands_desc": "B2, B3, B4, B8"},
    {"filename": "Tehran22_S2_2026_July_20m_AllBands.tif", "resolution": 20, "bands_desc": "B11, B8, B4, B3, B2, B12, SCL"}
]

target_crs = "EPSG:32639"
# مقدار NoData برای Float32 (پاسخ به ایراد ۳)
target_nodata = -9999.0 

try:
    with open("reference_grid.json", 'r', encoding='utf-8') as f:
        grid_info = json.load(f)
        target_crs = grid_info.get("crs", target_crs)
except Exception as e:
    print(f"Warning reading JSON: {e}")

warp_params_record = {
    "transform_type": "affine",
    "target_crs": target_crs,
    "tool": "rasterio",
    "operator": "Soheil",
    "processed_files": []
}

log_lines = [
    "=== Alignment Log ===",
    f"Date: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
    "Operator: Soheil",
    f"Target CRS: {target_crs}",
    f"NoData Value Applied: {target_nodata}",
    "-" * 30
]

geometry_csv_rows = [
    ["Filename", "Stage", "CRS", "Width", "Height", "Pixel_Size_X", "Pixel_Size_Y", "Bounds_Left", "Bounds_Bottom", "Bounds_Right", "Bounds_Top", "Transform"]
]

print(f"Found {len(rasters_to_process)} rasters to process.")

for raster in rasters_to_process:
    input_file = raster["filename"]
    output_file = os.path.join(OUTPUT_DIR, f"aligned_{input_file}")
    
    if not os.path.exists(input_file):
        print(f"ERROR: File '{input_file}' not found!")
        continue

    print(f"Processing: {input_file}")
    
    try:
        with rasterio.open(input_file) as src:
            # ثبت هندسه قبل از پردازش
            geometry_csv_rows.append([input_file, "Before", str(src.crs), src.width, src.height, src.transform[0], src.transform[4], src.bounds.left, src.bounds.bottom, src.bounds.right, src.bounds.top, str(tuple(src.transform))])

            # پاسخ به ایراد ۱: اعمال دقیق Grid مرجع (مخصوصا برای 20 متری)
            # اگر رزولوشن تصویر 20 باشه، شبکه 20 متری مرجع رو اعمال میکنیم
            if raster["resolution"] == 20:
                transform, width, height = calculate_default_transform(
                    src.crs, target_crs, src.width, src.height, *src.bounds, resolution=(20, 20))
            else:
                transform, width, height = calculate_default_transform(
                    src.crs, target_crs, src.width, src.height, *src.bounds, resolution=(10, 10))
            
            kwargs = src.meta.copy()
            kwargs.update({
                'crs': target_crs, 
                'transform': transform, 
                'width': width, 
                'height': height,
                'nodata': target_nodata # پاسخ به ایراد ۳
            })
            
            with rasterio.open(output_file, 'w', **kwargs) as dst:
                for i in range(1, src.count + 1):
                    # پاسخ به ایراد ۲: تفکیک Resampling بر اساس نوع باند
                    band_desc = src.descriptions[i-1] if src.descriptions[i-1] else f"Band_{i}"
                    
                    if "SCL" in band_desc.upper() or "SCL" in src.tags(i).get('long_name', '').upper():
                        resample_method = Resampling.nearest
                        method_str = "nearest"
                    else:
                        resample_method = Resampling.bilinear
                        method_str = "bilinear"
                    
                    reproject(
                        source=rasterio.band(src, i),
                        destination=rasterio.band(dst, i),
                        src_transform=src.transform,
                        src_crs=src.crs,
                        dst_transform=transform,
                        dst_crs=target_crs,
                        resampling=resample_method,
                        dst_nodata=target_nodata
                    )
            
            # ثبت هندسه بعد از پردازش
            geometry_csv_rows.append([os.path.basename(output_file), "After", target_crs, width, height, transform[0], transform[4], dst.bounds.left, dst.bounds.bottom, dst.bounds.right, dst.bounds.top, str(tuple(transform))])

        log_lines.append(f"Success: {input_file} -> {output_file}")
        warp_params_record["processed_files"].append({
            "input": input_file, 
            "output": output_file, 
            "resolution_m": raster["resolution"],
            "bands": raster["bands_desc"],
            "resampling_spectral": "bilinear",
            "resampling_SCL": "nearest" if "SCL" in raster["bands_desc"] else "N/A",
            "nodata": target_nodata
        })
        
    except Exception as e:
        print(f"Error processing {input_file}: {e}")
        log_lines.append(f"FAILED: {input_file} | Error: {str(e)}")

# ذخیره فایل‌ها
log_lines.append("-" * 30)
log_lines.append("Process Complete.")

with open("alignment_log.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(log_lines))

with open("warp_parameters.json", "w", encoding="utf-8") as f:
    json.dump(warp_params_record, f, indent=4, ensure_ascii=False)

with open("geometry_report.csv", "w", newline='', encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerows(geometry_csv_rows)

print("Done!")