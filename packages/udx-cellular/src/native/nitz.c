/* SPDX-License-Identifier: GPL-2.0-only */
/* Network time (NITZ). With AT+CTZR=1 the modem reports
 *   +CTZV: yy/mm/dd,hh:mm:ss(+|-)tz[,dst]
 * in UTC with the zone in quarter hours (the stock RIL passes the text unchanged
 * to Android's NITZ handler, which reads it so); quotes are tolerated.
 * Without a SIM or a data connection there is no NTP, so this is the only
 * source of time. Only a clock that is off by more than NITZ_SLACK is changed,
 * so NITZ does not fight NTP's finer adjustments.
 */
#define _GNU_SOURCE
#include "cellular.h"
#include <fcntl.h>
#include <linux/rtc.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <syslog.h>
#include <time.h>
#include <unistd.h>

#define NITZ_SLACK 30

int nitz_parse(const char *line, long long *utc)
{
	unsigned yy, mo, dd, hh, mi, ss;
	int used = 0;
	if (strncmp(line, "+CTZV:", 6))
		return -1;
	const char *p = line + 6;
	while (*p == ' ' || *p == '"')
		p++;
	if (sscanf(p, "%2u/%2u/%2u,%2u:%2u:%2u%n", &yy, &mo, &dd, &hh, &mi, &ss, &used) != 6)
		return -1;
	p += used;
	if (*p && *p != '+' && *p != '-' && *p != '"' && *p != ',')
		return -1;
	/* 2025 or later: a modem without network time reports its own clock. */
	if (yy < 25 || mo < 1 || mo > 12 || dd < 1 || dd > 31 || hh > 23 || mi > 59 || ss > 60)
		return -1;
	struct tm tm = {.tm_year = (int)yy + 100,
			.tm_mon = (int)mo - 1,
			.tm_mday = (int)dd,
			.tm_hour = (int)hh,
			.tm_min = (int)mi,
			.tm_sec = (int)(ss > 59 ? 59 : ss)};
	time_t t = timegm(&tm);
	if (t == (time_t)-1 || tm.tm_mday != (int)dd)
		return -1;
	*utc = (long long)t;
	return 0;
}

static void nitz_set_rtc(time_t t)
{
	struct tm tm;
	int fd = open("/dev/rtc0", O_RDONLY | O_CLOEXEC);
	if (fd < 0)
		return;
	if (gmtime_r(&t, &tm)) {
		struct rtc_time r = {.tm_sec = tm.tm_sec,
				     .tm_min = tm.tm_min,
				     .tm_hour = tm.tm_hour,
				     .tm_mday = tm.tm_mday,
				     .tm_mon = tm.tm_mon,
				     .tm_year = tm.tm_year};
		if (ioctl(fd, RTC_SET_TIME, &r))
			syslog(LOG_WARNING, "udx-cellular NITZ: cannot set the RTC: %m");
	}
	close(fd);
}

void nitz_apply(const char *line)
{
	long long utc;
	if (nitz_parse(line, &utc)) {
		syslog(LOG_WARNING, "udx-cellular ignored network time report %.64s", line);
		return;
	}
	struct timespec now;
	clock_gettime(CLOCK_REALTIME, &now);
	long long skew = utc - (long long)now.tv_sec;
	if (skew > -NITZ_SLACK && skew < NITZ_SLACK)
		return;
	struct timespec set = {.tv_sec = (time_t)utc};
	if (clock_settime(CLOCK_REALTIME, &set)) {
		syslog(LOG_WARNING, "udx-cellular NITZ: cannot set the clock: %m");
		return;
	}
	/* The PMIC RTC keeps the time across power cycles (no RTC_SYSTOHC). */
	nitz_set_rtc((time_t)utc);
	syslog(LOG_NOTICE, "udx-cellular NITZ: clock set from the network (was %+llds off)", -skew);
}
