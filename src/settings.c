/*
 * Name:        settings.c
 * Description: What the console keeps with its battery: the SMPC's clock and its four bytes of memory, with the language and
 *              what this ROM does at power on; and the menu's screen that changes them, each as it is moved.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 *
 * Sources: the SMPC User's Manual (ST-169-R1) for the clock and the memory (p. 38 to 46); saturn-fullset's docs/decisions.md,
 * "The console's language is the low nibble of SMEM4" (#38).
 */

#include "rom.h"

#define SETTIME		0x16
#define SETSMEM		0x17
/* The status's bytes (ST-169-R1 p. 38 to 41): the clock was set since the battery was put in, its seven, and the memory's four. */
#define STATUS_FLAGS	0
#define CLOCK_SET	0x80
#define STATUS_CLOCK	1
#define STATUS_MEMORY	12
#define CLOCK_BYTES	7
#define MEMORY_BYTES	4
#define MEMORY_LANGUAGE	3
/* What to do at power on, in the first byte: this ROM's own, under a mark, so that what another one left there isn't taken for
 * it. A 3 there changes nothing in the console's BIOS (#38). //? What that one keeps in the first three isn't known. */
#define MEMORY_START	0
#define START_MARK	0xB0

#define STATE		((struct state *)STATE_AT)

struct settings
{
	uint8_t status[STATUS_BYTES];
	uint32_t row;
};
#define S		((struct settings *)SCREEN_WORK)

enum row { ROW_LANGUAGE, ROW_START, ROW_DAY, ROW_MONTH, ROW_YEAR, ROW_HOUR, ROW_MINUTE, ROW_COUNT };

void settings_load(void)
{
	uint8_t status[STATUS_BYTES];

	STATE->language = STATE->start = 0;
	if(!status_read(status)) return;
	const uint32_t language = status[STATUS_MEMORY + MEMORY_LANGUAGE] & 0x0F, start = status[STATUS_MEMORY + MEMORY_START];
	if(language < LANGUAGES) STATE->language = language;
	if((start & 0xF0) == START_MARK && (start & 0x0F) < START_WAYS) STATE->start = start & 0x0F;
}

/* ---- the clock: its seven bytes are the year's two, the week day over the month, the day, the hour, the minute and the second,
 * in decimal digits but the month (p. 39) ---- */

static uint32_t digits(uint32_t v)
{
	return (v >> 4) * 10 + (v & 15);
}

static uint8_t as_digits(uint32_t v)
{
	return (uint8_t)(v / 10 << 4 | v % 10);
}

static uint32_t days_in(uint32_t year, uint32_t month)
{
	static const uint8_t days[12] = { 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 };

	return days[month - 1] + (month == 2 && !(year % 4) && (year % 100 || !(year % 400)));
}

/* 0 Sunday to 6 Saturday, by Sakamoto's method. */
static uint32_t week_day(uint32_t year, uint32_t month, uint32_t day)
{
	static const uint8_t before[12] = { 0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4 };

	if(month < 3) year--;
	return (year + year / 4 - year / 100 + year / 400 + before[month - 1] + day) % 7;
}

struct clock
{
	uint32_t year, month, day, hour, minute, second;
};

static void clock_get(struct clock *c)
{
	const uint8_t *at = S->status + STATUS_CLOCK;

	c->year = digits(at[0]) * 100 + digits(at[1]);
	c->month = at[2] & 15;
	c->day = digits(at[3]);
	c->hour = digits(at[4]);
	c->minute = digits(at[5]);
	c->second = digits(at[6]);
	/* One that was never set may say anything. */
	if(c->year < YEAR_FIRST || c->year > YEAR_LAST) c->year = YEAR_START;
	if(!c->month || c->month > 12) c->month = 1;
	if(!c->day || c->day > days_in(c->year, c->month)) c->day = 1;
	if(c->hour > 23) c->hour = 0;
	if(c->minute > 59) c->minute = 0;
	if(c->second > 59) c->second = 0;
}

static void clock_put(const struct clock *c)
{
	const uint8_t bytes[CLOCK_BYTES] =
	{
		as_digits(c->year / 100), as_digits(c->year % 100), (uint8_t)(week_day(c->year, c->month, c->day) << 4 | c->month),
		as_digits(c->day), as_digits(c->hour), as_digits(c->minute), as_digits(c->second),
	};
	smpc_call(SETTIME, bytes, CLOCK_BYTES);
}

/* ---- the screen ------------------------------------------------------------------------------------------------- */

/* From `low` to `low` + `count` - 1, round and round. */
static uint32_t turned(uint32_t v, int way, uint32_t low, uint32_t count)
{
	return low + (v - low + count + (uint32_t)way) % count;
}

