/*
 * Name:        cubes.c
 * Description: The menu's cubes on the VDP1: each a sign of its own on its six faces, lit from the left and above, over the
 *              water, that gives them back upside down. The fall comes worked out in the ROM (fall.py); the rest is turned and
 *              put in perspective here, a frame at a time.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    30-12-2026
 * Author:      Sebastian Toyos
 *
 * Sources: ST-013-R3 (VDP1) for the command tables, the colour lookup tables and the Gouraud shading; ST-058-R2 (VDP2) for the
 * sprites' data and colour calculation, the line scroll and the colour offset.
 */

#include "rom.h"

#define VDP1_VRAM	0x25C00000
#define TVMR		REG16(0x25D00000)
#define FBCR		REG16(0x25D00002)
#define PTMR		REG16(0x25D00004)
#define EWDR		REG16(0x25D00006)
#define EWLR		REG16(0x25D00008)
#define EWRR		REG16(0x25D0000A)

#define SCRCTL		REG16(0x25F8009A)
#define LSTA1U		REG16(0x25F800A4)
#define LSTA1L		REG16(0x25F800A6)
#define SPCTL		REG16(0x25F800E0)
#define CRAOFB		REG16(0x25F800E6)
#define CCCTL		REG16(0x25F800EC)
#define PRISA		REG16(0x25F800F0)
#define CCRSA		REG16(0x25F80100)
#define CLOFEN		REG16(0x25F80110)
#define CLOFSL		REG16(0x25F80112)
#define COAR		REG16(0x25F80114)
#define COAG		REG16(0x25F80116)
#define COAB		REG16(0x25F80118)

/* The VDP1's memory: a first table that goes to one of two lists, the one being drawn while the other is written. A list has a
 * table for each face that is seen, three a cube at the most, and as many for what the water gives back. */
#define SHADES_AT	0x0400		/* a Gouraud table for each face, a set for each list */
#define SHADES_BYTES	0x0400
#define COLOURS_AT	0x2000		/* a lookup table of 16 colours a cube */
#define FACES_AT	0x2800
#define DISC_AT		0x5800		/* behind the faces: the disc's dots, and its colours where the cubes have theirs */
#define DISC_SIDE	128
#define DISC_BYTES	(DISC_SIDE * DISC_SIDE / 2)
#define DISC_COLOURS	(COLOURS_AT + CUBES * 32)
#define LETTERS_AT	0x7800		/* rain.py's faces */
#define LIST_AT		0xE000
#define LIST_BYTES	0x1400

#define TABLE		32		/* a command table's bytes */
#define TO_LINK		0x5000		/* CMDCTRL: nothing drawn, and on to CMDLINK */
#define END		0x8000
#define SYSTEM_CLIP	9
#define LOCAL		10
#define SPRITE		2		/* a distorted one */
#define POLYGON		4
#define MODE_SPRITE	0x00CC		/* CMDPMOD: no end codes, every dot drawn, a lookup table's colours, Gouraud */
#define MODE_DISC	0x008C		/* as MODE_SPRITE, but a dot of code 0 isn't drawn */
#define MODE_FLAT	0x0088		/* and with no Gouraud: its table has palette codes */
#define MODE_POLYGON	0x00E8		/* the colour as it is given */

/* The reflections are palette codes and the cubes RGB: the VDP2 tells them by bit 15 (sprite type 5, mixed). Theirs have
 * priority code 1 and colour calculation code 1, for the water to be seen through them. */
#define MIRROR		0x1800
#define MIRROR_CRAM	512		/* where their colours are */
#define MIRROR_DISC	64		/* the disc's, behind the cubes' */

#define WAVES		(VDP2_VRAM + 0x8000)
#define LINES		224
#define HORIZON		112		/* art.py's */
#define MIDDLE		160
#define LENS		256		/* dots a side has at a distance of one */
#define NEAR		900
#define NEAREST		5300		/* one with its middle nearer isn't drawn: a corner of it may be behind us */
#define CLEAR		128		/* room enough between two cubes for the sums' errors */
#define SHADOW		(MIRROR + 7)	/* a colour that no reflection has: black */

