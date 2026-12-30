/*
 * Name:        text.c
 * Description: What the ROM draws. Characters: the VDP2's NBG0 as 40 by 28 cells of 8 by 8 dots; what is put goes to a
 *              copy in work RAM, and text_show takes it to the screen whole. Behind them, for the menu, NBG1 as a bitmap with
 *              art.py's picture, which the panels let through by the VDP2's colour calculation, and over it a controller of pads.py's.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    30-12-2026
 * Author:      Sebastian Toyos
 *
 * Source: the VDP2 User's Manual (ST-058-R2).
 */

#include "rom.h"

#define CYCA0L		REG16(0x25F80010)
#define CYCA0U		REG16(0x25F80012)
#define CYCB0L		REG16(0x25F80018)
#define CYCB0U		REG16(0x25F8001A)
#define BGON		REG16(0x25F80020)
#define CHCTLA		REG16(0x25F80028)
#define BMPNA		REG16(0x25F8002C)
#define PNCN0		REG16(0x25F80030)
#define MPOFN		REG16(0x25F8003C)
#define MPABN0		REG16(0x25F80040)
#define MPCDN0		REG16(0x25F80042)
#define CCCTL		REG16(0x25F800EC)
#define SFCCMD		REG16(0x25F800EE)
#define PRINA		REG16(0x25F800F8)
#define CCRNA		REG16(0x25F80108)
#define SCYIN1		REG16(0x25F80084)
#define VDP2_REGS_BYTES	0x120

#define VDP1_VRAM	0x25C00000
#define VDP1_END	0x8000		/* a command table's CMDCTRL that ends the drawing (ST-013-R3) */
#define VDP1_TVMR	REG16(0x25D00000)
#define VDP1_FBCR	REG16(0x25D00002)
#define VDP1_PTMR	REG16(0x25D00004)
#define VDP1_EWDR	REG16(0x25D00006)
#define VDP1_EWLR	REG16(0x25D00008)
#define VDP1_EWRR	REG16(0x25D0000A)
#define VDP1_USED	0x10800		/* what cubes.c and music.c write */

/* VRAM: the back screen's colour in the first word; the characters, 32 bytes each, with an empty one, whose dots are
 * all code 0, before them; the map, a page of 64 by 64 cells of a word. */
#define CELL_BYTES	32
#define CELL_EMPTY	0x7F
#define CELL_FIRST	0x80		/* 80H to 88H: a bar's 0 to 8 columns; A0H on: the characters from 20H */
#define CELL_CORNER	0x89		/* a panel's, the one on the left and above */
#define CELL_CODES	0x10		/* 10H to 6FH: texts.py's characters, 80H to DFH */
#define CELL_TITLES	0x100		/* art.py's titles, one behind another */
#define FLIP_H		0x400		/* in the map's word (table 4.6) */
#define FLIP_V		0x800
#define BAR_COLUMNS	8
#define MAP_AT		0x4000
#define MAP_SIDE	64
#define MAP_NUMBER	(MAP_AT / (MAP_SIDE * MAP_SIDE * 2))
#define VRAM_USED	0x8400		/* the map, and cubes.c's waves behind it */
#define STYLES		5
#define STYLE_TITLE	5
#define PALETTES	6
#define PALETTE		16

/* The picture: a bitmap of 512 by 256 dots of a byte in bank B0, its colours CRAM's 256 to 511. */
#define BITMAP		(VDP2_VRAM + 0x40000)
#define BITMAP_WIDTH	512
#define BITMAP_BYTES	(BITMAP_WIDTH * 448)	/* scene_floor's: the sky's 224 lines and the floor's */
#define BITMAP_CRAM	(VDP2_CRAM + 256 * 2)
#define CRAM_USED	(705 * 2)	/* cubes.c's reflections and music.c's too */
#define ART_COLOURS	128
#define ART_WIDTH	320
#define ART_HEIGHT	224
#define WAVE_ROOM	16
#define SKY_LINES	224
#define STAR_LINES	18		/* the picture's first ones, over the planet and its rings */

/* pads.bin (pads.py has it told), and the controller that is up: its dots unpacked in work RAM, for what moves over them to be
 * drawn and taken off. */
