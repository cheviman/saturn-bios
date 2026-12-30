/*
 * Name:        saves.c
 * Description: The menu's saves: what the console's memory and the cartridge's hold, and to copy, move or delete each, delete
 *              them all and format a memory that isn't. It goes through backup.c's functions, as a game does.
 * Version:     0.2.0
 * Created:     29-12-2026
 * Modified:    29-12-2026 (0.2.0: no save is lost by one of the same name, a damaged one or a copy that fails)
 * Author:      Sebastian Toyos
 *
 * Sources: backup.c's own, whose statuses, entry and tables these are (Janus's bup.h).
 */

#include "bios.h"
#include "rom.h"

enum { OK, NOT_CONNECTED, UNFORMATTED };
enum { CONSOLE, CARTRIDGE, DEVICES };
#define KEEP_OLD	1		/* a write's mode that leaves alone one of the same name */

/* bup_directory_t. */
struct entry
{
	char name[12];
	char comment[11];
	uint8_t language;
	uint32_t date, size;
	uint16_t blocks, nothing;
};
_Static_assert(sizeof(struct entry) == 36, "a directory's entry");
struct status { uint32_t bytes, blocks, block, free_bytes, free, fit; };

/* The functions' table that backup_init leaves, an unused long before them. */
struct library
{
	uint32_t unused;
	int32_t (*select)(uint32_t device, uint32_t partition);
	int32_t (*format)(uint32_t device);
	int32_t (*status)(uint32_t device, uint32_t bytes, struct status *status);
	int32_t (*write)(uint32_t device, const struct entry *entry, const uint8_t *data, uint32_t mode);
	int32_t (*read)(uint32_t device, const char *name, uint8_t *data);
	int32_t (*delete)(uint32_t device, const char *name);
	int32_t (*dir)(uint32_t device, const char *name, uint32_t room, struct entry *table);
	int32_t (*verify)(uint32_t device, const char *name, const uint8_t *data);
	void (*date_get)(uint32_t date, uint8_t *out);
};
extern void backup_init(void *library, void *work, uint8_t *devices);

/* Low work RAM behind the menu's: the list, for the largest memory's blocks, a save on its way, which can't be longer than what the
 * console's memory holds (29550 bytes), and the one it is written over, to put it back. All are left at 0. */
#define TABLE		((struct entry *)0x00240000)
#define TABLE_ROOM	4096
#define DATA		((uint8_t *)0x00268000)
#define DATA_BYTES	0x8000
#define OLD		(DATA + DATA_BYTES)
#define OLD_BYTES	0x90000

#define LIBRARY_BYTES	0x480		/* backup.c's struct work */
struct saves
{
	uint32_t work[LIBRARY_BYTES / 4];
	uint32_t device, count, cursor, top;
	int32_t state;
	struct status status;
	const char *said;		/* how the last thing asked for went */
	enum { SHOW_ALL, SHOW_CHOSEN, SHOW_NONE } show;
};
#define S		((struct saves *)SCREEN_WORK)
#define LIBRARY		((const struct library *)S->work)
_Static_assert(sizeof(struct saves) <= SCREEN_BYTES, "the screen's work");

#define TABS_AT		3
#define PANEL_AT	4
#define LIST_AT		7
#define ROWS		12
#define ABOUT_AT	20
#define BOX_AT		9
#define NAME_X		2
#define COMMENT_X	15
#define BLOCKS_X	32

static const char * const memories[DEVICES] = { "CONSOLE", "CARTRIDGE" };

static void clear(void *from, uint32_t bytes)
{
	for(uint32_t i = 0; i < (bytes + 3) / 4; i++) ((uint32_t *)from)[i] = 0;
}

/* ---- the memory that is up -------------------------------------------------------------------------------------- */