/* In low work RAM, behind the menu's (menu.h). */
struct cubes_work
{
	uint32_t list;			/* the one to write next */
	uint32_t ready;			/* it is written: 1 + its number */
	int32_t glow[CUBES_MOST];	/* what the colours in the VDP1 were made with */
	int32_t fresh[CUBES_MOST];	/* and what they are to be made with next */
	uint32_t count;			/* the cubes there are */
	uint32_t water;			/* and they are on it: it moves */
};
#define C		((struct cubes_work *)(ROM_WORK + 0x30000))

/* The drawing is for speed and the rest for size: 24 cubes are to be ready within a frame. */
#define FAST	__attribute__((optimize("O2")))

struct point
{
	int16_t x, y;
};

/* The corners are numbered by the sides they are on: 1 to the right, 2 above, 4 behind. A face's four, from its picture's
 * corner above on the left and clockwise as seen from outside; the side it looks along and which way. */
static const struct
{
	uint8_t corner[4];
	int8_t side, way;
} faces[6] =
{
	{ { 2, 3, 1, 0 }, 2, -1 }, { { 3, 7, 5, 1 }, 0, 1 }, { { 6, 2, 0, 4 }, 0, -1 },
	{ { 6, 7, 3, 2 }, 1, 1 }, { { 0, 1, 5, 4 }, 1, -1 }, { { 7, 6, 4, 5 }, 2, 1 },
};

#define UPPER	3		/* the face that looks up */

int32_t sine(uint32_t turn)
{
	return ART_SINE[turn & 255];
}

static int32_t clamp(int32_t v, int32_t low, int32_t high)
{
	return v < low ? low : v > high ? high : v;
}

static void table(uint32_t at, uint32_t control, uint32_t mode, uint32_t colour, uint32_t picture, uint32_t size,
	const struct point *p, uint32_t shades)
{
	REG32(at) = control << 16;
	REG32(at + 4) = mode << 16 | colour;
	REG32(at + 8) = picture / 8 << 16 | size;
	for(uint32_t i = 0; i < 4; i++) REG32(at + 12 + i * 4) = (uint32_t)p[i].x << 16 | (uint16_t)p[i].y;
	REG32(at + 28) = shades / 8 << 16;
}

void cubes_start(void)
{
	static const struct point none[4];
	static const struct point whole[4] = { { 0, 0 }, { 0, 0 }, { 319, LINES - 1 }, { 0, 0 } };

	REG16(VDP1_VRAM) = END;
	for(uint32_t i = 0; i < CUBES * FACE_BYTES; i += 4) REG32(VDP1_VRAM + FACES_AT + i) = *(const uint32_t *)(ART_FACES + i);
	for(uint32_t list = 0; list < 2; list++)
	{
		const uint32_t at = VDP1_VRAM + LIST_AT + list * LIST_BYTES;
		table(at, SYSTEM_CLIP, 0, 0, 0, 0, whole, 0);
		table(at + TABLE, LOCAL, 0, 0, 0, 0, none, 0);
		REG16(at + 2 * TABLE) = END;
	}
	C->list = C->ready = 0;
	for(uint32_t i = 0; i < CUBES_MOST; i++) C->glow[i] = -1;
	C->count = CUBES;
	C->water = 1;
	/* The frame buffers change every frame, each erased to 0, nothing, once it was shown (ST-013-R3, FBCR and PTMR). */
	TVMR = 0;
	EWDR = 0;
	EWLR = 0;
	EWRR = 320 / 8 << 9 | (LINES - 1);
	FBCR = 0;
	PTMR = 2;
	for(uint32_t y = 0; y < LINES; y++) REG32(WAVES + y * 4) = 0;
	SCRCTL = 0x0200;		/* NBG1's lines, each moved by a long of the table */
	LSTA1U = 0;
	LSTA1L = 0x8000 / 2;
	SPCTL = 0x0425;			/* type 5, RGB too; what has priority 4 or less is mixed */
	CRAOFB = MIRROR_CRAM / 256 << 4;
	PRISA = 0x0405;			/* RGB's 5, the reflections' 4: over the picture and under the characters */
	CCRSA = 0x0E00;			/* the reflections': 17 parts of them and 15 of the water */
	CCCTL = 0x0041;			/* the sprites, and NBG0 as scene_start left it: the register can't be read */
}

