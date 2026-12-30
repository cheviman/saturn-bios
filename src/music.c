/*
 * Name:        music.c
 * Description: The menu's music player: the audio tracks of the disc that is in, a music CD's or a game's, with a blue and
 *              white disc over the water: it faces us, and lies down and turns while they sound.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 *
 * Sources: the SCSP User's Manual (ST-077-R2) for the disc's sound, which comes in by the external input and goes out by the
 * effect level of slots 16 and 17 (p. 80 and 86-87); libjanus's cd-block_cdda.c for the drive's commands (cdblock.c).
 */

#include "rom.h"

/* The SCSP: a slot's 20H bytes, its levels at 16H; the common control's MEM4MB and MVOL (p. 88-89). The 68000 isn't started: what
 * the SH-2 writes here is enough for the disc's sound. */
#define SCSP		0x25B00000
#define SLOTS		32
#define SLOT_LEVELS(n)	REG16(SCSP + (n) * 0x20 + 0x16)
#define SCSP_CONTROL	REG16(SCSP + 0x400)
#define MEM4MB		0x0200
#define MVOL_MOST	0x000F
#define SLOT_LEFT	16		/* EXTS0 and EXTS1 */
#define SLOT_RIGHT	17
#define LEVEL_WHOLE	(7 << 5)	/* EFSDL: 0 dB */
#define ONLY_LEFT	0x1F		/* EFPAN */
#define ONLY_RIGHT	0x0F

#define TRACK_DATA	0x40000000	/* a track list's long: control's bit 2, and the place in the last 24 bits */
#define TRACK_NONE	0xFFFFFFFF
#define TRACKS		99
#define LEAD_OUT	(TOC_LONGS - 1)
#define SECOND		75		/* frames of the disc's */

#define LIST_AT		5		/* the panel of tracks */
#define LIST_X		28		/* beside the disc, that is in the middle */
#define LIST_WIDTH	11
#define LIST_ROWS	14
#define NOW_AT		21		/* and the one of what sounds */
#define BAR_CELLS	20

#define SPIN_MOST	1100		/* what it turns in a frame, 65536 a turn: some 60 frames */
#define FLIP_FRAMES	32
#define LIE_STEP	6		/* of 256 a frame: what it takes to lie down, and to face us again */
#define LIE_PITCH	45		/* how far, 256 a turn: it is seen some 0.45 as high as it is wide */
#define DISC_SIZE	10800		/* its radius and its distance: 61 dots */
#define DISC_AWAY	45000

enum playing { STOPPED, PLAYING, PAUSED };
enum repeat { REPEAT_OFF, REPEAT_ALL, REPEAT_ONE, REPEATS };

struct music
{
	uint32_t count;			/* the audio tracks, */
	uint8_t track[TRACKS];		/* each one's number from 0, */
	uint32_t from[TRACKS], to[TRACKS];	/* where it begins and where the next one does */
	uint32_t cursor, top;		/* in `track`, as `now` */
	uint32_t now, at;		/* the one that sounds, and the frame address it is at */
	enum playing state;
	enum repeat repeat;
	uint32_t moving;		/* the drive was seen playing since it was told to */
	uint32_t spin, flip;
	int32_t speed, lie;		/* `lie`, 0 to 256: from facing us to lying down */
	uint32_t failed;
};
#define M		((struct music *)SCREEN_WORK)
_Static_assert(sizeof(struct music) <= SCREEN_BYTES, "the screen's work");

/* ---- the sound -------------------------------------------------------------------------------------------------- */

static void sound(int on)
{
	for(uint32_t i = 0; i < SLOTS; i++) SLOT_LEVELS(i) = 0;
	SCSP_CONTROL = on ? MEM4MB | MVOL_MOST : 0;
	if(!on) return;
	SLOT_LEVELS(SLOT_LEFT) = LEVEL_WHOLE | ONLY_LEFT;
	SLOT_LEVELS(SLOT_RIGHT) = LEVEL_WHOLE | ONLY_RIGHT;
}

