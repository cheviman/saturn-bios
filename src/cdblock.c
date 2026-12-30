/*
 * Name:        cdblock.c
 * Description: The CD block: its commands and their answers, the drive, the track list, sectors read and tracks played.
 * Version:     0.2.0
 * Created:     29-12-2026
 * Modified:    30-12-2026 (0.2.0: a wait for a sector comes to its end)
 * Author:      Sebastian Toyos
 *
 * Sources: saturn-fullset's spec/cdblock for the commands (interface.md, buffer.md, auth.md, play.md), and libjanus's
 * cd-block_cdda.c for the sound's.
 */

#include "sh2.h"

/* interface.md. */
#define CD_DATA		REG32(0x25818000)
/* The same port at another of its addresses, a word at a time: what isn't a sector comes this way in Yabause, and only so. */
#define CD_INFO		REG16(0x25898000)
#define CD_HIRQ		REG16(0x25890008)
#define CD_CR1		REG16(0x25890018)
#define CD_CR2		REG16(0x2589001C)
#define CD_CR3		REG16(0x25890020)
#define CD_CR4		REG16(0x25890024)
#define HIRQ_CMOK	0x0001
#define HIRQ_DRDY	0x0002
#define HIRQ_CSCT	0x0004
#define HIRQ_BFUL	0x0008
#define HIRQ_PEND	0x0010
#define HIRQ_DCHG	0x0020
#define HIRQ_ESEL	0x0040
#define HIRQ_EHST	0x0080
#define HIRQ_EFLS	0x0200
#define CD_REJECT	0xFF
#define CD_WAIT		0x80
#define CD_STATUS	0x0F
#define CD_PAUSE	1
#define CD_STANDBY	2
#define CD_PLAY		3
#define CD_OPEN		6
#define CD_NO_DISC	7

/* A wait and its limit, on the FRT at phi/128, which turns over every 0.3 s and is never set back: one wait goes on inside another,
 * each with its own count. Until 30-12-2026 each command set it back to 0, and the wait for a sector, which asks by commands,
 * never came to its end: with a disc that is cut short the screen stayed black for good. */
struct wait { uint32_t ticks; uint16_t last; };
#define TURN		0x10000u	/* the FRT's: 0.3 s */
#define MINUTE		(200 * TURN)

static uint16_t clock_now(void)
{
	const uint8_t high = FRC_H;	/* it holds the low half for the next read (SH7604 hardware manual, section 11.3) */

	return (uint16_t)(high << 8 | FRC_L);
}

static void wait_start(struct wait *w)
{
	TCR = TCR_128;
	w->ticks = 0;
	w->last = clock_now();
}

/* Whether it has gone on for more than that. To be asked more often than the FRT turns over. */
static int wait_over(struct wait *w, uint32_t most)
{
	const uint16_t now = clock_now();

	w->ticks += (uint16_t)(now - w->last);
	w->last = now;
	return w->ticks > most;
}

static void wait_limit(struct wait *w, uint32_t most)
{
	if(wait_over(w, most)) fail(FAIL_DRIVE);
}

static void hirq_wait(uint32_t flag)
{
	struct wait w;

	wait_start(&w);
	while(!(CD_HIRQ & flag)) wait_limit(&w, MINUTE);
}

/* cd_drive leaves its question asked: a command written over it while the block still works on it is lost, and its answer
 * taken for the new one's (Yabause then gave no track list). 0.3 s at most, for a block that never answers. */
static void cd_settle(void)
{
	struct wait w;

	wait_start(&w);
	while(!(CD_HIRQ & HIRQ_CMOK) && !wait_over(&w, TURN)) { }
}

/* A command and its answer (interface.md 2): sent again while the block says WAIT. `flags` are the HIRQ bits the
 * caller will wait for, cleared with CMOK. Returns 0 for a REJECT. */
static int cd_try(uint16_t answer[4], uint16_t c1, uint16_t c2, uint16_t c3, uint16_t c4, uint16_t flags)
{
	struct wait w;

	wait_start(&w);
	for(;;)
	{
		CD_HIRQ = (uint16_t)~(HIRQ_CMOK | flags);
		CD_CR1 = c1;
		CD_CR2 = c2;
		CD_CR3 = c3;
		CD_CR4 = c4;
		hirq_wait(HIRQ_CMOK);
		answer[0] = CD_CR1;
		answer[1] = CD_CR2;
		answer[2] = CD_CR3;
		answer[3] = CD_CR4;
		if((answer[0] >> 8) == CD_REJECT) return 0;
		if(!(answer[0] >> 8 & CD_WAIT)) return 1;
		wait_limit(&w, MINUTE);
	}
}

static void cd(uint16_t answer[4], uint16_t c1, uint16_t c2, uint16_t c3, uint16_t c4, uint16_t flags)
{
	if(!cd_try(answer, c1, c2, c3, c4, flags)) fail(FAIL_CD_COMMAND);
}

/* The next `sectors` sectors that reach partition 0, copied to `to` as they come, so a file longer than the
 * buffer's 200 sectors goes through it (buffer.md). */
static void cd_sectors(uint32_t *to, uint32_t sectors)
{
	uint16_t r[4];
	struct wait w;

	wait_start(&w);
	while(sectors)
	{
		cd(r, 0x5100, 0, 0, 0, 0);
		uint32_t n = r[3];
		if(!n)
		{
			wait_limit(&w, 50 * TURN);	/* the disc is spinning already: 15 s with no sector is no disc */
			continue;
		}
		if(n > sectors) n = sectors;
		cd(r, 0x6300, 0, 0, (uint16_t)n, HIRQ_DRDY | HIRQ_EHST);
		hirq_wait(HIRQ_DRDY);
		for(uint32_t i = 0; i < n * (SECTOR_BYTES / 4); i++) *to++ = CD_DATA;
		cd(r, 0x0600, 0, 0, 0, 0);
		hirq_wait(HIRQ_EHST);
		sectors -= n;
		wait_start(&w);
	}
}