struct part { uint16_t x, y, reach, shape; };
#define PICTURE_INKS	6
struct picture { uint32_t at; struct part part[PICTURE_PARTS]; uint16_t resting[PICTURE_BUTTONS][PICTURE_INKS]; };
struct shape { uint32_t at; uint16_t side, nothing; };
#define PICTURES	2
#define PICTURE_X	32
#define PICTURE_Y	40
#define PICTURE_WIDTH	256
#define PICTURE_HEIGHT	128
#define PART_NONE	0xFFFF
#define SHAPE_MOST	28		/* pads.py's largest of SIDES, to a multiple of 4 */
#define PICTURE_BODY	1		/* a dot's codes: BODY, its SHADES, and INKS for each button */
#define PICTURE_SHADES	44
extern const uint8_t pictures[];
#define PICTURE(n)	((const struct picture *)pictures + (n))
#define SHAPE(n)	((const struct shape *)PICTURE(PICTURES) + (n))
struct picture_work
{
	uint8_t dots[PICTURE_WIDTH * PICTURE_HEIGHT];	/* the background's where the controller has none */
	int32_t which;
	int32_t x[PICTURE_PARTS], y[PICTURE_PARTS];	/* the middle of each part now, in the picture */
	int32_t parts, side[PICTURE_PARTS];
	uint32_t shape[PICTURE_PARTS][SHAPE_MOST * SHAPE_MOST / 4];	/* their dots, read every frame: the ROM is slower */
};
#define P		((struct picture_work *)PICTURE_WORK)

/* A colour of CRAM's: bit 15 says the VDP2 mixes it with the screen behind (ST-058-R2, special colour calculation mode 3). */
#define RGB(r, g, b)	((uint16_t)((b) << 10 | (g) << 5 | (r)))
#define MIXED		0x8000
#define AMBER		RGB(31, 23, 7)

#define COPY		((uint16_t *)ROM_WORK)

extern const uint8_t font[95][8];
/* texts.bin (texts.py): 96 characters, how many texts there are, a long, and each one: its English's hash, in order, and where
 * it is in the other five languages. */
extern const uint8_t texts[];
#define CODES		0x60
struct text { uint32_t hash; uint16_t at[LANGUAGES - 1], nothing; };
#define TEXTS		(*(const uint32_t *)(texts + CODES * 8))
#define TEXT_LIST	((const struct text *)(texts + CODES * 8 + 4))
#define LANGUAGE	(((const struct state *)STATE_AT)->language)

/* The compiler asks for these two by itself, for a structure's copy or its start. */
void *memcpy(void *to, const void *from, unsigned long n);
void *memset(void *to, int value, unsigned long n);

void *memcpy(void *to, const void *from, unsigned long n)
{
	for(unsigned long i = 0; i < n; i++) ((uint8_t *)to)[i] = ((const uint8_t *)from)[i];
	return to;
}

void *memset(void *to, int value, unsigned long n)
{
	for(unsigned long i = 0; i < n; i++) ((uint8_t *)to)[i] = (uint8_t)value;
	return to;
}

/* The two picture chips as no power on leaves them by itself: a console's registers and memories start with anything.
 * VDP2: every register at 0 but the display on, the scroll screens' zoom at 1 (N0 and N1: a program that never sets it has it so
 * on the console, docs/first-state.md) and no access in the cycle patterns; the back screen is black. VDP1: nothing to
 * draw. */
void picture_start(void)
{
	static const uint16_t set[][2] = { { 0x78, 1 }, { 0x7C, 1 }, { 0x88, 1 }, { 0x8C, 1 }, { 0x00, TVMD_DISP } };

	REG16(VDP2_VRAM) = 0;
	for(uint32_t i = 0; i < VDP2_REGS_BYTES; i += 2) REG16(VDP2_REGS + i) = i >= 0x10 && i < 0x20 ? 0xFFFF : 0;
	for(uint32_t i = 0; i < sizeof set / sizeof set[0]; i++) REG16(VDP2_REGS + set[i][0]) = set[i][1];
	REG16(VDP1_VRAM) = VDP1_END;
	VDP1_PTMR = 0;
	VDP1_TVMR = 0;
	VDP1_FBCR = 0;
	VDP1_EWDR = 0;
	VDP1_EWLR = 0;
	VDP1_EWRR = 0;
}