void cubes_hide(void)
{
	REG16(VDP1_VRAM) = END;
	C->ready = 0;
	for(uint32_t y = 0; y < LINES; y++) REG32(WAVES + y * 4) = 0;
}

void cube_turn(struct cube *cube, uint32_t yaw, uint32_t pitch)
{
	const int32_t s = sine(yaw), c = sine(yaw + 64), t = sine(pitch), d = sine(pitch + 64);
	int32_t (*m)[3] = cube->side;

	/* The pitch first and then the yaw. */
	m[0][0] = c;
	m[0][1] = 0;
	m[0][2] = s;
	m[1][0] = (-s * t) >> 14;
	m[1][1] = d;
	m[1][2] = (c * t) >> 14;
	m[2][0] = (-s * d) >> 14;
	m[2][1] = -t;
	m[2][2] = (c * d) >> 14;
}

void cube_fall(struct cube *cube, uint32_t i, uint32_t frame)
{
	const int16_t *at = ART_FALL + (frame * CUBES + i) * 7;
	const int32_t w = at[3], x = at[4], y = at[5], z = at[6];
	int32_t (*m)[3] = cube->side;

	cube->x = at[0] * 2;
	cube->y = at[1] * 2;
	cube->z = at[2] * 2;
	m[0][0] = 16384 - ((y * y + z * z) >> 13);
	m[0][1] = (x * y + w * z) >> 13;
	m[0][2] = (x * z - w * y) >> 13;
	m[1][0] = (x * y - w * z) >> 13;
	m[1][1] = 16384 - ((x * x + z * z) >> 13);
	m[1][2] = (y * z + w * x) >> 13;
	m[2][0] = (x * z + w * y) >> 13;
	m[2][1] = (y * z - w * x) >> 13;
	m[2][2] = 16384 - ((x * x + y * y) >> 13);
}

void letters_start(const uint8_t *faces)
{
	for(uint32_t i = 0; i < LETTERS * FACE_BYTES; i += 4) REG32(VDP1_VRAM + LETTERS_AT + i) = *(const uint32_t *)(faces + i);
}

/* ---- the colours ------------------------------------------------------------------------------------------------ */

static uint32_t rgb(const int32_t *c)
{
	return (uint32_t)(clamp(c[2], 0, 31) << 10 | clamp(c[1], 0, 31) << 5 | clamp(c[0], 0, 31));
}

/* A cube's 16, in the order of art.py's dots, and its reflection's, one for each face. */
static void colours_put(uint32_t i, int32_t glow)
{
	static const int8_t own[CUBES][3] = { { 5, 22, 10 }, { 3, 18, 27 }, { 28, 7, 8 }, { 18, 9, 28 }, { 30, 11, 20 }, { 29, 20, 3 } };
	static const int8_t grey[3] = { 8, 11, 19 }, sign[3] = { 17, 20, 27 };
	static const int8_t more[] = { -12, 7, -5, 0, -2 };
	const uint32_t at = VDP1_VRAM + COLOURS_AT + i * 32, option = i % CUBES;
	int32_t face[3], mark[3], c[3];

	for(uint32_t k = 0; k < 3; k++)
	{
		face[k] = grey[k] + ((own[option][k] - grey[k]) * glow >> 8);
		mark[k] = sign[k] + ((31 - sign[k]) * glow >> 8);
	}
	for(uint32_t dot = 0; dot < 11; dot++)
	{
		for(uint32_t k = 0; k < 3; k++)
			c[k] = dot < 5 ? face[k] + more[dot] : dot < 9 ? face[k] - 2 + ((mark[k] - face[k] + 2) * (int32_t)(dot - 4) / 5)
				: dot == 9 ? mark[k] : face[k] - 8;
		REG16(at + dot * 2) = (uint16_t)(0x8000 | rgb(c));
	}
	for(uint32_t f = 0; f < 6; f++)
	{
		static const int8_t light[6] = { -1, -5, 0, 4, -7, -6 };
		for(uint32_t k = 0; k < 3; k++) c[k] = face[k] + light[f];
		REG16(VDP2_CRAM + (MIRROR_CRAM + 1 + i * 8 + f) * 2) = (uint16_t)rgb(c);
	}
}