static void look(void)
{
	clear(TABLE, S->count * sizeof(struct entry));
	S->count = 0;
	S->state = LIBRARY->status(S->device, 0, &S->status);
	if(S->state == OK) S->count = (uint32_t)LIBRARY->dir(S->device, "", TABLE_ROOM, TABLE);
	if(S->cursor >= S->count) S->cursor = S->count ? S->count - 1 : 0;
}

static void change_to(uint32_t device)
{
	S->device = device;
	S->cursor = S->top = 0;
	look();
}

/* The blocks that one takes in the other memory, whose blocks are of another size (backup.c's blocks_for). */
static uint32_t blocks_in(const struct status *to, uint32_t bytes)
{
	const uint32_t per = to->block - 6;

	return (bytes + 30 + per - 1) / per;
}

/* As the library compares them: to a 0, or the 11 bytes. */
static int same_name(const char *a, const char *b)
{
	uint32_t at = 0;

	while(at < 11 && a[at] && a[at] == b[at]) at++;
	return at == 11 || a[at] == b[at];
}

/* How many that memory has with that name, and the first in `first`: the directory gives all that begin with it. */
static uint32_t find(uint32_t device, const char *name, struct entry *first)
{
	struct entry *found = TABLE + S->count;		/* behind the list; as many as fit */
	const uint32_t room = TABLE_ROOM - S->count;
	int32_t n = LIBRARY->dir(device, name, room, found);
	uint32_t count = 0;

	if(n < 0) n = (int32_t)room;
	for(int32_t i = 0; i < n; i++)
		if(same_name(found[i].name, name) && !count++) *first = found[i];
	clear(found, (uint32_t)n * sizeof *found);
	return count;
}

/* One above in the list has the same name. The library goes by the name and stops at the first: it would read or delete that one. */
static int twin_above(void)
{
	for(uint32_t i = 0; i < S->cursor; i++) if(same_name(TABLE[i].name, TABLE[S->cursor].name)) return 1;
	return 0;
}

/* ---- the picture ------------------------------------------------------------------------------------------------ */

static void two(uint32_t x, uint32_t y, uint32_t value, const char *behind)
{
	put_dec(x, y, TEXT, value, 2, '0');
	put(x + 2, y, TEXT, behind);
}

static void about_put(const struct entry *entry)
{
	uint8_t date[6];

	put_panel(1, ABOUT_AT, TEXT_COLUMNS - 2, 4);
	if(S->state != OK) return;
	if(S->said) put(2, ABOUT_AT + 1, TEXT_TITLE, S->said);
	else if(entry)
	{
		LIBRARY->date_get(entry->date, date);
		two(2, ABOUT_AT + 1, date[2], "-");
		two(5, ABOUT_AT + 1, date[1], "-");
		put_dec(8, ABOUT_AT + 1, TEXT, 1980u + date[0], 4, '0');
		two(14, ABOUT_AT + 1, date[3], ":");
		two(17, ABOUT_AT + 1, date[4], "");
		put_dec(22, ABOUT_AT + 1, TEXT, entry->size, 7, ' ');
		put(30, ABOUT_AT + 1, TEXT_DIM, "BYTES");
	}
	const uint32_t all = S->status.blocks - 2;	/* the first two never hold one */
	put(2, ABOUT_AT + 2, TEXT_DIM, "FREE");
	put_dec(8, ABOUT_AT + 2, TEXT, S->status.free, 4, ' ');
	put(13, ABOUT_AT + 2, TEXT_DIM, "OF");
	put_dec(16, ABOUT_AT + 2, TEXT, all, 4, ' ');
	put_bar(22, ABOUT_AT + 2, TEXT_MARK, (all - S->status.free) * 256 / all, 15);
}

static const struct entry *chosen(void)
{
	return S->state == OK && S->count ? TABLE + S->cursor : 0;
}

static void row_put(uint32_t y, enum text_style style, const struct entry *entry)
{
	put_name(NAME_X, y, style, entry->name, 11);
	put_name(COMMENT_X, y, style, entry->comment, 10);
	put_dec(BLOCKS_X + 1, y, style, entry->blocks, 5, ' ');
}