/* A character of 16 colours, 4 bits a dot, the left one in the upper bits: code 1 its strokes, 3 their shadow, a dot to the
 * right and below, and 2 its paper. */
static void cell_put(uint32_t cell, const uint8_t rows[8])
{
	for(uint32_t y = 0; y < 8; y++)
	{
		const uint32_t shadow = y ? (uint32_t)rows[y - 1] << 1 : 0;
		uint32_t line = 0;
		for(uint32_t x = 0; x < 8; x++) line = line << 4 | (rows[y] >> x & 1 ? 1 : shadow >> x & 1 ? 3 : 2);
		REG32(VDP2_VRAM + cell * CELL_BYTES + y * 4) = line;
	}
}

void text_start(uint16_t back)
{
	/* Strokes, paper and shadow of each text_style. The papers of the first three are the panels'. */
	static const uint16_t colours[STYLES][3] =
	{
		{ RGB(30, 30, 31), RGB(1, 2, 7) | MIXED, RGB(0, 0, 1) }, { RGB(16, 19, 25), RGB(1, 2, 7) | MIXED, RGB(0, 0, 1) },
		{ AMBER, RGB(1, 2, 7) | MIXED, RGB(0, 0, 1) }, { RGB(3, 2, 6), AMBER, AMBER },
		{ RGB(20, 22, 27), RGB(6, 8, 15), RGB(6, 8, 15) },
	};
	static const uint8_t corner[8] = { 5, 3, 2, 1, 1, 0, 0, 0 };	/* a round one: the dots each row leaves out */

	picture_start();
	for(uint32_t s = 0; s < STYLES; s++)
	{
		for(uint32_t i = 0; i < 3; i++) REG16(VDP2_CRAM + (s * PALETTE + 1 + i) * 2) = colours[s][i];
		REG16(VDP2_CRAM + (s * PALETTE + 12) * 2) = colours[TEXT][1];
	}
	/* A title: its dark edge, the letters from white above to a pale blue below, and the steps between both. */
	REG16(VDP2_CRAM + (STYLE_TITLE * PALETTE + 3) * 2) = RGB(1, 1, 4);
	for(uint32_t i = 0; i < 8; i++) REG16(VDP2_CRAM + (STYLE_TITLE * PALETTE + 4 + i) * 2) = RGB(31 - i, 31 - i * 3 / 4, 31);
	for(uint32_t i = 0; i < 3; i++) REG16(VDP2_CRAM + (STYLE_TITLE * PALETTE + 12 + i) * 2) = RGB(8 + i * 7, 9 + i * 7, 13 + i * 7);
	for(uint32_t i = 0; i < CELL_BYTES; i += 4) REG32(VDP2_VRAM + CELL_EMPTY * CELL_BYTES + i) = 0;
	for(uint32_t n = 0; n <= BAR_COLUMNS; n++)
	{
		/* The panel's colour above and below, so one under another don't touch. */
		for(uint32_t y = 0; y < 8; y++)
			REG32(VDP2_VRAM + (CELL_FIRST + n) * CELL_BYTES + y * 4) =
				y && y < 7 ? 0x22222222u - (n ? 0x11111111u << (BAR_COLUMNS - n) * 4 : 0) : 0xCCCCCCCCu;
	}
	for(uint32_t y = 0; y < 8; y++) REG32(VDP2_VRAM + CELL_CORNER * CELL_BYTES + y * 4) = 0x22222222u >> corner[y] * 4;
	for(uint32_t c = 0; c < sizeof font / sizeof font[0]; c++) cell_put(CELL_FIRST + ' ' + c, font[c]);
	for(uint32_t c = 0; c < CODES; c++) cell_put(CELL_CODES + c, texts + c * 8);
	text_language();
	for(uint32_t i = 0; i < MAP_SIDE * MAP_SIDE; i++) REG16(VDP2_VRAM + MAP_AT + i * 2) = CELL_EMPTY;
	text_clear();
	REG16(VDP2_VRAM) = back;
	CYCA0L = 0x04EE;	/* NBG0's map, then its characters; the rest the SH-2's (table 3.3) */
	CYCA0U = 0xEEEE;
	PNCN0 = 0x8000;		/* a word a cell: the palette in bits 15-12, flips in 11-10, the character in 9-0 */
	MPABN0 = MAP_NUMBER << 8 | MAP_NUMBER;
	MPCDN0 = MAP_NUMBER << 8 | MAP_NUMBER;
	PRINA = 7;
	BGON = 1;
}

