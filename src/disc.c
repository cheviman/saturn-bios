/*
 * Name:        disc.c
 * Description: The menu's DISC: what the disc that is in says of itself, its tracks, its files and its sectors.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 *
 * Sources: ECMA-119 for the volume and its folders; saturn-fullset's ip.sx for the IP.BIN header.
 */

#include "menu.h"

#define ROWS_AT		6		/* the lists' first row and how many there are */
#define ROWS		18
#define PANEL_AT	4		/* the panel the lists are in: 38 columns from the second */
#define PANEL_ROWS	20
#define TABS_AT		3
#define SECTOR_ROWS	16
#define SECTOR_COLUMNS	8

enum { READ_TOC = 1, READ_DATA = 2, READ_IP = 4, READ_VOLUME = 8, READ_FOLDER = 16 };
enum tab { TAB_INFO, TAB_TRACKS, TAB_FILES, TAB_SECTORS, TABS };

/* ---- reading it -------------------------------------------------------------------------------------------------- */

static int same(const uint8_t *at, const char *what)
{
	for(; *what; what++, at++) if(*at != (uint8_t)*what) return 0;
	return 1;
}

static const uint8_t *entry_at(uint32_t i)
{
	return (const uint8_t *)W->folder + W->entry[i];
}

/* The folder at W->folder_at: its records, without its own (a record doesn't cross a sector, ECMA-119 6.8.1.1). */
static void folder_read(void)
{
	const uint8_t *records = (const uint8_t *)W->folder;
	uint32_t sectors = (W->folder_bytes + SECTOR_BYTES - 1) / SECTOR_BYTES;

	W->read &= ~(uint32_t)READ_FOLDER;
	W->entries = W->cursor = W->top = 0;
	if(sectors > FOLDER_SECTORS) sectors = FOLDER_SECTORS;
	if(!sectors) return;
	cd_read(W->folder_at + FAD_FIRST, W->folder, sectors);
	for(uint32_t s = 0; s < sectors; s++)
		for(uint32_t at = s * SECTOR_BYTES; at + 33 < (s + 1) * SECTOR_BYTES && records[at]; at += records[at])
			if((at || s) && W->entries < FOLDER_ENTRIES) W->entry[W->entries++] = (uint16_t)at;
	/* In the root the parent is the root itself. */
	if(W->entries && disc_long(entry_at(0) + RECORD_EXTENT) == W->folder_at)
	{
		W->entries--;
		for(uint32_t i = 0; i < W->entries; i++) W->entry[i] = W->entry[i + 1];
	}
	W->read |= READ_FOLDER;
}

static void sector_read(void)
{
	cd_read(W->sector + FAD_FIRST, W->shown, 1);
}

static void disc_read(void)
{
	cd_start();
	cd_toc(W->toc);
	W->read |= READ_TOC;
	if(!(W->toc[0] >> 24 & 0x40) || W->toc[0] == 0xFFFFFFFF) return;	/* track 1 is audio (control's bit 2) */
	W->read |= READ_DATA;
	/* Up to the next track: past the volume, which says less when there is one. */
	W->sectors = ((W->toc[1] == 0xFFFFFFFF ? W->toc[TOC_LONGS - 1] : W->toc[1]) & 0xFFFFFF) - FAD_FIRST;
	cd_read(FAD_FIRST, W->ip, IP_SECTORS + 1);
	if(same(IP, "SEGA SEGASATURN ")) W->read |= READ_IP;
	if(!same(VOLUME + 1, "CD001")) return;
	W->read |= READ_VOLUME;
	const uint32_t volume = disc_long(VOLUME + 84);		/* the volume's sectors (8.4.8) */
	if(volume < W->sectors) W->sectors = volume;
	W->folder_at = disc_long(VOLUME + VOLUME_ROOT + RECORD_EXTENT);
	W->folder_bytes = disc_long(VOLUME + VOLUME_ROOT + RECORD_SIZE);
	folder_read();
}

/* ---- its pages --------------------------------------------------------------------------------------------------- */