static void picture(void)
{
	uint32_t x = 2;

	screen_title(TITLE_SAVES);
	for(uint32_t i = 0; i < DEVICES; i++)
	{
		const enum text_style style = i == S->device ? TEXT_LIT : TEXT_MARK;
		put(x, TABS_AT, style, " ");
		x = put(x + 1, TABS_AT, style, memories[i]);
		put(x, TABS_AT, style, " ");
		x += 2;
	}
	put_panel(1, PANEL_AT, TEXT_COLUMNS - 2, ROWS + 4);
	about_put(chosen());
	if(S->state != OK)
	{
		put(2, LIST_AT, TEXT, S->state == NOT_CONNECTED ? "NO MEMORY CARTRIDGE" : "THIS MEMORY ISN'T FORMATTED");
		put(2, HINT_AT, TEXT_DIM, S->state == NOT_CONNECTED ? "LEFT RIGHT: MEMORY" : "LEFT RIGHT: MEMORY   A: FORMAT IT");
		put(2, HINT_AT + 1, TEXT_DIM, "B: BACK");
		return;
	}
	put(NAME_X, LIST_AT - 2, TEXT_DIM, "NAME");
	put(COMMENT_X, LIST_AT - 2, TEXT_DIM, "COMMENT");
	put(BLOCKS_X, LIST_AT - 2, TEXT_DIM, "BLOCKS");
	if(!S->count) put(2, LIST_AT, TEXT, "NO SAVES");
	if(S->show != SHOW_ALL)
	{
		/* Under a box, the one it is about: the list's first row, another one's, would be taken for it. */
		if(S->show == SHOW_CHOSEN && S->count) row_put(LIST_AT, TEXT, chosen());
		return;
	}
	for(uint32_t i = 0; i < ROWS && S->top + i < S->count; i++)
	{
		const struct entry *entry = TABLE + S->top + i;
		const enum text_style style = S->top + i == S->cursor ? TEXT_LIT : TEXT;
		if(style == TEXT_LIT) put(NAME_X, LIST_AT + i, style, "                                    ");
		row_put(LIST_AT + i, style, entry);
	}
	put(2, HINT_AT, TEXT_DIM, "LEFT RIGHT: MEMORY   UP DOWN: MOVE");
	put(2, HINT_AT + 1, TEXT_DIM, S->count ? "A: COPY, MOVE, DELETE   B: BACK" : "B: BACK");
}

/* One of `n` in a box over the list, or -1 with B. `at`: the one it starts on; the `off` ones, a bit each, can't be. */
static int choose(const char *what, const char * const *lines, uint32_t n, uint32_t at, uint32_t off)
{
	for(;;)
	{
		picture();
		put_panel(1, BOX_AT - 1, TEXT_COLUMNS - 2, n + 4);
		put(3, BOX_AT, TEXT_TITLE, what);
		for(uint32_t i = 0; i < n; i++)
		{
			if(i == at) put(3, BOX_AT + 2 + i, TEXT_LIT, "                                  ");
			put(4, BOX_AT + 2 + i, i == at ? TEXT_LIT : off >> i & 1 ? TEXT_DIM : TEXT, lines[i]);
		}
		put_panel(1, HINT_AT, TEXT_COLUMNS - 2, 2);
		put(2, HINT_AT, TEXT_DIM, "UP DOWN: MOVE   A: ENTER");
		put(2, HINT_AT + 1, TEXT_DIM, "B: BACK");
		const uint16_t pressed = screen_frame();
		if((pressed & PAD_DOWN) && at + 1 < n) at++;
		if((pressed & PAD_UP) && at) at--;
		if((pressed & PAD_A) && !(off >> at & 1)) return (int)at;
		if(pressed & PAD_B) return -1;
	}
}