/* ---- the drawing ------------------------------------------------------------------------------------------------ */

/* A face's shades at its corners: more light where it looks to the left, up and to us, and towards its upper edge. 16 leaves
 * the colour as it is (ST-013-R3, Gouraud shading). */
static void FAST shades_put(uint32_t at, const struct cube *cube, uint32_t f, const int32_t corner[8][3])
{
	const int32_t *n = cube->side[faces[f].side];
	const int32_t light = faces[f].way * (-8 * n[0] + 11 * n[1] - 8 * n[2]) >> 14;

	for(uint32_t i = 0; i < 4; i++)
	{
		const int32_t *r = corner[faces[f].corner[i]];
		const int32_t level = 15 + light * 3 / 5 + ((r[1] * 3 - r[0]) >> 10);
		const int32_t c[3] = { level + 1, level, level + 1 };
		REG16(at + i * 2) = (uint16_t)rgb(c);
	}
}

static int32_t along(const int32_t *n, const int32_t *v)
{
	return (n[0] * v[0] >> 14) + (n[1] * v[1] >> 14) + (n[2] * v[2] >> 14);
}

/* Which of two cubes can hide a piece of the other: 1, `a` is behind; 2, `b` is; 0, neither. Seen from the eye in bits 0 and 1, and
 * from the eye under the water, that sees the reflections, in bits 2 and 3.
 *
 * Between two cubes that don't touch there is a plane, and the one at the eye's side of it is never hidden by the other. The
 * planes tried are the ones of their faces, and the one that leaves most room between them is taken. The distance alone doesn't
 * tell: in the row all six are as far, and each one's side goes behind the next one towards the middle.
 *
 * With room `enough` a plane is taken with no more looked for, for time: any of them is right about its two cubes, but the ones with
 * less room say more often that one hides the other when it doesn't, and three of those can go round in a ring. */
static uint32_t FAST behind(const struct cube *a, const struct cube *b, int32_t enough)
{
	const int32_t apart[3] = { b->x - a->x, b->y - a->y, b->z - a->z };
	const int32_t *plane = a->side[0];
	int32_t most = -(1 << 30), from = 0, to = 0;	/* where a ends and b begins, from a's middle on */
	uint32_t out = 0;

	for(uint32_t i = 0; i < 6; i++)
	{
		const struct cube *other = i < 3 ? b : a;
		const int32_t *n = i < 3 ? a->side[i] : b->side[i - 3];
		const int32_t d = along(n, apart), side = d < 0 ? -1 : 1;
		int32_t reach = 0;
		for(uint32_t k = 0; k < 3; k++)
		{
			const int32_t l = along(n, other->side[k]);
			reach += (l < 0 ? -l : l) >> 3;
		}
		const int32_t room = d * side - reach - 2048;	/* half a side is 2048 */
		if(room <= most) continue;
		most = room;
		plane = n;
		from = side * (i < 3 ? 2048 : reach);
		to = d - side * (i < 3 ? reach : 2048);
		if(room > enough) break;
	}
	if(most < 0) from = to = (from + to) / 2;	/* they are one in the other by a little, as they hit */
	for(uint32_t under = 0; under < 2; under++)
	{
		const int32_t eye[3] = { -a->x, (under ? -EYE : EYE) - a->y, -a->z };
		const int32_t e = along(plane, eye);
		const int32_t past_a = along(plane, apart) < 0 ? e < from : e > from, before_b = along(plane, apart) < 0 ? e > to : e < to;
		if(past_a != before_b) out |= (past_a ? 1u : 2u) << under * 2;
	}
	return out;
}