/* The picture is written: it and the characters over it are shown. `size`: CHCTLA, that says how large a bitmap it is. */
static void scene_on(uint16_t size)
{
	CYCB0L = 0x55EE;	/* NBG1's dots, two reads for a byte each (table 3.3) */
	CYCB0U = 0xEEEE;
	CHCTLA = size;		/* NBG1: 256 colours */
	BMPNA = 0x0100;		/* its colours from 256 on */
	MPOFN = 0x0020;		/* and its dots from 40000H on, in units of 20000H */
	PRINA = 0x0107;		/* behind the characters, and the cubes (cubes.c) */
	SFCCMD = 3;		/* NBG0 is mixed where its colour's bit 15 is 1: the panels, not what is written on them */
	CCRNA = 7;		/* 24 parts of the panel and 8 of what is behind it: more, and the planet hides the words */
	CCCTL = 1;
	BGON = 3;
	TVMD = TVMD_DISP;
}

void scene_start(void)
{
	const uint8_t *dots = art + ART_COLOURS * 2;

	text_start(0);
	TVMD = 0;	/* the picture comes on whole */
	scene_dim(0);
	/* The controllers' body: a grey, bluer the darker it is (pads.py's body_colour). */
	for(uint32_t i = 0; i < PICTURE_SHADES; i++)
	{
		const uint32_t red = (i * 30 + 10) / 43, green = (i * 30 + 21) / 43 + 1, blue = 4 + i * 28 / 43;
		REG16(BITMAP_CRAM + (ART_COLOURS + PICTURE_BODY + i) * 2) = RGB(red, green > 31 ? 31 : green, blue > 31 ? 31 : blue);
	}
	picture_light(0);
	for(uint32_t y = 0; y < ART_HEIGHT; y++, dots += ART_WIDTH)
	{
		const uint32_t line = BITMAP + y * BITMAP_WIDTH;
		for(uint32_t x = 0; x < ART_WIDTH; x += 4) REG32(line + x) = *(const uint32_t *)(dots + x);
		/* Past each side the last dot again, for the lines that the waves move. */
		for(uint32_t x = 0; x < WAVE_ROOM; x += 4)
		{
			REG32(line + ART_WIDTH + x) = dots[ART_WIDTH - 1] * 0x01010101u;
			REG32(line + BITMAP_WIDTH - WAVE_ROOM + x) = dots[0] * 0x01010101u;
		}
	}
	scene_on(0x1200);	/* a bitmap of 512 by 256 */
}

void scene_floor(const uint16_t colours[16], const uint8_t *dots)
{
	const uint8_t *sky = art + ART_COLOURS * 2;

	text_start(0);
	TVMD = 0;
	scene_dim(0);
	for(uint32_t i = 0; i < 16; i++) REG16(BITMAP_CRAM + (ART_COLOURS + i) * 2) = colours[i];
	for(uint32_t y = 0; y < SKY_LINES; y++)
	{
		/* The menu's sky, whose last line is over the horizon, and above it its first lines again and again, each time moved. */
		const uint32_t from = y < SKY_LINES / 2 ? y % STAR_LINES : y - SKY_LINES / 2, move = y < SKY_LINES / 2 ? 20 + y / STAR_LINES * 92 : 0;
		for(uint32_t x = 0; x < ART_WIDTH; x += 4) REG32(BITMAP + y * BITMAP_WIDTH + x) = *(const uint32_t *)(sky + from * ART_WIDTH + (x + move) % ART_WIDTH);
	}
	for(uint32_t y = 0; y < ART_HEIGHT; y++)
		for(uint32_t x = 0; x < ART_WIDTH; x += 4, dots += 2)
			REG32(BITMAP + (SKY_LINES + y) * BITMAP_WIDTH + x) = (ART_COLOURS * 0x01010101u) + ((uint32_t)(dots[0] >> 4) << 24 | (uint32_t)(dots[0] & 15) << 16 |
				(uint32_t)(dots[1] >> 4) << 8 | (dots[1] & 15));
	scene_on(0x1600);	/* a bitmap of 512 by 512 */
}

