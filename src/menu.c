/*
 * Name:        menu.c
 * Description: The start and the menu: six cubes fall on the water and each is an option, that lights up, rises and comes to
 *              the screen. One starts the disc and the others open their screens (disc.c, controllers.c, saves.c, music.c,
 *              settings.c). What those screens are made with, a frame and the drive's disc, is here too.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    30-12-2026
 * Author:      Sebastian Toyos
 */

#include "menu.h"

#define PAD_DIRECTIONS	(PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT)
#define PAD_CHOOSE	(PAD_A | PAD_START)
#define REPEAT_AFTER	24		/* frames a direction is held before it repeats, and then every so many */
#define REPEAT_EVERY	4
#define LIGHT_FRAMES	12
#define SETTLE_FRAMES	12		/* the raised cube goes down before they are tossed */

/* ---- the frame -------------------------------------------------------------------------------------------------- */

/* The screen as it was put, and the controllers read once. A direction held repeats. */
static void frame(void)
{
	vblank_wait();
	if(!W->hidden) cubes_show(W->frames);
	if(W->light) scene_light(--W->light * 160 / LIGHT_FRAMES);
	text_show();
	put_glow(W->frames++);
	W->answered = (uint32_t)pads_read(&W->pads);
	const uint16_t now = pads_buttons(&W->pads);
	W->pressed = now & (uint16_t)~W->held;
	W->held = now;
	if(!(now & PAD_DIRECTIONS) || (W->pressed & PAD_DIRECTIONS)) W->repeat = 0;
	else if(++W->repeat >= REPEAT_AFTER && !((W->repeat - REPEAT_AFTER) % REPEAT_EVERY)) W->pressed |= now & PAD_DIRECTIONS;
}

uint16_t screen_frame(void)
{
	frame();
	return W->pressed;
}

int start_held(uint16_t button)
{
	return (W->held & button) != 0;
}

uint32_t screen_count(void)
{
	return W->frames;
}

const uint32_t *disc_toc(void)
{
	return W->toc;
}

int menu_asked(void)
{
	struct pads pads;

	vblank_wait();
	return pads_read(&pads) && (pads_buttons(&pads) & PAD_START);
}

/* A screen's start: its name, and the strip below for what its buttons do. */
void screen_title(uint32_t which)
{
	text_clear();
	put_title(2, 1, which);
	put_panel(1, HINT_AT, TEXT_COLUMNS - 2, 2);
}

/* ---- the disc ------------------------------------------------------------------------------------------------- */

/* Runs a reading: 0 if a failure stopped it (boot.c's fail comes back here), with why in W->why. */
int __attribute__((noinline)) disc_try(void (*read)(void))
{
	W->why = 0;
	if(__builtin_setjmp((void **)RECOVER_TO))
	{
		W->why = REG32(RECOVER);
		REG32(RECOVER) = 0;
		return 0;
	}
	REG32(RECOVER) = RECOVER_ON;
	read();
	REG32(RECOVER) = 0;
	return 1;
}

/* ---- the menu: the cubes ---------------------------------------------------------------------------------------- */

#define ROW_STEP	4342		/* fall.py's: the cubes' places in the row, 1.06 apart, */
#define ROW_AT		2048		/* on the water, */
#define ROW_AWAY	25395		/* 6.2 away */
#define EYE_AT		4915		/* and the eye's height, where the one chosen goes */
#define COME_FRAMES	32		/* what one takes to come to the screen */
#define SHAKE_FRAMES	24
#define FULL		256

/* What each cube opens. START's is 0: it has no screen, it starts the disc. */
static void (* const screens[CUBES])(void) = { 0, disc_screen, controllers_screen, saves_screen, music_screen, settings_screen };

/* A frame of the cubes: they are drawn while the last ones are shown. */
static void cubes_frame(void)
{
	cubes_draw(W->cube, CUBES, 0);
	frame();
}

/* The cubes in their row. `at`: the one raised, or -1; `come`, 0 to 256: how far it is on its way to the screen; `shake`: the
 * frames left of its no. */
static void row_put(int at, uint32_t come, uint32_t shake)
{
	for(int i = 0; i < CUBES; i++)
	{
		struct cube *cube = &W->cube[i];
		const int32_t to = i == at ? FULL : 0;
		W->raised[i] += (to - W->raised[i]) * 3 / 16 + (to > W->raised[i]) - (to < W->raised[i]);
		const int32_t up = W->raised[i], near = i == at ? (int32_t)come : 0;
		const uint32_t turn = W->frames * 2;
		cube->x = (2 * i - (CUBES - 1)) * ROW_STEP / 2 + (i == at ? sine(shake * 32) * (int32_t)shake >> 9 : 0);
		cube->y = ROW_AT + up * 9 + (sine(turn) * up >> 15);
		cube->z = ROW_AWAY - up * 14;
		cube->x -= cube->x * up >> 10;		/* nearer to us it would go out at the sides */
		cube->x += (0 - cube->x) * near >> 8;
		cube->y += (EYE_AT - cube->y) * near >> 8;
		cube->z += (3900 - cube->z) * near >> 8;
		cube->glow = up;
		cube_turn(cube, (uint32_t)((sine(turn / 2) * up >> 18) * (FULL - near) >> 8) + (uint32_t)near, (uint32_t)(((sine(turn / 2 + 80) * up >> 19) - up / 32) * (FULL - near) >> 8));
	}
}