/* It starts on the no: what comes of a yes can't be taken back. */
static int sure(const char *what)
{
	static const char * const answers[] = { "NO", "YES" };

	return choose(what, answers, 2, 0, 0) == 1;
}

/* Up while the memory is written: a cartridge taken out or a console turned off then loses the save. */
static void working(void)
{
	picture();
	put_panel(1, BOX_AT - 1, TEXT_COLUMNS - 2, 3);
	put(3, BOX_AT, TEXT_TITLE, "WRITING: DON'T TURN IT OFF");
	screen_frame();
}

/* ---- what can be done ------------------------------------------------------------------------------------------- */

/* Reads one whole. The library answers OK too for one that says it is longer than its blocks, and gives what they hold (backup.c's
 * transfer): then the last byte isn't written, whatever it was before. */
static int read_whole(uint32_t device, const struct entry *entry, uint8_t *to)
{
	uint8_t * const last = to + entry->size - 1;

	if(LIBRARY->read(device, entry->name, to) != OK) return 0;
	if(entry->size)
	{
		const uint8_t was = *last;
		*last = (uint8_t)~was;
		if(LIBRARY->read(device, entry->name, to) != OK || *last != was) return 0;
	}
	return LIBRARY->verify(device, entry->name, to) == OK;
}

/* Writes one and reads it back: its bytes, and what the list says of it. */
static int write_whole(uint32_t device, const struct entry *entry, const uint8_t *data, uint32_t mode)
{
	struct entry made;

	if(LIBRARY->write(device, entry, data, mode) != OK || LIBRARY->verify(device, entry->name, data) != OK) return 0;
	return find(device, entry->name, &made) == 1 && made.language == entry->language && made.date == entry->date
		&& made.size == entry->size && same_name(made.comment, entry->comment);
}

/* What is read is at DATA and OLD; `old` is the one written over, if its size isn't 0 once it is there. */
static const char *copy_to(uint32_t to, const struct entry *entry, int move, struct entry *old)
{
	struct status there;
	struct entry bad;

	const int32_t state = LIBRARY->status(to, 0, &there);
	if(state == NOT_CONNECTED) return "NO MEMORY CARTRIDGE";
	if(state != OK) return "THE OTHER MEMORY ISN'T FORMATTED";
	if(entry->size > DATA_BYTES) return "IT IS TOO LARGE TO COPY";
	/* The library deletes the old one before it looks at the space: what doesn't fit is told here, with both still whole. */
	const uint32_t olds = find(to, entry->name, old);
	if(olds > 1) return "IT IS THERE TWICE: DELETE ONE FIRST";
	if(blocks_in(&there, entry->size) > there.free + (olds ? old->blocks : 0)) return "THERE ISN'T ENOUGH SPACE";
	if(!read_whole(S->device, entry, DATA)) return "DAMAGED: IT CAN'T BE COPIED";
	if(olds)
	{
		if(!sure("IT IS THERE ALREADY. WRITE OVER IT?")) return 0;
		if(old->size > OLD_BYTES || !read_whole(to, old, OLD)) return "DELETE THE OLD ONE THERE FIRST";
	}
	working();
	if(write_whole(to, entry, DATA, olds ? 0 : KEEP_OLD))
	{
		if(!move) return "COPIED";
		return LIBRARY->delete(S->device, entry->name) == OK ? "MOVED" : "COPIED, BUT NOT DELETED HERE";
	}
	/* A bad copy doesn't stay to be taken for a good one, and the old one goes back.
	 * //? Between the write's own delete and this, the old one is only in work RAM: turned off then, it is lost, and the one that
	 * was being copied isn't. The library has no function to change a name, so the new one can't be written whole beside it first.
	 * //? It may not fit again if its first long wasn't 80000000H: the library leaves such a block out once deleted. */
	if(find(to, entry->name, &bad)) LIBRARY->delete(to, entry->name);
	if(!olds) return "IT COULDN'T BE COPIED";
	return write_whole(to, old, OLD, KEEP_OLD) ? "NOT COPIED. THE OLD ONE IS KEPT" : "THE OLD ONE COULDN'T BE PUT BACK";
}