/* From where M->at says: to the end of its track if it is to be repeated, or of the ones that follow it with no data between. */
static void play_now(void)
{
	uint32_t last = M->now;

	if(M->repeat != REPEAT_ONE) while(last + 1 < M->count && M->from[last + 1] == M->to[last]) last++;
	cd_play(M->at, M->to[last] - M->at);
}

static void play(uint32_t track, uint32_t at)
{
	M->now = track;
	M->at = at;
	M->moving = 0;
	M->state = disc_try(play_now) ? PLAYING : STOPPED;
	M->failed = M->state == STOPPED;
}

static void hold(enum playing state)
{
	M->failed = !disc_try(cd_pause);
	M->state = state;
}

/* ---- the disc that is in ---------------------------------------------------------------------------------------- */

static void tracks_find(const uint32_t *toc)
{
	M->count = M->cursor = M->top = M->now = 0;
	M->state = STOPPED;
	for(uint32_t i = 0; i < TRACKS && toc[i] != TRACK_NONE; i++)
	{
		if(toc[i] & TRACK_DATA) continue;
		M->track[M->count] = (uint8_t)i;
		M->from[M->count] = toc[i] & 0xFFFFFF;
		M->to[M->count++] = (i + 1 < TRACKS && toc[i + 1] != TRACK_NONE ? toc[i + 1] : toc[LEAD_OUT]) & 0xFFFFFF;
	}
	M->at = M->from[0];
}

/* Where the drive is, once a frame: the track that sounds, and what comes when the last one ends. */
static void follow(uint32_t where)
{
	const uint32_t status = where >> 24, at = where & 0xFFFFFF;

	if(M->state != PLAYING) return;
	if(status == CD_AT_PLAY)
	{
		M->moving = 1;
		for(uint32_t i = 0; i < M->count; i++)
			if(at >= M->from[i] && at < M->to[i])
			{
				if(M->cursor == M->now) M->cursor = i;		/* the list goes with it, unless it was moved away */
				M->now = i;
				M->at = at;
			}
	}
	else if(status == CD_AT_PAUSE && M->moving)
	{
		const uint32_t next = M->repeat == REPEAT_ONE ? M->now : M->now + 1 < M->count ? M->now + 1 : 0;
		if(M->repeat != REPEAT_OFF || next) play(next, M->from[next]);
		else
		{
			M->state = STOPPED;
			M->now = M->cursor = 0;
			M->at = M->from[0];
		}
	}
}

/* ---- the buttons ------------------------------------------------------------------------------------------------ */

static void track_go(uint32_t to)
{
	M->cursor = to;
	M->flip = FLIP_FRAMES;
	play(to, M->from[to]);
}

static void buttons(uint16_t pressed)
{
	if((pressed & PAD_DOWN) && M->cursor + 1 < M->count) M->cursor++;
	if((pressed & PAD_UP) && M->cursor) M->cursor--;
	if(pressed & (PAD_A | PAD_START))
	{
		if(M->state == STOPPED || M->cursor != M->now) track_go(M->cursor);
		else if(M->state == PLAYING) hold(PAUSED);
		else play(M->now, M->at);
	}
	if(pressed & PAD_RIGHT) track_go(M->now + 1 < M->count ? M->now + 1 : 0);
	/* Past its first seconds, the one before is its own beginning, as every player has it. */
	if(pressed & PAD_LEFT) track_go(M->at > M->from[M->now] + 3 * SECOND ? M->now : M->now ? M->now - 1 : M->count - 1);
	if((pressed & (PAD_L | PAD_R)) && M->state != STOPPED)
	{
		const uint32_t from = M->from[M->now], to = M->to[M->now];
		uint32_t at = pressed & PAD_R ? M->at + 10 * SECOND : M->at > from + 10 * SECOND ? M->at - 10 * SECOND : from;
		if(at + SECOND > to) at = to - from > SECOND ? to - SECOND : from;
		if(M->state == PLAYING) play(M->now, at);
		else M->at = at;
	}
	if(pressed & PAD_C)
	{
		M->repeat = (M->repeat + 1) % REPEATS;
		if(M->state == PLAYING) play(M->now, M->at);	/* its end is another one */
	}
	if(M->cursor < M->top) M->top = M->cursor;
	if(M->cursor >= M->top + LIST_ROWS) M->top = M->cursor - LIST_ROWS + 1;
}