/* The order to draw them in, what is behind first: `after[i]` has a bit for each one that goes before i. */
static void FAST order_put(uint8_t *order, const uint32_t *after, const struct cube *cubes, uint32_t count)
{
	uint32_t left = (1u << count) - 1;

	for(uint32_t k = 0; k < count; k++)
	{
		int32_t next = -1, free = 0;
		for(int32_t i = 0; i < (int32_t)count; i++)
		{
			if(!(left >> i & 1)) continue;
			const int32_t now = !(after[i] & left);
			/* The farthest of those with nothing left behind them; three can go round in a ring, and then the farthest of all. */
			if(next < 0 || now > free || (now == free && cubes[i].z > cubes[next].z)) next = i, free = now;
		}
		order[k] = (uint8_t)next;
		left &= ~(1u << next);
	}
}

/* Where it is on the screen. 32 bits hold the products: what is drawn is at less than 16 sides from us, 65536, and the scale is 18641
 * at the most, at NEAR. */
static inline struct point point_of(int32_t x, int32_t y, int32_t z)
{
	const int32_t scale = (LENS << 16) / clamp(z, NEAR, 1 << 20);

	return (struct point){ (int16_t)clamp(MIDDLE + ((x * scale) >> 16), -900, 900),
		(int16_t)clamp(HORIZON - (((y - EYE) * scale) >> 16), -900, 900) };
}

void FAST cubes_draw(const struct cube *cubes, uint32_t count, const int32_t (*shadows)[4][3])
{
	const uint32_t list = C->list, passes = shadows ? 1 : 2;
	uint32_t at = VDP1_VRAM + LIST_AT + list * LIST_BYTES + 2 * TABLE, shades = SHADES_AT + list * SHADES_BYTES;
	int32_t corner[8][3];
	struct point seen[8];
	uint8_t order[2][CUBES_MOST];
	uint32_t after[2][CUBES_MOST] = { { 0 } };
	struct { int32_t x, y, reach; } round[CUBES_MOST];

	/* The circle each is in on the screen: two whose circles are apart hide nothing of each other. 0.87 is a cube's middle to its
	 * corner. Only looked at for the many over a floor: the menu's six are all asked about. */
	for(uint32_t i = 0; i < count; i++)
	{
		const struct point middle = point_of(cubes[i].x, cubes[i].y, cubes[i].z);
		round[i].x = middle.x;
		round[i].y = middle.y;
		round[i].reach = cubes[i].z < NEAREST ? -10000 : LENS * 3600 / (cubes[i].z - 3600) + 2;
	}
	for(uint32_t i = 0; i < count; i++)
		for(uint32_t j = i + 1; j < count; j++)
		{
			if(shadows)
			{
				const int32_t x = round[i].x - round[j].x, y = round[i].y - round[j].y, reach = round[i].reach + round[j].reach;
				if(x > reach || x < -reach || y > reach || y < -reach) continue;
			}
			const uint32_t which = behind(&cubes[i], &cubes[j], shadows ? CLEAR : 1 << 30);
			for(uint32_t under = 0; under < passes; under++)
			{
				if(which >> under * 2 & 1) after[under][j] |= 1u << i;
				if(which >> under * 2 & 2) after[under][i] |= 1u << j;
			}
		}
	for(uint32_t under = 0; under < passes; under++) order_put(order[under], after[under], cubes, count);
	for(uint32_t i = 0; shadows && i < count; i++)
	{
		struct point p[4];
		if(!shadows[i][0][2]) continue;
		for(uint32_t v = 0; v < 4; v++) p[v] = point_of(shadows[i][v][0], shadows[i][v][1], shadows[i][v][2]);
		table(at, POLYGON, MODE_POLYGON, SHADOW, 0, 0, p, 0);
		at += TABLE;
	}
	for(uint32_t mirrored = passes; mirrored--; )	/* the reflections, and then the cubes over them */
		for(uint32_t k = 0; k < count; k++)
		{
			const uint32_t i = order[mirrored][k];
			const struct cube *cube = &cubes[i];
			int32_t above = 900, below = -900;
			if(shadows && cube->z < NEAREST) continue;
			for(uint32_t v = 0; v < 8; v++)
			{
				for(uint32_t a = 0; a < 3; a++)
					corner[v][a] = ((v & 1 ? cube->side[0][a] : -cube->side[0][a]) + (v & 2 ? cube->side[1][a] : -cube->side[1][a]) +
						(v & 4 ? cube->side[2][a] : -cube->side[2][a])) >> 3;
				const int32_t y = cube->y + corner[v][1];
				seen[v] = point_of(cube->x + corner[v][0], mirrored ? -y : y, cube->z + corner[v][2]);
				if(seen[v].y < above) above = seen[v].y;
				if(seen[v].y > below) below = seen[v].y;
			}
			if(below < 0 || above >= LINES) continue;
			for(uint32_t f = 0; f < 6; f++)
			{
				struct point p[4];
				for(uint32_t c = 0; c < 4; c++) p[c] = seen[faces[f].corner[c]];
				/* Clockwise on the screen it looks at us; its reflection goes the other way round. */
				const int32_t area = (p[2].x - p[0].x) * (p[3].y - p[1].y) - (p[2].y - p[0].y) * (p[3].x - p[1].x);
				if(mirrored ? area >= 0 : area <= 0) continue;
				if(mirrored) table(at, POLYGON, MODE_POLYGON, MIRROR + 1 + i * 8 + f, 0, 0, p, 0);
				else
				{
					const uint32_t picture = f == UPPER && cube->letter ? LETTERS_AT + (cube->letter - 1) * FACE_BYTES : FACES_AT + i % CUBES * FACE_BYTES;
					shades_put(VDP1_VRAM + shades, cube, f, (const int32_t (*)[3])corner);
					table(at, SPRITE, MODE_SPRITE, (COLOURS_AT + i * 32) / 8, picture, FACE_SIZE / 8 << 8 | FACE_SIZE, p, shades);
					shades += 8;
				}
				at += TABLE;
			}
		}
	REG16(at) = END;
	for(uint32_t i = 0; i < count; i++) C->fresh[i] = cubes[i].glow;
	C->count = count;
	C->water = !shadows;
	C->ready = list + 1;
}

