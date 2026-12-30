/*
 * Name:        rain.c
 * Description: The start with a disc in: four cubes of each option fall past us, over the sky and with no floor in sight, for as
 *              long as the drive takes to have the disc. When the last ones are gone we look down, and there they are, on the
 *              floor, thirteen of them with a letter each: CHEVIMAN PORTS.
 * Version:     0.1.0
 * Created:     30-12-2026
 * Modified:    30-12-2026
 * Author:      Sebastian Toyos
 */

#include "rom.h"

extern const uint8_t rain_art[];	/* rain.py's rain.bin: the letters' faces, the floor's colours and its dots */
#define FLOOR_COLOURS	((const uint16_t *)(rain_art + LETTERS * FACE_BYTES))
#define FLOOR_DOTS	((const uint8_t *)(FLOOR_COLOURS + 16))
#define HINT_BUTTON	((const uint16_t *)(FLOOR_DOTS + 320 * 224 / 2))	/* START: its width, and its cells of 32 bytes in two rows */
#define HINT_WORDS	((const struct { uint16_t width, at; } *)(HINT_BUTTON + 2 + *HINT_BUTTON * 32))	/* and MENU in each language */
#define HINT_CELLS	((const uint8_t *)(HINT_WORDS + LANGUAGES))
#define HINT_AFTER	40		/* the frames it waits to be seen */

#define ONE		4096		/* a cube's side */
#define FULL		256

/* The fall. Every cube has a column of its own, and no two of them can touch: they are 1.9 apart, the rows of columns are 2.2, and
 * a corner is 0.87 from a cube's middle. */
#define ROWS		4
#define APART		7782		/* 1.9 */
#define SPEED		640		/* a frame's, 0.16 */
#define LEAST_FRAMES	96		/* it rains this long at least, whatever the drive says */
#define LAST_FRAMES	58		/* from the last one that comes in until we look down: the near ones are gone */

/* The floor, 8.8 under us: the name is 8.5 wide, and is the picture's width but for its margins. */
#define HIGH		36045
#define TURN_FRAMES	44		/* we look down in these, */
#define TURN		7500		/* by 41.2 degrees (65536 a turn): the floor's first line is under the picture's last then */
#define DROP		13		/* a frame's fall for the last ones, 1/FULL of a side */
#define WAVE_AT		(TURN_FRAMES + 6)
#define WAVE_FRAMES	18		/* a letter's jump, */
#define WAVE_EACH	3		/* and each column's wait */
#define FLOOR_FRAMES	(WAVE_AT + 7 * WAVE_EACH + WAVE_FRAMES + 48)
#define DARK_FRAMES	12

struct drop
{
	int32_t x, y, z;
	uint32_t yaw, pitch;
	int32_t yaw_by, pitch_by;
	uint32_t gone;
};

/* In the memory of the menu's screens: there is none yet. */
struct rain_work
{
	uint32_t random;
	struct drop drop[CUBES_MOST];
	struct cube cube[CUBES_MOST];
	int32_t shadow[CUBES_MOST][4][3];
};
#define R	((struct rain_work *)SCREEN_WORK)
_Static_assert(sizeof(struct rain_work) <= SCREEN_BYTES, "rain.c's memory");

/* 0 to `most` - 1. */
static int32_t any(int32_t most)
{
	R->random = R->random * 1103515245u + 12345u;
	return (int32_t)((R->random >> 16) * (uint32_t)most >> 16);
}

/* Half of what is seen, up and down, at that distance, and a cube more. */
static int32_t edge(int32_t z)
{
	return z * 112 / 256 + ONE;
}

/* The columns, the nearest first. */
static void drops_start(void)
{
	static const struct { uint8_t count, away; } rows[ROWS] = { { 4, 52 }, { 5, 74 }, { 7, 98 }, { 8, 124 } };	/* tenths of a side */
	struct drop *drop = R->drop;

	R->random = 1995;
	for(uint32_t row = 0; row < ROWS; row++)
		for(int32_t i = 0; i < rows[row].count; i++, drop++)
		{
			drop->x = (2 * i - rows[row].count + 1) * APART / 2 + any(600) - 300;
			drop->z = rows[row].away * ONE / 10 + any(1600) - 800;
			drop->y = edge(drop->z) + any(2 * edge(drop->z));
			drop->yaw = (uint32_t)any(256) << 8;
			drop->pitch = (uint32_t)any(256) << 8;
			drop->yaw_by = (any(500) + 250) * (any(2) ? 1 : -1);
			drop->pitch_by = (any(500) + 250) * (any(2) ? 1 : -1);
			drop->gone = 0;
		}
}

