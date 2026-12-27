#!/usr/bin/env python3
"""Wrap a Bambu Studio sliced plate_1.gcode into a minimal Bambu-style .gcode.3mf the printer can start.
Structure copied from a 3mf Bambu Studio itself sent to this printer.
Usage: package_gcode_3mf.py <plate_1.gcode> <out.gcode.3mf> <object name> <filament_type> <#colour>"""
import hashlib, re, sys, zipfile
from pathlib import Path

gcode_path, out, name, ftype, colour = sys.argv[1:6]
gcode = Path(gcode_path).read_bytes()
text = gcode[:60000].decode("utf-8", "ignore") + gcode[-30000:].decode("utf-8", "ignore")

def num(rx, default="0"):
    m = re.search(rx, text)
    return m.group(1) if m else default

weight = num(r"total filament weight \[g\] : ([\d.]+)")
used_m = num(r"filament used \[mm\] = ([\d.]+)", "0")
used_m = f"{float(used_m)/1000:.2f}"
m = re.search(r"total estimated time: (?:(\d+)h )?(?:(\d+)m )?(\d+)s", text)
secs = int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3)) if m else 0
bed = "textured_plate" if "curr_bed_type = Textured PEI Plate" in text else "cool_plate"

files = {
"[Content_Types].xml": '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="png" ContentType="image/png"/>
 <Default Extension="gcode" ContentType="text/x.gcode"/>
</Types>''',
"_rels/.rels": '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>''',
"3D/3dmodel.model": '''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021">
 <metadata name="Application">BambuStudio-02.09.02.65</metadata>
 <metadata name="BambuStudio:3mfVersion">1</metadata>
 <resources>
 </resources>
 <build/>
</model>
''',
"Metadata/plate_1.gcode": gcode,
"Metadata/plate_1.gcode.md5": hashlib.md5(gcode).hexdigest().upper(),
"Metadata/model_settings.config": '''<?xml version="1.0" encoding="UTF-8"?>
<config>
  <plate>
    <metadata key="plater_id" value="1"/>
    <metadata key="plater_name" value=""/>
    <metadata key="locked" value="false"/>
    <metadata key="filament_map_mode" value="Auto For Flush"/>
    <metadata key="filament_maps" value="1"/>
    <metadata key="gcode_file" value="Metadata/plate_1.gcode"/>
    <metadata key="pattern_bbox_file" value="Metadata/plate_1.json"/>
  </plate>
</config>
''',
"Metadata/_rels/model_settings.config.rels": '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/Metadata/plate_1.gcode" Id="rel-1" Type="http://schemas.bambulab.com/package/2021/gcode"/>
</Relationships>''',
"Metadata/plate_1.json": f'{{"bed_type":"{bed}","filament_colors":["{colour}"],"filament_ids":[0],"first_extruder":1,"is_seq_print":false,"nozzle_diameter":0.4,"version":2}}',
"Metadata/slice_info.config": f'''<?xml version="1.0" encoding="UTF-8"?>
<config>
  <header>
    <header_item key="X-BBL-Client-Type" value="slicer"/>
    <header_item key="X-BBL-Client-Version" value="02.09.02.65"/>
  </header>
  <plate>
    <metadata key="index" value="1"/>
    <metadata key="printer_model_id" value="C12"/>
    <metadata key="nozzle_diameters" value="0.4"/>
    <metadata key="prediction" value="{secs}"/>
    <metadata key="weight" value="{weight}"/>
    <metadata key="outside" value="false"/>
    <metadata key="support_used" value="false"/>
    <metadata key="label_object_enabled" value="false"/>
    <metadata key="filament_maps" value="1"/>
    <object identify_id="1" name="{name}" skipped="false" />
    <filament id="1" tray_info_idx="GFL99" type="{ftype}" color="{colour}" used_m="{used_m}" used_g="{weight}" group_id="0" nozzle_diameter="0.40" volume_type="Standard"/>
  </plate>
</config>
''',
}
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for n, c in files.items():
        z.writestr(n, c)
print(f"wrote {out}: {secs}s, {weight} g, bed={bed}")