static void change(int way)
{
	uint8_t memory[MEMORY_BYTES];
	struct clock c;

	clock_get(&c);
	switch(S->row)
	{
		case ROW_LANGUAGE: STATE->language = turned(STATE->language, way, 0, LANGUAGES); break;
		case ROW_START: STATE->start = turned(STATE->start, way, 0, START_WAYS); break;
		case ROW_DAY: c.day = turned(c.day, way, 1, days_in(c.year, c.month)); break;
		case ROW_MONTH: c.month = turned(c.month, way, 1, 12); break;
		case ROW_YEAR: c.year = turned(c.year, way, YEAR_FIRST, YEAR_LAST - YEAR_FIRST + 1); break;
		case ROW_HOUR: c.hour = turned(c.hour, way, 0, 24); break;
		default:
			c.minute = turned(c.minute, way, 0, 60);
			c.second = 0;		/* to set it by another clock */
			break;
	}
	if(S->row >= ROW_DAY)
	{
		if(c.day > days_in(c.year, c.month)) c.day = days_in(c.year, c.month);
		clock_put(&c);
	}
	else
	{
		/* The four go at once: what another ROM keeps in them stays. */
		for(uint32_t i = 0; i < MEMORY_BYTES; i++) memory[i] = S->status[STATUS_MEMORY + i];
		if(S->row == ROW_LANGUAGE) memory[MEMORY_LANGUAGE] = (uint8_t)((memory[MEMORY_LANGUAGE] & 0xF0) | STATE->language);
		else memory[MEMORY_START] = (uint8_t)(START_MARK | STATE->start);
		smpc_call(SETSMEM, memory, MEMORY_BYTES);
		if(S->row == ROW_LANGUAGE)
		{
			vblank_wait();
			text_language();
		}
	}
	status_read(S->status);
}

#define CLOCK_AT	5
#define ROWS_FROM	10
#define NAME_X		4
#define CHOICE_X	18

static void rows_put(const struct clock *c)
{
	/* Each in its own words, for who finds it in one that they can't read. */
	static const char * const languages[LANGUAGES] = { "ENGLISH", "DEUTSCH", "FRAN\x80" "AIS", "ESPA\x81OL", "ITALIANO", "\x82\x83\x84" };
	static const char * const starts[START_WAYS] = { "CARTRIDGE, DISC", "DISC", "MENU" };
	static const char * const names[ROW_COUNT] = { "LANGUAGE", "AT POWER ON", "DAY", "MONTH", "YEAR", "HOUR", "MINUTE" };
	static const uint8_t at[ROW_COUNT] = { 0, 2, 5, 6, 7, 9, 10 };

	for(uint32_t i = 0; i < ROW_COUNT; i++)
	{
		const uint32_t y = ROWS_FROM + at[i];
		const enum text_style style = i == S->row ? TEXT_LIT : TEXT;
		if(i == S->row) put(NAME_X - 1, y, style, "                                  ");
		put(NAME_X, y, i == S->row ? style : TEXT_DIM, names[i]);
		if(i == S->row) put(CHOICE_X - 2, y, style, "<");
		switch(i)
		{
			case ROW_LANGUAGE: put(CHOICE_X, y, style, languages[STATE->language]); break;
			case ROW_START: put(CHOICE_X, y, style, starts[STATE->start]); break;
			case ROW_DAY: put_dec(CHOICE_X, y, style, c->day, 2, ' '); break;
			case ROW_MONTH: put_dec(CHOICE_X, y, style, c->month, 2, ' '); break;
			case ROW_YEAR: put_dec(CHOICE_X, y, style, c->year, 4, ' '); break;
			case ROW_HOUR: put_dec(CHOICE_X, y, style, c->hour, 2, '0'); break;
			default: put_dec(CHOICE_X, y, style, c->minute, 2, '0'); break;
		}
		if(i == S->row) put(NAME_X + 31, y, style, ">");
	}
}

static void clock_show(const struct clock *c)
{
	static const char * const days[7] = { "SUNDAY", "MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY" };

	put(NAME_X, CLOCK_AT, TEXT, days[week_day(c->year, c->month, c->day)]);
	put_dec(CHOICE_X - 3, CLOCK_AT, TEXT, c->day, 2, '0');
	put(CHOICE_X - 1, CLOCK_AT, TEXT, "-");
	put_dec(CHOICE_X, CLOCK_AT, TEXT, c->month, 2, '0');
	put(CHOICE_X + 2, CLOCK_AT, TEXT, "-");
	put_dec(CHOICE_X + 3, CLOCK_AT, TEXT, c->year, 4, '0');
	put_dec(CHOICE_X + 10, CLOCK_AT, TEXT, c->hour, 2, '0');
	put(CHOICE_X + 12, CLOCK_AT, TEXT, ":");
	put_dec(CHOICE_X + 13, CLOCK_AT, TEXT, c->minute, 2, '0');
	put(CHOICE_X + 15, CLOCK_AT, TEXT, ":");
	put_dec(CHOICE_X + 16, CLOCK_AT, TEXT, c->second, 2, '0');
	if(!(S->status[STATUS_FLAGS] & CLOCK_SET)) put(NAME_X, CLOCK_AT + 1, TEXT_TITLE, "THE CLOCK WAS NEVER SET");
}

void settings_screen(void)
{
	uint16_t pressed = 0;

	S->row = 0;
	do
	{
		struct clock c;

		/* The clock's seconds, seen soon enough. */
		if(!(screen_count() & 15) || pressed) status_read(S->status);
		if((pressed & PAD_DOWN) && S->row + 1 < ROW_COUNT) S->row++;
		if((pressed & PAD_UP) && S->row) S->row--;
		if(pressed & PAD_LEFT) change(-1);
		if(pressed & (PAD_RIGHT | PAD_A)) change(1);
		clock_get(&c);
		screen_title(TITLE_SETTINGS);
		put_panel(2, CLOCK_AT - 1, TEXT_COLUMNS - 4, 4);
		put_panel(2, ROWS_FROM - 1, TEXT_COLUMNS - 4, 13);
		clock_show(&c);
		rows_put(&c);
		put(2, HINT_AT, TEXT_DIM, "UP DOWN: MOVE   LEFT RIGHT: CHANGE");
		put(2, HINT_AT + 1, TEXT_DIM, "B: BACK");
		pressed = screen_frame();
	} while(!(pressed & PAD_B));
}
