#!/system/bin/sh
(
    i=0
    while [ ! -p /system/bin/orsin ] && [ "$i" -lt 30 ]; do
        sleep 1
        i=$((i + 1))
    done
    if [ -p /system/bin/orsin ]; then
        sleep 1
        /system/bin/twrp print "OrangeFox PixelOS 17 custom build by ambnk with Gemini 4 Neon"
    fi
) </dev/null >/dev/null 2>&1 &