static void light_go(int32_t from, int32_t to)
{
	for(int32_t n = 1; n <= LIGHT_FRAMES; n++)
	{
		cubes_frame();
		scene_light(from + (to - from) * n / LIGHT_FRAMES);
	}
}

/* The option chosen comes to the screen, or goes back to its place: fast in the middle and slow at its ends. */
static void come_go(int at, int back)
{
	for(uint32_t n = 1; n <= COME_FRAMES; n++)
	{
		const uint32_t t = (back ? COME_FRAMES - n : n) * FULL / COME_FRAMES;
		text_clear();
		row_put(at, t * t / FULL * (3 * FULL - 2 * t) / FULL, 0);
		cubes_frame();
	}
}

/* A frame of fall.py's, each cube in its own colour until it hops to its place: `left` frames to the end. */
static void fall_put(uint32_t frame, uint32_t left, uint32_t since)
{
	const int32_t glow = (int32_t)(left < since * 2 ? left : since * 2) * 12;

	for(uint32_t i = 0; i < CUBES; i++)
	{
		cube_fall(&W->cube[i], i, frame);
		W->cube[i].glow = glow > FULL ? FULL : glow;
	}
}

/* L and R: they are thrown up, hit one another and go back to their places. */
static void toss(uint32_t side)
{
	for(uint32_t n = 0; n < SETTLE_FRAMES + TOSS_FRAMES; n++)
	{
		text_clear();
		if(n < SETTLE_FRAMES) row_put(-1, 0, 0);
		else fall_put(FALL_FRAMES + side * TOSS_FRAMES + n - SETTLE_FRAMES, SETTLE_FRAMES + TOSS_FRAMES - n, n - SETTLE_FRAMES);
		cubes_frame();
	}
	for(uint32_t i = 0; i < CUBES; i++) W->raised[i] = 0;
	W->pressed = 0;
}

/* The option's name and its buttons. It isn't explained: the name says it. Over the buttons, only what can't be known without
 * being told: that there is no disc, that it is being read, that there is a cartridge to start. */
static void option_words(int at, enum drive drive, int waiting)
{
	const char *drive_says = at <= TITLE_DISC && drive == DRIVE_EMPTY ? "NO DISC IN THE DRIVE" : waiting ? "THE DRIVE IS READING THE DISC..." : 0;
	const int cart = at == TITLE_START && cart_there();
	uint32_t y = HINT_AT + 1 - (drive_says != 0) - (cart != 0);

	text_clear();
	put_title(2, 1, (uint32_t)at);
	put_panel(1, y, TEXT_COLUMNS - 2, HINT_AT + 2 - y);
	if(cart) put(2, y++, TEXT_TITLE, "C: START THE CARTRIDGE");
	if(drive_says) put(2, y++, TEXT, drive_says);
	put(2, y, TEXT_DIM, "LEFT RIGHT: CHOOSE   A: ENTER");
}

static void toc_read(void)
{
	cd_toc(W->toc);
}

/* The drive, with its word for it checked: Yabause 0.9.15 with no disc says there is one, spinning, that never gives a sector.
 * A disc without a single track isn't one. Asked once for each time the drive comes to be ready. */
enum drive drive_now(uint32_t *where)
{
	const enum drive drive = cd_drive(where);

	if(drive != DRIVE_READY)
	{
		/* A drive that seeks isn't ready either, and has the same disc: only an open one, or one without, may have another. */
		if(drive == DRIVE_EMPTY || W->looked == 2) W->looked = 0;
		return drive;
	}
	if(!W->looked) W->looked = disc_try(toc_read) && W->toc[0] != 0xFFFFFFFF && (W->toc[0] & 0xFFFFFF) ? 1 : 2;
	return W->looked == 1 ? DRIVE_READY : DRIVE_EMPTY;
}

/* The disc that drive_now found has no data: there is nothing in it to start but its music. */
int only_music(void)
{
	for(uint32_t i = 0; i < TOC_LONGS - 3 && W->toc[i] != 0xFFFFFFFF; i++) if(W->toc[i] >> 24 & 0x40) return 0;
	return 1;
}

/* What to do once they are in their row: the menu if it was asked for or there is nothing to start, the disc or the cartridge. C
 * held is the cartridge whatever the settings say, as START is the menu. */
static enum go fall(uint32_t stay)
{
#ifdef MENU_ALWAYS
	const enum start_way way = START_MENU;		/* a ROM to look at the menu with, whatever the battery keeps */
#else
	const enum start_way way = ((struct state *)STATE_AT)->start;
#endif
	const int cart = cart_there();
	enum drive drive = DRIVE_WAIT;
	int forced = 0;

