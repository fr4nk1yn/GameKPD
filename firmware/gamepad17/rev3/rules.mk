# LED strip type. Default: 3-colour RGB (WS2812B-style) -- the 160 LED/m FCOB strip is RGB.
# For a 4-colour RGBW strip (SK6812 RGBW):  qmk compile -kb gamepad17/rev3 -km default -e LED_RGBW=yes
ifeq ($(strip $(LED_RGBW)), yes)
    OPT_DEFS += -DWS2812_RGBW
endif