/* ---- the picture ------------------------------------------------------------------------------------------------ */

#define RGB(r, g, b)	((uint16_t)((b) << 10 | (g) << 5 | (r)))

/* cd.py's dots: the edge, ten steps from blue to white, the plastic, its line, its groove and the planet. Its other side is the one that is
 * read, a silver with blue in it. */
static const uint16_t front[16] =
{
	0, RGB(2, 6, 18), RGB(1, 6, 26), RGB(4, 10, 28), RGB(7, 13, 28), RGB(11, 16, 29), RGB(14, 19, 29), RGB(17, 22, 29), RGB(20, 24, 30),
	RGB(23, 26, 30), RGB(26, 28, 30), RGB(30, 30, 31), RGB(18, 23, 29), RGB(8, 13, 23), RGB(13, 18, 27), RGB(29, 19, 7),
};
static const uint16_t back[16] =
{
	0, RGB(4, 7, 15), RGB(10, 14, 25), RGB(11, 16, 26), RGB(13, 17, 26), RGB(14, 18, 26), RGB(15, 19, 26), RGB(16, 20, 26), RGB(17, 21, 27),
	RGB(18, 22, 27), RGB(20, 23, 28), RGB(21, 24, 28), RGB(15, 18, 24), RGB(8, 11, 19), RGB(12, 15, 23), RGB(16, 20, 26),
};
static const uint16_t mirror[16] =
{
	0, RGB(2, 4, 12), RGB(1, 5, 19), RGB(3, 7, 19), RGB(5, 9, 20), RGB(8, 11, 20), RGB(10, 13, 20), RGB(12, 15, 21), RGB(14, 17, 21),
	RGB(16, 18, 21), RGB(18, 20, 21), RGB(20, 20, 21), RGB(12, 14, 19), RGB(6, 9, 16), RGB(10, 13, 19), RGB(19, 13, 6),
};

static void disc_frame(int there)
{
	const uint32_t frames = screen_count();
	const int32_t wanted = !there ? 0 : M->state == PLAYING ? SPIN_MOST : 0;
	struct cube disc;

	/* It takes a second to come to its speed and to stop, as a real one. */
	M->speed += wanted > M->speed ? (wanted - M->speed) / 32 + 1 : (wanted - M->speed) / 32 - (wanted < M->speed);
	M->spin -= (uint32_t)M->speed;		/* clockwise, as it is seen */
	const uint32_t flip = M->flip ? 256 - M->flip * 256 / FLIP_FRAMES : 0;
	if(M->flip) M->flip--;
	/* Stopped it faces us, and to play it lies down. */
	const int32_t down = there && M->state != STOPPED ? 256 : 0;
	if(M->lie < down) M->lie = M->lie + LIE_STEP > down ? down : M->lie + LIE_STEP;
	if(M->lie > down) M->lie = M->lie - LIE_STEP < down ? down : M->lie - LIE_STEP;
	const int32_t lie = M->lie * M->lie / 256 * (3 * 256 - 2 * M->lie) / 256;	/* slow at its ends */
	disc.x = 0;
	disc.y = 7900 + (sine(frames * 2) >> 5);
	disc.z = DISC_AWAY;
	cube_turn(&disc, flip * (3 * 256 - 2 * flip) / 256 * flip / 256, (uint32_t)(lie * LIE_PITCH / 256));
	disc_draw(&disc, M->spin, DISC_SIZE);
}

/* ---- the screen ------------------------------------------------------------------------------------------------- */