	for(uint32_t n = stay ? FALL_FRAMES : 0; ; n++)	/* from a failure's screen they are already in their row */
	{
		text_clear();
		if(n < FALL_FRAMES) fall_put(n, FALL_FRAMES - n, FALL_FRAMES);
		else
		{
			if(stay) return GO_MENU;
			if(cart && (forced || way == START_CART_FIRST)) return GO_CART;
			if(way == START_MENU || drive == DRIVE_EMPTY) return GO_MENU;
			if(drive == DRIVE_READY) return only_music() ? GO_MUSIC : GO_DISC;
			row_put(-1, 0, 0);
			put(14, 26, TEXT_DIM, "START: MENU");
		}
		cubes_frame();
		if((W->pressed & PAD_START) && stay && n < FALL_FRAMES) n = FALL_FRAMES - 1;	/* pressed again: no more waiting */
		if(W->pressed & PAD_START) stay = 1;
		if(W->held & PAD_C) forced = 1;
		if(drive == DRIVE_WAIT && !stay) drive = drive_now(0);
	}
}

/* Whether to start with the rain: there is, or there may be, a disc, and it is what is to be started. */
static int rains(void)
{
#ifdef MENU_ALWAYS
	return 0;
#else
	const enum start_way way = ((struct state *)STATE_AT)->start;

	return way != START_MENU && !(way == START_CART_FIRST && cart_there()) && drive_now(0) != DRIVE_EMPTY && !menu_asked();
#endif
}

/* The option's screen, with its cube on ours, and the cube back in its row. */
static void open(int at)
{
	cubes_hide();
	W->hidden = at != TITLE_MUSIC;		/* that one has a disc where the cubes are */
	scene_light(160);
	W->light = LIGHT_FRAMES;
	W->pressed = 0;
	screens[at]();
	W->hidden = 0;
	come_go(at, 1);
}

enum go menu(uint32_t stay)
{
	enum go go = GO_MENU;
	int at = TITLE_START;
	uint32_t shake = 0;
	int waiting = 0;		/* chosen before the drive had the disc: it goes by itself once it has */

	for(uint32_t i = 0; i < WORK_BYTES / 4; i++) ((uint32_t *)W)[i] = 0;
	if(HEADLESS)
	{
		go = GO_DISC;
		goto leave;
	}
	if(!stay && rains())
	{
		int asked = 0;
		go = rain(&asked);
		if(go == GO_DISC || go == GO_CART) goto leave;
		/* The menu: with the cubes in their row if it was asked for, and falling if there was no disc after all. */
		for(uint32_t i = 0; i < WORK_BYTES / 4; i++) ((uint32_t *)W)[i] = 0;
		stay = go == GO_MUSIC ? MENU_MUSIC : (uint32_t)asked;
	}
	scene_start();
	cubes_start();
	go = stay == MENU_MUSIC ? GO_MUSIC : fall(stay);
	if(go == GO_MUSIC)
	{
		at = TITLE_MUSIC;
		open(at);
		go = GO_MENU;
	}
	while(go == GO_MENU)
	{
		const enum drive drive = drive_now(0);
		option_words(at, drive, waiting);
		row_put(at, 0, shake);
		if(shake) shake--;
		cubes_frame();
		if(W->pressed) waiting = 0;
		if((W->pressed & PAD_LEFT) && !shake) at = at ? at - 1 : CUBES - 1;
		if((W->pressed & PAD_RIGHT) && !shake) at = at + 1 < CUBES ? at + 1 : 0;
		if((W->pressed & (PAD_L | PAD_R)) && !shake)
		{
			toss(W->pressed & PAD_L ? 0 : 1);
			continue;
		}
		if(at == TITLE_START && cart_there() && ((W->pressed & PAD_C) || ((W->pressed & PAD_CHOOSE) && drive == DRIVE_EMPTY)))
		{
			come_go(at, 0);
			go = GO_CART;
			break;
		}
		if(!(W->pressed & PAD_CHOOSE) && !waiting) continue;
		if(at <= TITLE_DISC && drive == DRIVE_WAIT)
		{
			waiting = 1;
			continue;
		}
		if((at != TITLE_START && !screens[at]) || (at <= TITLE_DISC && drive == DRIVE_EMPTY))
		{
			waiting = 0;
			shake = SHAKE_FRAMES;
			continue;
		}
		waiting = 0;
		if(at == TITLE_START && only_music()) at = TITLE_MUSIC;
		come_go(at, 0);
		if(at == TITLE_START)
		{
			go = GO_DISC;
			break;
		}
		open(at);
	}
	light_go(0, -255);
leave:
	/* Both frame buffers erased, and the VDP1's last addresses at 0, as the console leaves them (docs/first-state.md). */
	cubes_hide();
	for(uint32_t i = 0; i < 3; i++) vblank_wait();
	text_end();
	for(uint32_t i = 0; i < WORK_BYTES / 4; i++) ((uint32_t *)W)[i] = 0;
	*(struct state *)STATE_AT = (struct state){ 0, 0 };
	return go;
}
