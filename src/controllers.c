/*
 * Name:        controllers.c
 * Description: The menu's CONTROLLERS: it draws, large, the controller last touched, with its buttons and what else it has as they
 *              move.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 *
 * Sources: the peripherals' tables, as pads.c has them.
 */

#include "menu.h"

#define LEAVE_FRAMES	90		/* B held this long leaves the controllers' screen: any shorter press is a test */

struct kind
{
	uint8_t id;
	int8_t picture;			/* pads.py's KINDS, or -1: its buttons in words */
	const char *name;
};

static const struct kind kinds[] =
{
	{ ID_PAD, 0, "SATURN PAD" }, { ID_PAD3D, 1, "3D CONTROL PAD" }, { ID_WHEEL, -1, "ARCADE RACER WHEEL" }, { ID_MISSION, -1, "MISSION STICK" },
	{ ID_MISSION6, -1, "MISSION STICK, TWO" }, { ID_MOUSE, -1, "MOUSE" }, { ID_POINTER, -1, "POINTING DEVICE" }, { ID_KEYBOARD, -1, "KEYBOARD" },
	{ ID_MD3, -1, "MEGA DRIVE PAD, 3 BUTTONS" }, { ID_MD6, -1, "MEGA DRIVE PAD, 6 BUTTONS" }, { ID_GUN, -1, "VIRTUA GUN" },
};
static const struct kind unknown = { 0, -1, "NOT KNOWN" };

static const struct kind *kind_of(uint32_t id)
{
	for(uint32_t i = 0; i < sizeof kinds / sizeof kinds[0]; i++) if(kinds[i].id == id) return &kinds[i];
	return &unknown;
}

/* In pads.py's BUTTONS's order. */
static const uint16_t drawn_buttons[PICTURE_BUTTONS] =
	{ PAD_UP, PAD_DOWN, PAD_LEFT, PAD_RIGHT, PAD_START, PAD_A, PAD_B, PAD_C, PAD_X, PAD_Y, PAD_Z, PAD_L, PAD_R };

/* What goes from 0 to 255: its place in the data, its name, and the picture's part that it moves, if any, and which way. */
struct axis
{
	uint8_t id, at;
	char name[2];
	int8_t part, down;
};

static const struct axis axes[] =
{
	{ ID_PAD3D, 2, "X", 0, 0 }, { ID_PAD3D, 3, "Y", 0, 1 }, { ID_PAD3D, 5, "L", -1, 0 }, { ID_PAD3D, 4, "R", -1, 0 },
	{ ID_WHEEL, 2, "W", -1, 0 },
	{ ID_MISSION, 2, "X", -1, 0 }, { ID_MISSION, 3, "Y", -1, 0 }, { ID_MISSION, 4, "Z", -1, 0 },
	{ ID_MISSION6, 2, "X", -1, 0 }, { ID_MISSION6, 3, "Y", -1, 0 }, { ID_MISSION6, 4, "Z", -1, 0 },
	{ ID_MISSION6, 6, "X", -1, 0 }, { ID_MISSION6, 7, "Y", -1, 0 }, { ID_MISSION6, 8, "Z", -1, 0 },
};
#define AXES		(sizeof axes / sizeof axes[0])
#define AXIS_STEP	0x20		/* one that moved this much was moved by hand, and didn't tremble */

#define PORTS_AT	4
#define ABOUT_END	(HINT_AT - 1)	/* what is said of it is in a panel over the hints', which ends here */
#define ACROSS		36		/* the cells in a panel's row, from the third column */

/* Its connector, in `was`, does something it didn't: it was plugged in, or a button, an axis, the mouse or a key moved. */
static int touched(const struct pad *pad, struct seen *was)
{
	const uint32_t id = pad ? pad->id : ID_EMPTY;
	int yes = 0;

	if(id != was->id)
	{
		was->id = (uint8_t)id;
		was->down = pad ? pad_buttons(pad) : 0;
		for(uint32_t i = 0; pad && i < PAD_DATA; i++) was->data[i] = pad->data[i];
		return id != ID_EMPTY;
	}
	if(!pad || id == ID_EMPTY) return 0;
	const uint16_t down = pad_buttons(pad);
	yes = (down & ~was->down) != 0;
	was->down = down;
	for(uint32_t i = 0; i < AXES; i++)
	{
		const int32_t moved = pad->data[axes[i].at] - was->data[axes[i].at];
		if(axes[i].id != id || (moved < AXIS_STEP && moved > -AXIS_STEP)) continue;
		was->data[axes[i].at] = pad->data[axes[i].at];
		yes = 1;
	}
	if(id == ID_MOUSE || id == ID_POINTER) yes |= pad->data[1] || pad->data[2];
	if(id == ID_KEYBOARD) yes |= (pad->data[2] & 0x08) != 0;
	return yes;
}