#define LABEL_AT	2
#define VALUE_AT	12
#define VALUE_WIDTH	26

/* A field of the header without the spaces behind it, in as many lines as it takes. The row after it. */
static uint32_t field(uint32_t y, const char *label, const uint8_t *s, uint32_t n)
{
	while(n && (s[n - 1] == ' ' || !s[n - 1])) n--;
	put(LABEL_AT, y, TEXT_DIM, label);
	if(!n) put(VALUE_AT, y, TEXT_DIM, "-");
	for(; n > VALUE_WIDTH; s += VALUE_WIDTH, n -= VALUE_WIDTH) put_bytes(VALUE_AT, y++, TEXT, s, VALUE_WIDTH);
	put_bytes(VALUE_AT, y, TEXT, s, n);
	return y + 1;
}

/* A field of symbols, a letter each, and then what those that are known mean. */
static uint32_t symbols(uint32_t y, const char *label, const uint8_t *s, uint32_t n, const char *letters, const char * const *names)
{
	uint32_t x = VALUE_AT;

	y = field(y, label, s, n);
	for(uint32_t i = 0; letters[i]; i++)
	{
		uint32_t length = 0, there = 0;
		for(uint32_t k = 0; k < n; k++) there |= s[k] == (uint8_t)letters[i];
		if(!there) continue;
		const char *name = text_of(names[i]);
		while(name[length]) length++;
		if(x + length > VALUE_AT + VALUE_WIDTH)
		{
			x = VALUE_AT;
			y++;
		}
		put(x, y, TEXT_DIM, names[i]);
		x += length + 1;
	}
	return x == VALUE_AT ? y : y + 1;
}

static uint32_t track_count(void)
{
	uint32_t n = 0;

	if(W->read & READ_TOC) while(n < 99 && W->toc[n] != 0xFFFFFFFF) n++;
	return n;
}

static void info_page(void)
{
	/* The symbols the SDK's saturn_add_disc takes. //? Others were defined for areas of the time and are shown as letters. */
	static const char * const areas[] = { "JAPAN", "ASIA", "AMERICA", "EUROPE" };
	static const char * const controls[] = { "PAD", "3D PAD", "MOUSE", "KEYBOARD", "WHEEL", "MULTITAP" };
	uint32_t y = ROWS_AT;

	if(!(W->read & READ_TOC)) return;
	if(!(W->read & READ_DATA)) put(LABEL_AT, y++, TEXT, "AN AUDIO DISC");
	else if(W->read & READ_IP)
	{
		y = field(y, "NAME", IP + 0x60, 112);
		y = field(y, "MAKER", IP + 0x10, 16);
		y = field(y, "PRODUCT", IP + 0x20, 10);
		y = field(y, "VERSION", IP + 0x2A, 6);
		y = field(y, "DATE", IP + 0x30, 8);
		y = field(y, "DISC", IP + 0x38, 8);
		y = symbols(y, "AREAS", IP + 0x40, 10, "JTUE", areas);
		y = symbols(y, "CONTROLS", IP + 0x50, 16, "JAMKST", controls);
		put(LABEL_AT, y, TEXT_DIM, "LOADS AT");
		put_hex(VALUE_AT, y, TEXT, disc_long(IP + IP_FIRST_READ), 8);
		put(VALUE_AT + 10, y, TEXT_DIM, "IP.BIN");
		put_hex(VALUE_AT + 17, y++, TEXT, disc_long(IP + IP_SIZE), 8);
	}
	else if(!W->why) put(LABEL_AT, y++, TEXT, "NO IP.BIN HEADER: NOT A SATURN DISC");
	if(W->read & READ_VOLUME) y = field(y, "VOLUME", VOLUME + 40, 32);
	put(LABEL_AT, y, TEXT_DIM, "TRACKS");
	put_dec(VALUE_AT, y, TEXT, track_count(), 2, ' ');
	if(W->toc[TOC_LONGS - 1] != 0xFFFFFFFF) put_time(VALUE_AT + 10, y, TEXT, W->toc[TOC_LONGS - 1] & 0xFFFFFF);
}

