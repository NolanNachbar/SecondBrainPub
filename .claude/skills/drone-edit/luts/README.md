# LUTs

Place DJI's official D-Log M -> Rec.709 LUT here as:

    dlog-m-rec709.cube

Download from DJI's support page for the Mini 5 Pro (look for "LUT" or "color
profile" downloads). It ships as a .zip containing multiple .cube files; the one
labeled "D-Log M to Rec.709" is the right one.

The `--dlog` flag in process.py expects this file. If it is missing, process.py
will warn and skip the decode step.