void scene_board(uint16_t back, uint32_t x, uint32_t y, uint32_t width, uint32_t height)
{
	static const uint8_t round[8] = { 5, 3, 2, 1, 1, 0, 0, 0 };	/* what each row leaves out at a corner */
	static const uint8_t inks[][3] = { { 31, 25, 9 }, { 30, 30, 31 }, { 17, 20, 27 } };	/* enum board_ink's */
	static const uint8_t panel[3] = { 2, 3, 9 };

	text_start(back);
	TVMD = 0;
	for(uint32_t i = 0; i < BITMAP_WIDTH * 256; i += 4) REG32(BITMAP + i) = 0;
	REG16(BITMAP_CRAM + 2) = RGB(panel[0], panel[1], panel[2]);
	for(uint32_t i = 0; i < sizeof inks / sizeof inks[0]; i++)
		for(uint32_t part = 1; part < 4; part++)
		{
			uint32_t c[3];
			for(uint32_t j = 0; j < 3; j++) c[j] = (panel[j] * (3 - part) + inks[i][j] * part) / 3;
			REG16(BITMAP_CRAM + (2 + i * 3 + part - 1) * 2) = RGB(c[0], c[1], c[2]);
		}
	for(uint32_t row = 0; row < height; row++)
	{
		const uint32_t edge = row < height - 1 - row ? row : height - 1 - row, out = edge < 8 ? round[edge] : 0;
		for(uint32_t i = out; i < width - out; i++) board_dot(x + i, y + row, 1);
	}
	scene_on(0x1200);
}

void board_dot(uint32_t x, uint32_t y, uint32_t colour)
{
	if(x < BITMAP_WIDTH && y < 256) REG8(BITMAP + y * BITMAP_WIDTH + x) = (uint8_t)colour;
}

void scene_look(uint32_t down)
{
	SCYIN1 = (uint16_t)down;
}

void text_end(void)
{
	picture_start();
	for(uint32_t i = 0; i < VRAM_USED; i += 4) REG32(VDP2_VRAM + i) = 0;
	for(uint32_t i = 0; i < BITMAP_BYTES; i += 4) REG32(BITMAP + i) = 0;
	for(uint32_t i = 0; i < CRAM_USED; i += 2) REG16(VDP2_CRAM + i) = 0;
	for(uint32_t i = 0; i < VDP1_USED; i += 4) REG32(VDP1_VRAM + i) = 0;
	REG16(VDP1_VRAM) = VDP1_END;
	for(uint32_t i = 0; i < TEXT_COLUMNS * TEXT_ROWS; i++) COPY[i] = 0;
}

void text_clear(void)
{
	for(uint32_t i = 0; i < TEXT_COLUMNS * TEXT_ROWS; i++) COPY[i] = CELL_EMPTY;
}

void text_show(void)
{
	for(uint32_t y = 0; y < TEXT_ROWS; y++)
		for(uint32_t x = 0; x < TEXT_COLUMNS; x++)
			REG16(VDP2_VRAM + MAP_AT + (y * MAP_SIDE + x) * 2) = COPY[y * TEXT_COLUMNS + x];
}

static void put_cell(uint32_t x, uint32_t y, enum text_style style, uint32_t cell)
{
	if(x < TEXT_COLUMNS && y < TEXT_ROWS) COPY[y * TEXT_COLUMNS + x] = (uint16_t)((uint32_t)style << 12 | cell);
}

static void put_char(uint32_t x, uint32_t y, enum text_style style, uint8_t c)
{
	put_cell(x, y, style, c >= 0x80 && c < 0x80 + CODES ? CELL_CODES + c - 0x80 : CELL_FIRST + (c >= ' ' && c < 0x7F ? c : '.'));
}