static void tracks_page(void)
{
	const uint32_t count = track_count();

	if((W->pressed & PAD_DOWN) && W->track_top + ROWS < count) W->track_top++;
	if((W->pressed & PAD_UP) && W->track_top) W->track_top--;
	put(2, ROWS_AT - 1, TEXT_DIM, "TRACK  KIND   START     LENGTH");
	for(uint32_t i = 0; i < ROWS && W->track_top + i < count; i++)
	{
		const uint32_t n = W->track_top + i, y = ROWS_AT + i;
		const uint32_t from = W->toc[n] & 0xFFFFFF;
		const uint32_t to = (n + 1 < count ? W->toc[n + 1] : W->toc[TOC_LONGS - 1]) & 0xFFFFFF;
		put_dec(2, y, TEXT, n + 1, 2, ' ');
		put(9, y, TEXT, W->toc[n] >> 24 & 0x40 ? "DATA" : "AUDIO");
		put_time(16, y, TEXT, from);
		put_time(26, y, TEXT, to - from);
	}
}

/* 1 when a file is chosen: its sectors come next. */
static int files_page(void)
{
	if(!(W->read & READ_FOLDER))
	{
		if(!W->why) put(2, ROWS_AT, TEXT, "NO VOLUME, NO FILES");
		return 0;
	}
	if((W->pressed & PAD_DOWN) && W->cursor + 1 < W->entries) W->cursor++;
	if((W->pressed & PAD_UP) && W->cursor) W->cursor--;
	if(W->cursor < W->top) W->top = W->cursor;
	if(W->cursor >= W->top + ROWS) W->top = W->cursor - ROWS + 1;
	put(2, ROWS_AT - 1, TEXT_DIM, "NAME                          BYTES");
	for(uint32_t i = 0; i < ROWS && W->top + i < W->entries; i++)
	{
		const uint8_t *e = entry_at(W->top + i);
		const enum text_style style = W->top + i == W->cursor ? TEXT_LIT : TEXT;
		uint32_t n = e[RECORD_NAME];
		if(n > 24) n = 24;
		if(n == 1 && e[RECORD_NAME + 1] == 1) put(2, ROWS_AT + i, style, "..");
		else put_bytes(2, ROWS_AT + i, style, e + RECORD_NAME + 1, n);
		if(e[RECORD_FLAGS] & RECORD_FOLDER) put(31, ROWS_AT + i, style, "FOLDER");
		else put_dec(27, ROWS_AT + i, style, disc_long(e + RECORD_SIZE), 10, ' ');
	}
	if(!W->entries) put(2, ROWS_AT, TEXT, "NO FILES");
	else if(W->pressed & PAD_A)
	{
		const uint8_t *e = entry_at(W->cursor);
		if(!(e[RECORD_FLAGS] & RECORD_FOLDER))
		{
			W->sector = disc_long(e + RECORD_EXTENT);
			return 1;
		}
		W->folder_at = disc_long(e + RECORD_EXTENT);
		W->folder_bytes = disc_long(e + RECORD_SIZE);
		disc_try(folder_read);
	}
	return 0;
}