/* To the other memory; and with `move`, once what was written there is the same, out of this one. */
static const char *copy(const struct entry *entry, int move)
{
	struct entry old;

	old.size = 0;
	const char *said = copy_to(S->device == CONSOLE ? CARTRIDGE : CONSOLE, entry, move, &old);
	if(entry->size <= DATA_BYTES) clear(DATA, entry->size);
	if(old.size <= OLD_BYTES) clear(OLD, old.size);
	return said;
}

static void act(void)
{
	static const char * const all[DEVICES][4] =
	{
		{ "COPY TO THE CARTRIDGE", "MOVE TO THE CARTRIDGE", "DELETE", "DELETE ALL OF THEM" },
		{ "COPY TO THE CONSOLE", "MOVE TO THE CONSOLE", "DELETE", "DELETE ALL OF THEM" },
	};
	const struct entry * const entry = chosen();
	struct status other;

	S->said = 0;
	S->show = SHOW_CHOSEN;
	if(S->state == UNFORMATTED)
	{
		if(!sure("FORMAT IT? ALL IT HAS IS LOST")) return;
		working();
		LIBRARY->format(S->device);
		look();
		S->said = S->state == OK ? "FORMATTED" : "IT COULDN'T BE FORMATTED";
		return;
	}
	if(!entry) return;
	const int no_other = LIBRARY->status(S->device == CONSOLE ? CARTRIDGE : CONSOLE, 0, &other) == NOT_CONNECTED;
	const int what = choose("WHAT TO DO WITH IT", all[S->device], 4, no_other ? 2 : 0, no_other ? 3 : 0);
	if(what >= 0 && what < 3 && twin_above())
	{
		S->said = "SAME NAME AS ONE ABOVE: DELETE THAT";
		return;
	}
	switch(what)
	{
		case 0: S->said = copy(entry, 0); break;
		case 1: S->said = copy(entry, 1); break;
		case 2:
			if(!sure("DELETE THIS SAVE?")) return;
			working();
			S->said = LIBRARY->delete(S->device, entry->name) == OK ? "DELETED" : "IT COULDN'T BE DELETED";
			break;
		case 3:
			S->show = SHOW_NONE;
			if(!sure("DELETE EVERY SAVE OF THIS MEMORY?")) return;
			working();
			S->said = LIBRARY->format(S->device) == OK ? "ALL DELETED" : "IT COULDN'T BE DELETED";
			break;
		default: return;
	}
	look();
}

void saves_screen(void)
{
	const uint32_t was = REG32(SVC_BACKUP_TABLE);
	uint8_t devices[12];
	uint16_t pressed;

	clear(S, sizeof *S);
	backup_init(0, S->work, devices);
	change_to(CONSOLE);
	do
	{
		picture();
		pressed = screen_frame();
		if(pressed & (PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT | PAD_L | PAD_R)) S->said = 0;
		if((pressed & PAD_DOWN) && S->cursor + 1 < S->count) S->cursor++;
		if((pressed & PAD_UP) && S->cursor) S->cursor--;
		if((pressed & (PAD_LEFT | PAD_L)) && S->device) change_to(CONSOLE);
		else if((pressed & (PAD_RIGHT | PAD_R)) && !S->device) change_to(CARTRIDGE);
		if(pressed & PAD_A) act();
		S->show = SHOW_ALL;
		if(S->cursor < S->top) S->top = S->cursor;
		if(S->cursor >= S->top + ROWS) S->top = S->cursor - ROWS + 1;
	} while(!(pressed & PAD_B));
	clear(TABLE, S->count * sizeof(struct entry));
	REG32(SVC_BACKUP_TABLE) = was;
}