const char *text_of(const char *s)
{
	uint32_t hash = 5381, low = 0, high = TEXTS;

	if(!LANGUAGE) return s;
	for(const char *c = s; *c; c++) hash = (hash * 33) ^ (uint8_t)*c;
	while(low < high)
	{
		const uint32_t middle = (low + high) / 2;
		if(TEXT_LIST[middle].hash == hash) return (const char *)texts + TEXT_LIST[middle].at[LANGUAGE - 1];
		if(TEXT_LIST[middle].hash < hash) low = middle + 1;
		else high = middle;
	}
	return s;
}

void text_language(void)
{
	const struct titles *titles = &ART_TITLES[LANGUAGE];
	const uint32_t *from = (const uint32_t *)((const uint8_t *)(ART_TITLES + LANGUAGES) + titles->from * CELL_BYTES);
	uint32_t cells = 0;

	for(uint32_t i = 0; i < CUBES; i++) cells += titles->width[i] * 2u;
	for(uint32_t i = 0; i < cells * CELL_BYTES / 4; i++) REG32(VDP2_VRAM + CELL_TITLES * CELL_BYTES + i * 4) = from[i];
}

void put_bytes(uint32_t x, uint32_t y, enum text_style style, const uint8_t *s, uint32_t n)
{
	/* A disc may hold any byte: what isn't a character is a dot. */
	for(; n--; s++) put_char(x++, y, style, *s < 0x80 ? *s : '.');
}

uint32_t put(uint32_t x, uint32_t y, enum text_style style, const char *s)
{
	for(s = text_of(s); *s; s++) put_char(x++, y, style, (uint8_t)*s);
	return x;
}

void put_name(uint32_t x, uint32_t y, enum text_style style, const char *s, uint32_t n)
{
	while(n-- && *s) put_char(x++, y, style, (uint8_t)*s++);
}

void put_hex(uint32_t x, uint32_t y, enum text_style style, uint32_t value, uint32_t digits)
{
	while(digits--)
	{
		put_char(x + digits, y, style, (uint8_t)"0123456789ABCDEF"[value & 15]);
		value >>= 4;
	}
}

void put_dec(uint32_t x, uint32_t y, enum text_style style, uint32_t value, uint32_t digits, char fill)
{
	for(uint32_t i = 0; i < digits; i++)
	{
		put_char(x + digits - 1 - i, y, style, value || !i ? (uint8_t)('0' + value % 10) : (uint8_t)fill);
		value /= 10;
	}
}

/* A frame address as minutes, seconds and frames of 1/75. */
void put_time(uint32_t x, uint32_t y, enum text_style style, uint32_t frames)
{
	put_dec(x, y, style, frames / 75 / 60, 2, '0');
	put(x + 2, y, style, ":");
	put_dec(x + 3, y, style, frames / 75 % 60, 2, '0');
	put(x + 5, y, style, ":");
	put_dec(x + 6, y, style, frames % 75, 2, '0');
}

void put_bar(uint32_t x, uint32_t y, enum text_style style, uint32_t value, uint32_t cells)
{
	const uint32_t columns = (value * cells * BAR_COLUMNS + 128) / 256;

	for(uint32_t i = 0; i < cells; i++)
	{
		const uint32_t from = i * BAR_COLUMNS;
		put_cell(x + i, y, style, CELL_FIRST + (columns <= from ? 0 : columns - from > BAR_COLUMNS ? BAR_COLUMNS : columns - from));
	}
}

void put_panel(uint32_t x, uint32_t y, uint32_t width, uint32_t height)
{
	const uint32_t right = x + width - 1, below = y + height - 1;

	for(uint32_t row = y; row <= below; row++)
		for(uint32_t column = x; column <= right; column++) put_cell(column, row, TEXT, CELL_FIRST + ' ');
	put_cell(x, y, TEXT, CELL_CORNER);
	put_cell(right, y, TEXT, CELL_CORNER | FLIP_H);
	put_cell(x, below, TEXT, CELL_CORNER | FLIP_V);
	put_cell(right, below, TEXT, CELL_CORNER | FLIP_H | FLIP_V);
}