/* The one to show: the last that did something, and if it goes, the first there is. */
static const struct pad *pad_choose(uint32_t *port, uint32_t *connector)
{
	const struct pads *pads = &W->pads;
	const struct pad *shown = 0;

	for(uint32_t p = 0; p < PORTS; p++)
		for(uint32_t c = 0; c < CONNECTORS; c++)
		{
			const struct pad *pad = 0;
			for(uint32_t i = 0; i < pads->count; i++) if(pads->pad[i].port == p && pads->pad[i].connector == c) pad = &pads->pad[i];
			if(!touched(pad, &W->seen[p][c])) continue;
			*port = p;
			*connector = c;
		}
	for(uint32_t i = 0; i < pads->count; i++)
	{
		const struct pad *pad = &pads->pad[i];
		if(pad->id == ID_EMPTY) continue;
		if(!shown || (pad->port == *port && pad->connector == *connector)) shown = pad;
	}
	if(shown)
	{
		*port = shown->port;
		*connector = shown->connector;
	}
	return shown;
}

/* Both ports: which is shown, which have something, and a multitap's connectors by their number. */
static void ports_put(const struct pad *shown)
{
	static const uint8_t from[PORTS] = { 2, 21 };

	for(uint32_t p = 0; p < PORTS; p++)
	{
		const uint32_t connectors = W->pads.status[p] & 0x0F;
		const int here = shown && shown->port == p, plugged = W->pads.status[p] != 0xF0;
		put(from[p], PORTS_AT, here ? TEXT_LIT : plugged ? TEXT_MARK : TEXT_DIM, p ? "PORT 2" : "PORT 1");
		if(connectors < 2) continue;
		for(uint32_t i = 0; i < W->pads.count; i++)
		{
			const struct pad *pad = &W->pads.pad[i];
			if(pad->port != p) continue;
			put_dec(from[p] + 7 + pad->connector * 2u, PORTS_AT, pad == shown ? TEXT_LIT : pad->id == ID_EMPTY ? TEXT_DIM : TEXT_MARK, pad->connector + 1u, 1, ' ');
		}
	}
}

/* Its name, and below what a picture doesn't tell. */
static void about_put(const struct pad *pad)
{
	uint32_t count = 0, n = 0;

	for(uint32_t i = 0; i < AXES; i++) count += axes[i].id == pad->id;
	const uint32_t rows = count > 4 ? 3 : 2, y = ABOUT_END - rows, across = count > 4 ? 3 : count;
	put_panel(1, y, TEXT_COLUMNS - 2, rows);
	put(2, y, TEXT, kind_of(pad->id)->name);
	put(33, y, TEXT_DIM, "ID");
	put_hex(36, y, TEXT_DIM, pad->id, 2);
	for(uint32_t i = 0; i < AXES; i++)
	{
		if(axes[i].id != pad->id) continue;
		const uint32_t wide = ACROSS / across, x = 2 + n % across * wide, value = pad->data[axes[i].at];
		const uint32_t row = y + 1 + n++ / across;
		put(x, row, TEXT_DIM, axes[i].name);
		put_hex(x + 2, row, TEXT, value, 2);
		put_bar(x + 5, row, TEXT_MARK, value, wide - 6);
	}
	if(count) return;
	if(pad->id == ID_MOUSE || pad->id == ID_POINTER)
	{
		/* //? The byte beside its sign: ST-169-R1's table 3.16 as chevoz has it is the size of the move, and other
		 * emulators give its two's complement. No mouse has been read on a console, so the byte is shown as it comes. */
		put(2, y + 1, TEXT_DIM, "MOVES  X     Y");
		put(11, y + 1, TEXT, pad->data[0] & 0x10 ? "-" : "+");
		put_hex(12, y + 1, TEXT, pad->data[1], 2);
		put(17, y + 1, TEXT, pad->data[0] & 0x20 ? "-" : "+");
		put_hex(18, y + 1, TEXT, pad->data[2], 2);
	}
	else if(pad->id == ID_KEYBOARD)	/* 0 Caps Num Scroll Make 1 1 Break, and the key's number (table 3.20) */
	{
		put(2, y + 1, TEXT_DIM, "KEY");
		put_hex(6, y + 1, TEXT, pad->data[3], 2);
		put(10, y + 1, pad->data[2] & 0x08 ? TEXT_LIT : TEXT_DIM, "PRESSED");
		put(23, y + 1, pad->data[2] & 0x40 ? TEXT_LIT : TEXT_DIM, "CAPS");
		put(28, y + 1, pad->data[2] & 0x20 ? TEXT_LIT : TEXT_DIM, "NUM");
		put(32, y + 1, pad->data[2] & 0x10 ? TEXT_LIT : TEXT_DIM, "SCROLL");
	}
	else if(pad->id == ID_GUN) put(2, y + 1, TEXT_DIM, "WHERE IT AIMS ISN'T READ");
	else if(pad_mask(pad->id)) put(2, y + 1, TEXT_DIM, "PRESS ANY BUTTON");
	else for(uint32_t i = 0; i < pad->bytes; i++) put_hex(2 + i * 2, y + 1, i & 1 ? TEXT_DIM : TEXT, pad->data[i], 2);
}