/* Minutes and seconds. */
static void put_short(uint32_t x, uint32_t y, enum text_style style, uint32_t frames)
{
	put_dec(x, y, style, frames / SECOND / 60, 2, ' ');
	put(x + 2, y, style, ":");
	put_dec(x + 3, y, style, frames / SECOND % 60, 2, '0');
}

static void list_put(void)
{
	put_panel(LIST_X, LIST_AT - 1, LIST_WIDTH, LIST_ROWS + 2);
	for(uint32_t i = 0; i < LIST_ROWS && M->top + i < M->count; i++)
	{
		const uint32_t n = M->top + i, y = LIST_AT + i;
		const enum text_style style = n == M->cursor ? TEXT_LIT : n == M->now && M->state != STOPPED ? TEXT_TITLE : TEXT;
		if(n == M->cursor) put(LIST_X + 1, y, style, "         ");
		if(n == M->now && M->state != STOPPED) put(LIST_X + 1, y, style, M->state == PLAYING ? ">" : "=");
		put_dec(LIST_X + 2, y, style, M->track[n] + 1u, 2, ' ');
		put_short(LIST_X + 5, y, style, M->to[n] - M->from[n]);
	}
}

static void now_put(void)
{
	static const char * const states[] = { "STOPPED", "PLAYING", "PAUSED" };
	static const char * const repeats[] = { "REPEAT: OFF", "REPEAT: ALL", "REPEAT: ONE" };
	const uint32_t from = M->from[M->now], whole = M->to[M->now] - from, gone = M->at - from;

	put_panel(1, NOW_AT - 1, TEXT_COLUMNS - 2, 4);
	put(2, NOW_AT, M->state == PLAYING ? TEXT_TITLE : TEXT_DIM, M->failed ? "THE DRIVE SAID NO" : states[M->state]);
	put(26, NOW_AT, TEXT_DIM, repeats[M->repeat]);
	put(2, NOW_AT + 1, TEXT_DIM, "TRACK");
	put_dec(8, NOW_AT + 1, TEXT, M->track[M->now] + 1u, 2, ' ');
	put_short(11, NOW_AT + 1, TEXT, gone);
	put_bar(17, NOW_AT + 1, TEXT_MARK, whole >> 8 ? gone / (whole >> 8) : 0, 15);
	put_short(33, NOW_AT + 1, TEXT_DIM, whole);
}

void music_screen(void)
{
	uint16_t pressed = 0;
	int there = 0;

	for(uint32_t i = 0; i < SCREEN_BYTES / 4; i++) ((uint32_t *)SCREEN_WORK)[i] = 0;
	disc_start(cd_dots, front, back, mirror);
	sound(1);
	do
	{
		uint32_t where;
		const enum drive drive = drive_now(&where);

		if(drive == DRIVE_EMPTY) there = 0;	/* not while it seeks */
		else if(!there && drive == DRIVE_READY)
		{
			tracks_find(disc_toc());
			there = 1;
		}
		screen_title(TITLE_MUSIC);
		if(there && M->count)
		{
			follow(where);
			buttons(pressed);
			list_put();
			now_put();
			put(2, HINT_AT, TEXT_DIM, "A: PLAY, PAUSE   LEFT RIGHT: TRACK");
			put(2, HINT_AT + 1, TEXT_DIM, "L R: 10 SECONDS  C: REPEAT  B: BACK");
		}
		else
		{
			put_panel(1, NOW_AT - 1, TEXT_COLUMNS - 2, 4);
			put(2, NOW_AT, TEXT, there ? "NO MUSIC ON THIS DISC" : drive == DRIVE_WAIT ? "THE DRIVE IS READING THE DISC..." : "PUT A MUSIC CD IN");
			put(2, HINT_AT, TEXT_DIM, "B: BACK");
		}
		disc_frame(there && M->count);
		pressed = screen_frame();
	} while(!(pressed & PAD_B));
	if(there && M->state == PLAYING) hold(PAUSED);
	sound(0);
	cubes_hide();
}