void put_title(uint32_t x, uint32_t y, uint32_t which)
{
	const uint16_t *width = ART_TITLES[LANGUAGE].width;
	uint32_t cell = CELL_TITLES;

	for(uint32_t i = 0; i < which; i++) cell += width[i] * 2u;
	for(uint32_t row = 0; row < 2; row++)
		for(uint32_t i = 0; i < width[which]; i++) put_cell(x + i, y + row, (enum text_style)STYLE_TITLE, cell++);
}

void put_large(uint32_t x, uint32_t y, uint32_t colours, const uint8_t *dots, uint32_t width, uint32_t at)
{
	/* A palette that no text has, from its letters' middle on lighter above and darker below. */
	static const uint16_t light[2][3] = { { 31, 31, 31 }, { 31, 27, 12 } }, less[2][3] = { { 2, 1, 0 }, { 0, 2, 1 } };
	const uint32_t palette = PALETTES + colours, cell = CELL_TITLES + at;

	for(uint32_t i = 0; i < width * 2 * CELL_BYTES; i += 4) REG32(VDP2_VRAM + cell * CELL_BYTES + i) = *(const uint32_t *)(dots + i);
	REG16(VDP2_CRAM + (palette * PALETTE + 3) * 2) = RGB(1, 1, 4);
	for(uint32_t i = 0; i < 11; i++)
	{
		const uint32_t k = i < 8 ? i : 4, part = i < 8 ? 4 : i - 7;	/* the letter's, and then the steps to it from its edge */
		uint32_t c[3];
		for(uint32_t j = 0; j < 3; j++) c[j] = (light[colours][j] - less[colours][j] * k) * part / 4;
		REG16(VDP2_CRAM + (palette * PALETTE + 4 + i) * 2) = RGB(c[0], c[1], c[2]);
	}
	for(uint32_t row = 0; row < 2; row++)
		for(uint32_t i = 0; i < width; i++) put_cell(x + i, y + row, (enum text_style)palette, cell + row * width + i);
}

void put_glow(uint32_t frame)
{
	const uint32_t phase = frame / 4 % 16, up = phase < 8 ? phase : 15 - phase;	/* 0 to 7 and back, in about a second */
	const uint16_t colour = (uint16_t)(AMBER + RGB(0, up / 2, up));

	REG16(VDP2_CRAM + (TEXT_LIT * PALETTE + 2) * 2) = colour;
	REG16(VDP2_CRAM + (TEXT_LIT * PALETTE + 3) * 2) = colour;
}

void scene_dim(int dim)
{
	for(uint32_t i = 0; i < ART_COLOURS; i++)
	{
		uint32_t colour = (uint32_t)art[i * 2] << 8 | art[i * 2 + 1];
		if(dim) colour = (colour >> 1 & 0x3DEF) - (colour >> 3 & 0x0C63);	/* three eighths of each of its three */
		REG16(BITMAP_CRAM + i * 2) = (uint16_t)colour;
	}
}

/* That much of the picture on the screen, with its parts over it, each line in one go, so nothing blinks. For speed: a
 * controller whose six axes move is redrawn within the frame. */
static void __attribute__((optimize("O2"))) picture_draw(int32_t left, int32_t above, int32_t right, int32_t below)
{
	uint32_t line[PICTURE_WIDTH / 4];

	left = left < 0 ? 0 : left >> 2;
	right = right > PICTURE_WIDTH ? PICTURE_WIDTH / 4 : (right + 3) >> 2;
	above = above < 0 ? 0 : above;
	below = below > PICTURE_HEIGHT ? PICTURE_HEIGHT : below;
	const int32_t parts = P->parts;
	for(int32_t y = above; y < below; y++)
	{
		const uint32_t *whole = (const uint32_t *)(P->dots + y * PICTURE_WIDTH);
		volatile uint32_t *to = (volatile uint32_t *)(BITMAP + (uint32_t)(PICTURE_Y + y) * BITMAP_WIDTH + PICTURE_X);
		for(int32_t x = left; x < right; x++) line[x] = whole[x];
		for(int32_t i = 0; i < parts; i++)
		{
			const int32_t side = P->side[i], row = y - P->y[i] + (side >> 1);
			int32_t x = P->x[i] - (side >> 1), end = x + side;
			if(row < 0 || row >= side || x >= right * 4 || end <= left * 4) continue;
			const uint8_t *dot = (const uint8_t *)P->shape[i] + row * side;
			if(x < left * 4)
			{
				dot += left * 4 - x;
				x = left * 4;
			}
			if(end > right * 4) end = right * 4;
			for(uint8_t *at = (uint8_t *)line + x, *last = (uint8_t *)line + end; at < last; at++)
			{
				const uint32_t d = *dot++;
				if(d) *at = (uint8_t)d;
			}
		}
		for(int32_t x = left; x < right; x++) to[x] = line[x];
	}
}