/* A frame of the fall. With `last` no more come in. */
static void drops_move(int last)
{
	for(uint32_t i = 0; i < CUBES_MOST; i++)
	{
		struct drop *drop = &R->drop[i];
		struct cube *cube = &R->cube[i];
		const int32_t out = edge(drop->z);

		drop->y -= SPEED;
		drop->yaw += (uint32_t)drop->yaw_by;
		drop->pitch += (uint32_t)drop->pitch_by;
		if(drop->y < -out) drop->y += 2 * out + any(ONE);
		if(last && drop->y > out - SPEED) drop->gone = 1;	/* still over the picture */
		cube_turn(cube, drop->yaw >> 8, drop->pitch >> 8);
		cube->x = drop->x;
		cube->y = EYE + drop->y;
		cube->z = drop->gone ? 0 : drop->z;
		cube->glow = FULL;
		cube->letter = 0;
		R->shadow[i][0][2] = 0;
	}
}

/* ---- the floor -------------------------------------------------------------------------------------------------- */

/* Where each one is on it, in tenths of a side from the point under us, and how far it is turned (256 a turn). The letters first, as
 * a cube that has fallen would be: near its place in the name and not straight. */
static const struct { int8_t x, away, turn; } places[CUBES_MOST] =
{
	{ -38, 6, 7 }, { -27, 5, -6 }, { -16, 6, 4 }, { -5, 5, -8 }, { 5, 6, 6 }, { 16, 5, -5 }, { 27, 6, 8 }, { 38, 5, -4 },
	{ 11, -6, -7 }, { 22, -5, 6 }, { -22, -6, 5 }, { -11, -5, -6 }, { 0, -6, 7 },
	{ -41, 24, 20 }, { -24, 27, -14 }, { -7, 23, 41 }, { 10, 26, 12 }, { 27, 23, -23 }, { 43, 26, 30 },
	{ -42, -9, -18 }, { 41, -11, 25 }, { -28, -23, 36 }, { 2, -22, -12 }, { 31, -24, 15 },
};
/* Each letter's cube, for no two that touch in the name to be of the same option: PORTS begins with the 11th. */
static const uint8_t letters[LETTERS] = { 1, 2, 3, 4, 5, 6, 7, 8, 12, 13, 9, 10, 11 };

/* A point of the floor's, `up` over it, as the cubes' places are: from an eye HIGH over it that looks `s` and `c` (a sine and a
 * cosine) ahead of straight down. */
static void seen(int32_t to[3], int32_t x, int32_t up, int32_t away, int32_t s, int32_t c)
{
	to[0] = x;
	to[1] = EYE + (((up - HIGH) * (s >> 2) + away * (c >> 2)) >> 12);
	to[2] = ((HIGH - up) * (c >> 2) + away * (s >> 2)) >> 12;
}

/* A frame of it, `n` from the one we begin to look down in, and `left` to go of TURN. */
static void floor_put(int32_t n, uint32_t left)
{
	const int32_t s = sine_fine(left), c = sine_fine(left + 0x4000);

	for(int32_t i = 0; i < CUBES_MOST; i++)
	{
		struct cube *cube = &R->cube[i];
		int32_t x = places[i].x * ONE / 10, away = places[i].away * ONE / 10, up = 0, pitch = 0, turn = places[i].turn, at[3];
		cube->glow = FULL;
		if(i < LETTERS)
		{
			/* One column after another they jump, and are straight and in line when they come down. */
			const int32_t row = letters[i] > 8, column = row ? letters[i] - 9 : letters[i] - 1;
			const int32_t right = (2 * column - (row ? 4 : 7)) * 2212;	/* 1.08 apart */
			const int32_t t = n - WAVE_AT - (row ? column + 1 : column) * WAVE_EACH;
			const int32_t done = t < 0 ? 0 : t > WAVE_FRAMES ? WAVE_FRAMES : t;
			x += (right - x) * done / WAVE_FRAMES;
			away += ((row ? -2212 : 2212) - away) * done / WAVE_FRAMES;
			turn -= turn * done / WAVE_FRAMES;
			up = done * (WAVE_FRAMES - done) * 32;
			cube->letter = letters[i];
		}
		else
		{
			/* The last to fall: they come down as we look, bounce once over an edge, and go grey as the name jumps. */
			const int32_t t = 12 + (i - LETTERS) * 2 - n, grey = (n - WAVE_AT) * 10;
			if(t > 0) up = t * DROP * (ONE / FULL) + t * 400, pitch = t * 5;
			else if(t > -18) up = -t * (18 + t) * 36, pitch = -t * 64 / 18;
			if(grey > 0) cube->glow = grey < FULL ? FULL - grey : 0;
			cube->letter = 0;
		}
		cube_turn(cube, (uint32_t)turn, (uint32_t)pitch);
		for(uint32_t side = 0; side < 3; side++)
		{
			int32_t *v = cube->side[side];
			const int32_t y = v[1], z = v[2];
			v[1] = (y * (s >> 2) + z * (c >> 2)) >> 12;
			v[2] = (z * (s >> 2) - y * (c >> 2)) >> 12;
		}
		seen(at, x, up + ONE / 2, away, s, c);
		cube->x = at[0];
		cube->y = at[1];
		cube->z = at[2];
		/* Its shadow, to the right and towards us, as the light comes from the left and ahead. */
		if(up > 3 * ONE || at[2] < 2 * ONE)
		{
			R->shadow[i][0][2] = 0;
			continue;
		}
		const int32_t a = sine((uint32_t)turn + 64) >> 3, b = sine((uint32_t)turn) >> 3, off = 700 + up / 2;
		static const int8_t corner[4][2] = { { -1, 1 }, { 1, 1 }, { 1, -1 }, { -1, -1 } };
		for(uint32_t k = 0; k < 4; k++)
			seen(R->shadow[i][k], x + off + corner[k][0] * a - corner[k][1] * b, 0, away - off + corner[k][0] * b + corner[k][1] * a, s, c);
	}
}