/* ---- the disc --------------------------------------------------------------------------------------------------- */

void disc_start(const uint8_t *dots, const uint16_t front[16], const uint16_t back[16], const uint16_t mirror[16])
{
	const uint32_t at = VDP1_VRAM + DISC_COLOURS;

	for(uint32_t i = 0; i < DISC_BYTES; i += 4) REG32(VDP1_VRAM + DISC_AT + i) = *(const uint32_t *)(dots + i);
	for(uint32_t i = 0; i < 16; i++)
	{
		REG16(at + i * 2) = front[i] | 0x8000;
		REG16(at + 32 + i * 2) = back[i] | 0x8000;
		REG16(at + 64 + i * 2) = back[1] | 0x8000;		/* its thickness: the edge's colour */
		REG16(at + 96 + i * 2) = (uint16_t)(MIRROR | (MIRROR_DISC + i));
		REG16(VDP2_CRAM + (MIRROR_CRAM + MIRROR_DISC + i) * 2) = mirror[i];
	}
}

/* A sine between two of the table's steps: 65536 a turn. */
int32_t sine_fine(uint32_t turn)
{
	const int32_t from = sine(turn >> 8), to = sine((turn >> 8) + 1);

	return from + ((to - from) * (int32_t)(turn & 255) >> 8);
}