/* Where a part is: by its reach each way. */
static void part_at(uint32_t i, int32_t x, int32_t y)
{
	const struct part *part = &PICTURE(P->which)->part[i];

	P->x[i] = part->x + ((x * part->reach + 64) >> 7);
	P->y[i] = part->y + ((y * part->reach + 64) >> 7);
}

void picture_put(int which)
{
	const uint8_t *from = which < 0 ? 0 : pictures + PICTURE(which)->at;
	uint32_t n = 0;

	P->which = which;
	for(uint32_t y = 0; y < PICTURE_HEIGHT; y++)
	{
		const uint8_t *behind = art + ART_COLOURS * 2 + (PICTURE_Y + y) * ART_WIDTH + PICTURE_X;
		for(uint32_t x = 0; x < PICTURE_WIDTH; x++)
		{
			if(from && !n) n = *from & 0x80 ? *from++ & 0x7F : 1;
			P->dots[y * PICTURE_WIDTH + x] = from && *from ? (uint8_t)(ART_COLOURS + *from) : behind[x];
			if(from && !--n) from++;
		}
	}
	P->parts = 0;
	for(uint32_t i = 0; which >= 0 && i < PICTURE_PARTS && PICTURE(which)->part[i].shape != PART_NONE; i++)
	{
		const struct shape *shape = SHAPE(PICTURE(which)->part[i].shape);
		const uint8_t *dot = pictures + shape->at;
		P->parts++;
		P->side[i] = shape->side;
		for(int32_t n = 0; n < shape->side * shape->side; n++) ((uint8_t *)P->shape[i])[n] = dot[n] ? (uint8_t)(ART_COLOURS + dot[n]) : 0;
		part_at(i, 0, 0);
	}
	picture_draw(0, 0, PICTURE_WIDTH, PICTURE_HEIGHT);
}

void picture_move(uint32_t i, int32_t x, int32_t y)
{
	const int32_t was_x = P->x[i], was_y = P->y[i];

	if((int32_t)i >= P->parts) return;
	part_at(i, x, y);
	if(P->x[i] == was_x && P->y[i] == was_y) return;
	const int32_t half = P->side[i] >> 1;
	picture_draw((P->x[i] < was_x ? P->x[i] : was_x) - half, (P->y[i] < was_y ? P->y[i] : was_y) - half,
		(P->x[i] > was_x ? P->x[i] : was_x) + half, (P->y[i] > was_y ? P->y[i] : was_y) + half);
}

void picture_light(uint32_t buttons)
{
	/* From dark to light, between the button and its letter, and the letter (pads.py's PRESSED; at rest each has its own). */
	static const uint16_t pressed[PICTURE_INKS] =
		{ RGB(18, 6, 0), RGB(27, 11, 0), RGB(31, 17, 2), RGB(31, 26, 13), RGB(18, 9, 2), RGB(5, 2, 2) };
	const uint16_t (*resting)[PICTURE_INKS] = PICTURE(P->which < 0 ? 0 : P->which)->resting;

	for(uint32_t i = 0; i < PICTURE_BUTTONS * PICTURE_INKS; i++)
		REG16(BITMAP_CRAM + (ART_COLOURS + PICTURE_BODY + PICTURE_SHADES + i) * 2) =
			buttons >> i / PICTURE_INKS & 1 ? pressed[i % PICTURE_INKS] : resting[i / PICTURE_INKS][i % PICTURE_INKS];
}