/* ---- the frames ------------------------------------------------------------------------------------------------- */

/* What START does, in the middle below. */
static void hint(void)
{
	const uint32_t language = ((const struct state *)STATE_AT)->language, button = *HINT_BUTTON, word = HINT_WORDS[language].width;
	const uint32_t x = (TEXT_COLUMNS - button - word) / 2;

	put_large(x, 25, 1, (const uint8_t *)(HINT_BUTTON + 2), button, 0);
	put_large(x + button, 25, 0, HINT_CELLS + HINT_WORDS[language].at * 32, word, button * 2);
}

static uint16_t show(int32_t light, int words)
{
	text_clear();
	if(words && screen_count() > HINT_AFTER) hint();
	cubes_draw(R->cube, CUBES_MOST, (const int32_t (*)[4][3])R->shadow);
	const uint16_t pressed = screen_frame();
	scene_light(light);
	return pressed;
}

static void dark(void)
{
	for(int32_t n = 1; n <= DARK_FRAMES; n++) show(-255 * n / DARK_FRAMES, 0);
}

enum go rain(int *asked)
{
	const int cart = cart_there();
	enum drive drive = DRIVE_WAIT;
	enum go go = GO_DISC;
	uint32_t last = 0;		/* the frames since no more come in */

	scene_floor(FLOOR_COLOURS, FLOOR_DOTS);
	cubes_start();
	letters_start(rain_art);
	drops_start();
	for(uint32_t n = 0; last < LAST_FRAMES; n++)
	{
		drops_move(last != 0);
		if(show(n < DARK_FRAMES ? -255 + (int32_t)n * 255 / DARK_FRAMES : 0, 1) & PAD_START) *asked = 1, go = GO_MENU;
		if(cart && start_held(PAD_C)) go = GO_CART;
		if(drive == DRIVE_WAIT) drive = drive_now(0);
		if(drive == DRIVE_EMPTY) go = GO_MENU;
		if(drive == DRIVE_READY && only_music()) go = GO_MUSIC;
		if(go != GO_DISC) break;
		if(last || (drive == DRIVE_READY && n >= LEAST_FRAMES)) last++;
	}
	for(int32_t n = 0; go == GO_DISC && n < FLOOR_FRAMES; n++)
	{
		const int32_t t = n < TURN_FRAMES ? n * FULL / TURN_FRAMES : FULL;	/* slow at both ends */
		const uint32_t left = (uint32_t)(TURN - (TURN * (t * t / FULL * (3 * FULL - 2 * t) / FULL) >> 8));
		const int32_t under = 224 - 256 * sine_fine(left) / sine_fine(left + 0x4000);
		floor_put(n, left);
		scene_look((uint32_t)(under < 0 ? 0 : under));
		if(show(0, 0) & PAD_START) *asked = 1, go = GO_MENU;
		if(cart && start_held(PAD_C)) go = GO_CART;
	}
	dark();
	cubes_hide();
	return go;
}