void disc_draw(const struct cube *disc, uint32_t spin, int32_t size)
{
	const uint32_t list = C->list, shades = SHADES_AT + list * SHADES_BYTES;
	const int32_t s = sine_fine(spin), c = sine_fine(spin + 0x4000);
	uint32_t at = VDP1_VRAM + LIST_AT + list * LIST_BYTES + 2 * TABLE;
	int32_t corner[4][3];
	/* Which side is seen: the direction from the eye to its middle against the one it faces, both of them away from us. */
	const int32_t *n = disc->side[2];
	const int back = disc->x / 16 * (n[0] / 16) + (disc->y - EYE) / 16 * (n[1] / 16) + disc->z / 16 * (n[2] / 16) < 0;

	for(uint32_t i = 0; i < 4; i++)
	{
		/* Clockwise from the one above on the left, turned in its plane. */
		const int32_t u = i == 1 || i == 2 ? 1 : -1, v = i < 2 ? 1 : -1;
		const int32_t across = u * c - v * s, up = u * s + v * c;
		for(uint32_t a = 0; a < 3; a++)
			corner[i][a] = ((across * (disc->side[0][a] >> 2) + up * (disc->side[1][a] >> 2)) >> 14) * size >> 12;
	}
	/* Every corner at its middle's distance: the VDP1 stretches a picture over four corners with no perspective in it, and one
	 * given to the corners alone bends the disc like an egg. So it is a true ellipse, whichever way it is turned. */
	const int32_t scale = (LENS << 16) / clamp(disc->z, NEAR, 1 << 20);
	for(uint32_t pass = 0; pass < 3; pass++)	/* what the water gives back, its thickness behind it, and itself */
	{
		struct point p[4];
		for(uint32_t i = 0; i < 4; i++)
		{
			const int32_t deep = pass == 1 ? (back ? -size : size) / 28 : 0;
			const int32_t x = disc->x + corner[i][0] + (n[0] * deep >> 14), y = disc->y + corner[i][1] + (n[1] * deep >> 14);
			p[i].x = (int16_t)clamp(MIDDLE + (int32_t)((int64_t)x * scale >> 16), -900, 900);
			p[i].y = (int16_t)clamp(HORIZON - (int32_t)((int64_t)((pass ? y : -y) - EYE) * scale >> 16), -900, 900);
			if(pass == 2)
			{
				/* The light doesn't turn with it: more of it above and on the left, as on a shiny disc. */
				const int32_t level = 16 + (corner[i][1] * 7 - corner[i][0] * 6) / size;
				const int32_t light[3] = { level, level, level + 1 };
				REG16(VDP1_VRAM + shades + i * 2) = (uint16_t)rgb(light);
			}
		}
		table(at, SPRITE, pass == 2 ? MODE_DISC : MODE_FLAT, (DISC_COLOURS + (pass == 2 ? back * 32 : pass ? 64 : 96)) / 8, DISC_AT,
			DISC_SIDE / 8 << 8 | DISC_SIDE, p, shades);
		at += TABLE;
	}
	REG16(at) = END;
	C->ready = list + 1;
}

void cubes_show(uint32_t frame)
{
	if(C->ready)
	{
		REG16(VDP1_VRAM + 2) = (uint16_t)((LIST_AT + (C->ready - 1) * LIST_BYTES) / 8);
		REG16(VDP1_VRAM) = TO_LINK;
		C->list = !(C->ready - 1);
		C->ready = 0;
	}
	for(uint32_t i = 0; i < C->count; i++)
		if(C->glow[i] != C->fresh[i]) colours_put(i, C->glow[i] = C->fresh[i]);
	if(!C->water) return;
	/* The nearer to us, the longer and wider the waves; the table's longs have the dots in their upper half. */
	for(uint32_t y = HORIZON; y < LINES; y++)
	{
		const uint32_t deep = y - HORIZON;
		const int32_t move = sine(frame * 2 + 2048 * 6 / (deep + 12) * 2) + sine(frame * 3 - deep * 9) / 2;
		REG32(WAVES + y * 4) = (uint32_t)(move * (int32_t)(deep + 16) / 32) & 0x07FFFF00;
	}
}

void scene_light(int32_t light)
{
	CLOFSL = 0;
	COAR = COAG = COAB = (uint16_t)(light & 0x1FF);
	CLOFEN = light ? 0x0043 : 0;	/* the characters, the picture and the cubes */
}
