/*
 * Name:        menu.h
 * Description: The menu's memory, that its cubes (menu.c) and its first two screens share: DISC (disc.c) and CONTROLLERS
 *              (controllers.c).
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 */

#ifndef SATURN_BIOS_MENU_H
#define SATURN_BIOS_MENU_H

#include "rom.h"

#define FOLDER_SECTORS	16		/* the most of a folder that is read; */
#define FOLDER_ENTRIES	512		/* and shown */

/* A connector as it was the last time its controller did something, to tell when it does something else. */
struct seen
{
	uint8_t id;
	uint8_t data[PAD_DATA];
	uint16_t down;
};

/* In low work RAM behind the screen's copy (text.c). */
struct work
{
	struct pads pads;
	uint32_t answered;			/* the SMPC did, the last time */
	uint16_t held, pressed;
	uint32_t repeat, frames;
	struct seen seen[PORTS][CONNECTORS];
	struct cube cube[CUBES];
	int32_t raised[CUBES];			/* 0 to 256: how much each cube is the one chosen */
	uint32_t hidden;			/* a screen is up, and no cube */
	uint32_t looked;			/* the drive's disc: 0 not asked yet, 1 it has tracks, 2 it has none */
	int32_t light;				/* the frames left of the light a screen comes in with */

	uint32_t read;				/* what the disc gave, READ_* */
	uint32_t why;				/* the failure that stopped the reading, or 0 */
	uint32_t toc[TOC_LONGS];
	uint32_t folder_at, folder_bytes;
	uint32_t entries, cursor, top, track_top;
	uint16_t entry[FOLDER_ENTRIES];		/* each one's record in `folder` */
	uint32_t sector, sectors, sector_from;
	uint32_t ip[(IP_SECTORS + 1) * SECTOR_BYTES / 4];	/* and sector 16, the volume descriptor */
	uint32_t folder[FOLDER_SECTORS * SECTOR_BYTES / 4];
	uint32_t shown[SECTOR_BYTES / 4];
};
#define W		((struct work *)(ROM_WORK + 0x1000))
#define WORK_BYTES	0x3E000		/* this one's, cubes.c's, text.c's and the screen's that is up */
#define IP		((const uint8_t *)W->ip)
#define VOLUME		(IP + IP_SECTORS * SECTOR_BYTES)

#endif