static void sectors_page(int fresh)
{
	const uint8_t *shown = (const uint8_t *)W->shown;
	const uint32_t page = SECTOR_ROWS * SECTOR_COLUMNS;
	const uint32_t before = W->sector;

	if(!(W->read & READ_DATA) || !W->sectors)
	{
		put(2, ROWS_AT, TEXT, "NO DATA TRACK");
		return;
	}
	if((W->pressed & PAD_RIGHT) && W->sector + 1 < W->sectors) W->sector++;
	if((W->pressed & PAD_LEFT) && W->sector) W->sector--;
	if(W->pressed & PAD_DOWN) W->sector_from = (W->sector_from + page) % SECTOR_BYTES;
	if(W->pressed & PAD_UP) W->sector_from = (W->sector_from + SECTOR_BYTES - page) % SECTOR_BYTES;
	if(W->sector >= W->sectors) W->sector = W->sectors - 1;
	if(fresh || W->sector != before)
	{
		if(fresh) W->sector_from = 0;
		disc_try(sector_read);
	}
	put(2, ROWS_AT, TEXT_DIM, "SECTOR        OF       ADDRESS");
	put_dec(9, ROWS_AT, TEXT, W->sector, 6, ' ');
	put_dec(18, ROWS_AT, TEXT, W->sectors, 6, ' ');
	put_hex(33, ROWS_AT, TEXT, W->sector + FAD_FIRST, 5);
	if(W->why) return;
	for(uint32_t row = 0; row < SECTOR_ROWS; row++)
	{
		const uint32_t at = W->sector_from + row * SECTOR_COLUMNS, y = ROWS_AT + 2 + row;
		put_hex(2, y, TEXT_DIM, at, 3);
		for(uint32_t i = 0; i < SECTOR_COLUMNS; i++) put_hex(6 + i * 3, y, TEXT, shown[at + i], 2);
		put_bytes(30, y, TEXT_TITLE, shown + at, SECTOR_COLUMNS);
	}
}

void disc_screen(void)
{
	static const char * const tabs[TABS] = { " INFO ", " TRACKS ", " FILES ", " SECTORS " };
	static const char * const hints[TABS] =
	{
		"LEFT RIGHT: PAGE   START: READ AGAIN", "LEFT RIGHT: PAGE   UP DOWN: MOVE",
		"LEFT RIGHT: PAGE   A: OPEN", "LEFT RIGHT: SECTOR   UP DOWN: MOVE",
	};
	uint32_t tab = TAB_INFO;
	int again = 1, fresh = 1;

	for(;;)
	{
		if(again)
		{
			screen_title(TITLE_DISC);
			put_panel(1, PANEL_AT, TEXT_COLUMNS - 2, PANEL_ROWS);
			put(2, ROWS_AT, TEXT, "READING...");
			vblank_wait();
			text_show();
			W->read = W->entries = W->track_top = W->sector = W->sectors = 0;
			disc_try(disc_read);
			again = 0;
			fresh = 1;
			W->pressed = 0;
		}
		screen_title(TITLE_DISC);
		put_panel(1, PANEL_AT, TEXT_COLUMNS - 2, PANEL_ROWS);
		for(uint32_t i = 0, x = 2; i < TABS; i++) x = put(x, TABS_AT, i == tab ? TEXT_LIT : TEXT_MARK, tabs[i]) + 1;
		put(2, HINT_AT, TEXT_DIM, hints[tab]);
		put(2, HINT_AT + 1, TEXT_DIM, tab == TAB_SECTORS ? "B: FILES" : "B: BACK");
		uint32_t next = tab;
		switch(tab)
		{
			case TAB_INFO: info_page(); break;
			case TAB_TRACKS: tracks_page(); break;
			case TAB_FILES: if(files_page()) next = TAB_SECTORS; break;
			default: sectors_page(fresh); break;
		}
		fresh = 0;
		if(W->why)
		{
			const char *line = text_of(fail_line(W->why));
			uint32_t n = 0;
			while(line[n]) n++;
			put_name(1, HINT_AT - 1, TEXT_LIT, line, n > 38 ? 38 : n);
		}
		if(next == tab)
		{
			screen_frame();
			/* L and R turn every page's leaf; the directions do too where they have no other use, for a pad without them. */
			const uint16_t back = PAD_L | (tab == TAB_SECTORS ? 0 : PAD_LEFT), on = PAD_R | (tab == TAB_SECTORS ? 0 : PAD_RIGHT);
			if(W->pressed & back) next = tab ? tab - 1 : tab;
			if(W->pressed & on) next = tab + 1 < TABS ? tab + 1 : tab;
			if(W->pressed & PAD_B)
			{
				if(tab != TAB_SECTORS) return;
				next = TAB_FILES;
			}
			again = tab != TAB_SECTORS && (W->pressed & PAD_START);
		}
		if(next != tab)
		{
			tab = next;
			fresh = 1;
			W->pressed = 0;		/* a press is for the page it was made on */
		}
	}
}
