#!/bin/sh
# LED helpers for the L70MB status LEDs: led_set NAME off|on|blink|slow.
# Blinking uses the pattern trigger, which works for the GPIO LEDs and the
# PMIC breathing-light LED alike. Writes only on change, so callers may poll.

led_set() {
	d=/sys/class/leds/$1
	[ -d "$d" ] || return 0
	eval "prev=\${UDX_LED_$(echo "$1" | tr -c 'A-Za-z0-9\n' _)}"
	[ "$prev" = "$2" ] && return 0
	read -r max < "$d/max_brightness" 2>/dev/null || max=1
	case "$2" in
	blink|slow)
		[ "$2" = blink ] && t=500 || t=1500
		echo pattern > "$d/trigger" 2>/dev/null
		echo "$max $t $max 0 0 $t 0 0" > "$d/pattern" 2>/dev/null
	;;
	on)
		echo none > "$d/trigger" 2>/dev/null
		echo "$max" > "$d/brightness"
	;;
	*)
		echo none > "$d/trigger" 2>/dev/null
		echo 0 > "$d/brightness"
	;;
	esac
	eval "UDX_LED_$(echo "$1" | tr -c 'A-Za-z0-9\n' _)=\$2"
}