/* The buttons of one that has no picture, by their names, those that are down lit. */
static void buttons_put(const struct pad *pad)
{
	static const struct { uint8_t x, y; char name[6]; } names[PICTURE_BUTTONS] =	/* as drawn_buttons */
	{
		{ 7, 10, "UP" }, { 12, 10, "DOWN" }, { 19, 10, "LEFT" }, { 26, 10, "RIGHT" }, { 26, 14, "START" }, { 7, 12, "A" }, { 11, 12, "B" }, { 15, 12, "C" },
		{ 19, 12, "X" }, { 23, 12, "Y" }, { 27, 12, "Z" }, { 7, 14, "L" }, { 11, 14, "R" },
	};
	const uint16_t has = pad_mask(pad->id), down = pad_buttons(pad);

	if(!has) return;
	put_panel(5, 9, 28, 7);
	for(uint32_t i = 0; i < PICTURE_BUTTONS; i++)
		if(has & drawn_buttons[i])
			put(names[i].x, names[i].y, down & drawn_buttons[i] ? TEXT_LIT : TEXT, pad->id == ID_MD6 && drawn_buttons[i] == PAD_R ? "MODE" : names[i].name);
}

/* Its buttons and what moves, as they are. */
static void picture_follow(const struct pad *pad)
{
	const uint16_t down = pad_buttons(pad);
	int32_t at[PICTURE_PARTS][2] = { { 0, 0 }, { 0, 0 }, { 0, 0 }, { 0, 0 } };
	uint32_t lit = 0;

	for(uint32_t i = 0; i < PICTURE_BUTTONS; i++) lit |= (down & drawn_buttons[i] ? 1u : 0) << i;
	picture_light(lit);
	for(uint32_t i = 0; i < AXES; i++)
		if(axes[i].id == pad->id && axes[i].part >= 0) at[axes[i].part][axes[i].down] = pad->data[axes[i].at] - 128;
	for(uint32_t i = 0; i < PICTURE_PARTS; i++) picture_move(i, at[i][0], at[i][1]);
}

void controllers_screen(void)
{
	uint32_t leaving = 0, port = 0, connector = 0;
	int drawn = -1;

	for(uint32_t i = 0; i < PADS_MAX; i++) W->seen[i / CONNECTORS][i % CONNECTORS].id = ID_EMPTY;
	pad_choose(&port, &connector);
	/* The first one is the one that came here, its button still down, and not the last of those that are plugged in. */
	port = connector = 0;
	for(uint32_t i = W->pads.count; i--; )
		if(pad_buttons(&W->pads.pad[i]))
		{
			port = W->pads.pad[i].port;
			connector = W->pads.pad[i].connector;
		}
	scene_dim(1);
	while(leaving < LEAVE_FRAMES)
	{
		/* Without an answer nothing is known of the ports: the screen stays as it was. */
		const struct pad *pad = W->answered ? pad_choose(&port, &connector) : 0;
		if(W->answered)
		{
			const int picture = pad ? kind_of(pad->id)->picture : -1;
			const int back = !pad || (pad_mask(pad->id) & PAD_B);
			screen_title(TITLE_CONTROLLERS);
			ports_put(pad);
			if(picture != drawn) picture_put(drawn = picture);
			if(pad)
			{
				if(picture < 0) buttons_put(pad);
				else picture_follow(pad);
				about_put(pad);
			}
			else
			{
				put_panel(9, 12, 22, 3);
				put(10, 13, TEXT, "PLUG A CONTROLLER IN");
			}
			put(2, HINT_AT, TEXT_DIM, back ? "HOLD B TO GO BACK" : "HOLD START TO GO BACK");
			if(leaving) put_bar(26, HINT_AT, TEXT_MARK, leaving * 256 / LEAVE_FRAMES, 12);
		}
		screen_frame();
		int held = 0;
		for(uint32_t i = 0; i < W->pads.count; i++)
		{
			const struct pad *one = &W->pads.pad[i];
			held |= pad_buttons(one) & (pad_mask(one->id) & PAD_B ? PAD_B : PAD_START);
		}
		leaving = held ? leaving + 1 : 0;
	}
	picture_put(-1);
	scene_dim(0);
}