enum drive cd_drive(uint32_t *where)
{
	/* What the last question left, and the question again (command 00): nothing here waits, for a block that doesn't answer
	 * while it looks for a disc. Its first registers say CDBLOCK, with a status of 0 as if it were busy. */
	const uint32_t answer = CD_CR1 >> 8, status = answer & CD_STATUS;

	(void)CD_CR2;
	const uint32_t high = CD_CR3 & 0xFF, low = CD_CR4;	/* the frame address is in the last 24 bits */
	if(where) *where = answer & CD_WAIT ? 0 : status << 24 | high << 16 | low;
	CD_HIRQ = (uint16_t)~HIRQ_CMOK;
	CD_CR1 = 0;
	CD_CR2 = 0;
	CD_CR3 = 0;
	CD_CR4 = 0;
	if(answer & CD_WAIT) return DRIVE_WAIT;	/* a rejection too: all its bits are 1 */
	if(status == CD_PAUSE || status == CD_STANDBY || status == CD_PLAY) return DRIVE_READY;
	return status == CD_OPEN || status == CD_NO_DISC ? DRIVE_EMPTY : DRIVE_WAIT;
}

/* The drive with its disc found, the disc check run so that sectors are delivered (auth.md), 2048 bytes a sector
 * and the filters as at startup. */
void cd_start(void)
{
	uint16_t r[4];
	struct wait w;

	cd_settle();
	wait_start(&w);
	for(;;)
	{
		cd(r, 0x0000, 0, 0, 0, 0);
		const uint32_t status = r[0] >> 8 & CD_STATUS;
		if(status == CD_PAUSE || status == CD_STANDBY || status == CD_PLAY) break;
		if(status == CD_OPEN || status == CD_NO_DISC) fail(FAIL_DRIVE);
		wait_limit(&w, MINUTE);
	}
	cd(r, 0xE000, 0, 0, 0, HIRQ_EFLS);
	hirq_wait(HIRQ_EFLS);
	cd(r, 0x6000, 0, 0, 0, HIRQ_ESEL);
	cd(r, 0x48FC, 0, 0, 0, HIRQ_ESEL);
	hirq_wait(HIRQ_ESEL);
	cd(r, 0x3000, 0, 0x0000, 0, HIRQ_ESEL);
	hirq_wait(HIRQ_ESEL);
}

/* Sectors from a frame address on (play.md: 10, CD Play). */
void cd_read(uint32_t fad, uint32_t *to, uint32_t sectors)
{
	uint16_t r[4];

	cd(r, (uint16_t)(0x1080 | fad >> 16), (uint16_t)fad, (uint16_t)(0x0080 | sectors >> 16), (uint16_t)sectors, HIRQ_PEND);
	cd_sectors(to, sectors);
	hirq_wait(HIRQ_PEND);	/* the drive is done: nothing it raises comes later, over the program */
}

/* The sound of the disc from a frame address on, for so many frames: it goes to the SCSP by itself (libjanus's cd-block_cdda.c:
 * 10, CD Play, with both places as frame addresses). */
void cd_play(uint32_t fad, uint32_t frames)
{
	uint16_t r[4];

	cd_settle();
	cd(r, (uint16_t)(0x1080 | fad >> 16), (uint16_t)fad, (uint16_t)(0x0080 | frames >> 16), (uint16_t)frames, HIRQ_PEND);
}

/* The drive waits where it is (libjanus's cd-block_cdda.c: 11, CD Seek, to no place). */
void cd_pause(void)
{
	uint16_t r[4];

	cd_settle();
	cd(r, 0x11FF, 0xFFFF, 0, 0, 0);
}

/* The disc's table of contents (play.md: 02, Get TOC): tracks 1 to 99, the first and last one's numbers and the lead-out. */
void cd_toc(uint32_t *toc)
{
	uint16_t r[4];

	cd_settle();
	cd(r, 0x0200, 0, 0, 0, HIRQ_DRDY);
	hirq_wait(HIRQ_DRDY);
	for(uint32_t i = 0; i < TOC_LONGS; i++)
	{
		const uint32_t high = CD_INFO;
		toc[i] = high << 16 | CD_INFO;
	}
	cd(r, 0x0600, 0, 0, 0, 0);	/* its end raises no EHST: that is the sectors' */
}

/* A number of a volume descriptor or a directory record, in its big-endian half; it may be at an odd address. */
uint32_t disc_long(const uint8_t *at)
{
	return (uint32_t)at[0] << 24 | (uint32_t)at[1] << 16 | (uint32_t)at[2] << 8 | at[3];
}

/* The reading of a disc's program is over: the buffer is emptied, and what the reading raised cleared, as a disc change left
 * there would be the program's to act on. */
void cd_finish(void)
{
	uint16_t r[4];

	cd(r, 0x48FC, 0, 0, 0, HIRQ_ESEL);
	hirq_wait(HIRQ_ESEL);
	CD_HIRQ = (uint16_t)~(HIRQ_DRDY | HIRQ_CSCT | HIRQ_BFUL | HIRQ_PEND | HIRQ_DCHG);
}
