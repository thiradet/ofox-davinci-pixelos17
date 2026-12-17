#!/system/bin/sh
(
    i=0
    while [ ! -p /system/bin/orsin ] && [ "$i" -lt 180 ]; do
        sleep 1
        i=$((i + 1))
    done
    if [ -p /system/bin/orsin ]; then
        sleep 2
        /system/bin/twrp print "--------------------------"
        /system/bin/twrp print "[Build For PixelOS17 By]: ambnk with Gemini 4"
        /system/bin/twrp print "--------------------------"
    fi
) </dev/null >/dev/null 2>&1 &
