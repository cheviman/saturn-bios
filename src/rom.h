/*
 * Name:        rom.h
 * Description: What saturn-bios's own files share: the registers more than one of them uses, the controllers (pads.c),
 *              the text on screen (text.c), the cubes (cubes.c), the CD block (cdblock.c), the start (boot.c, services.c), the menu
 *              (menu.c) and its screens.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    30-12-2026
 * Author:      Sebastian Toyos
 */
#ifndef SATURN_BIOS_ROM_H
#define SATURN_BIOS_ROM_H

#include <stdint.h>

#include "bios.h"

#define REG8(a)		(*(volatile uint8_t *)(a))
#define REG16(a)	(*(volatile uint16_t *)(a))
#define REG32(a)	(*(volatile uint32_t *)(a))

/* The free-running timer (SH7604 hardware manual, section 11), at phi/128: a tick is some 4.5 us. */
#define FRC_H		REG8(0xFFFFFE12)
#define FRC_L		REG8(0xFFFFFE13)
#define TCR		REG8(0xFFFFFE16)
#define TCR_128		2

#define SCU_IST		REG32(0x25FE00A4)

#define VDP2_VRAM	0x25E00000
#define VDP2_CRAM	0x25F00000
#define VDP2_REGS	0x25F80000
#define TVMD		REG16(0x25F80000)
#define TVMD_DISP	0x8000
#define TVSTAT		REG16(0x25F80004)
#define TVSTAT_VBLANK	0x0008

/* The menu's memory, in low work RAM: the ROM has no variables (bios.ld), and it is left at 0 for the program. */
#define ROM_WORK	0x00200000
#define PICTURE_WORK	(ROM_WORK + 0x33000)	/* text.c's, behind menu.h's and cubes.c's: menu.c leaves them all at 0 */
#define SCREEN_WORK	(ROM_WORK + 0x3D000)	/* the screen's that is up: it finds what the last one left */
#define SCREEN_BYTES	0x2000
#define STATE_AT	(ROM_WORK + 0x0C00)	/* struct state, between the screen's copy and menu.h's */

/* ---- pads.c ----------------------------------------------------------------------------------------------------- */

#define PORTS		2
#define CONNECTORS	6
#define PADS_MAX	(PORTS * CONNECTORS)
#define PAD_DATA	15		/* the most a peripheral gives in the 15-byte mode (ST-169-R1, figure 3.8) */

/* What a peripheral says it is: its SATURN peripheral ID, the type in the upper half and its bytes in the lower one
 * (ST-169-R1, figure 3.15; libjanus's smpc/peripheral.h has each one's table or bulletin). */
#define ID_PAD		0x02
#define ID_WHEEL	0x13
#define ID_MISSION	0x15
#define ID_PAD3D	0x16
#define ID_MISSION6	0x19
#define ID_POINTER	0x23
#define ID_KEYBOARD	0x34
#define ID_MD3		0xE1
#define ID_MD6		0xE2
#define ID_MOUSE	0xE3
/* Not one of the SMPC's: the Stunner shows itself in the port's status and has no ID (its bulletin). */
#define ID_GUN		0xA0
#define ID_EMPTY	0xFF

/* The buttons, 1 for one that is down: the first two bytes of a pad's data the other way up (ST-169-R1, table 3.10). */
#define PAD_RIGHT	0x8000
#define PAD_LEFT	0x4000
#define PAD_DOWN	0x2000
#define PAD_UP		0x1000
#define PAD_START	0x0800
#define PAD_A		0x0400
#define PAD_C		0x0200
#define PAD_B		0x0100
#define PAD_R		0x0080
#define PAD_X		0x0040
#define PAD_Y		0x0020
#define PAD_Z		0x0010
#define PAD_L		0x0008

struct pad
{
	uint8_t port, connector;	/* from 0 */
	uint8_t id, bytes;
	uint8_t data[PAD_DATA];
};

struct pads
{
	uint8_t status[PORTS];		/* the port's status: F0H nothing, F1H one, else a multitap (figure 3.14) */
	uint8_t count;
	struct pad pad[PADS_MAX];	/* an empty connector of a multitap too, as ID_EMPTY */
};

void vblank_wait(void);
/* Asks the SMPC for both ports, with vblank_wait just done. 0 if it didn't answer: `pads` has nothing then. */
int pads_read(struct pads *pads);
#define STATUS_BYTES	16
int status_read(uint8_t status[STATUS_BYTES]);	/* the SMPC's own: its clock and its memory (settings.c). 0 if it didn't answer */
void smpc_call(uint32_t command, const uint8_t *parameters, uint32_t n);
uint16_t pad_mask(uint32_t id);			/* the buttons that kind has */
uint16_t pad_buttons(const struct pad *pad);
uint16_t pads_buttons(const struct pads *pads);	/* every one's together */

/* ---- text.c ----------------------------------------------------------------------------------------------------- */

#define TEXT_COLUMNS	40
#define TEXT_ROWS	28

enum text_style { TEXT, TEXT_DIM, TEXT_TITLE, TEXT_LIT, TEXT_MARK };
#define PICTURE_BUTTONS	13		/* a drawn controller's buttons, each with colours of its own (pads.py) */

void picture_start(void);
void text_start(uint16_t back);		/* NBG0 as a screen of characters, over that back colour */
void scene_start(void);			/* the menu's: the characters over the picture, their panels letting it through */
void text_end(void);			/* the picture as picture_start leaves it, and the memory it took at 0 */
void text_clear(void);
void text_show(void);			/* what was put since, on the screen: call it in V-blank */
/* In the console's language, if texts.py has it. */
uint32_t put(uint32_t x, uint32_t y, enum text_style style, const char *s);	/* the column behind it */
void put_name(uint32_t x, uint32_t y, enum text_style style, const char *s, uint32_t n);	/* to its 0 or `n` */
const char *text_of(const char *s);	/* that English text in the console's language (texts.py), or itself */
void text_language(void);		/* the titles of the language there is now */
void put_panel(uint32_t x, uint32_t y, uint32_t width, uint32_t height);
void put_title(uint32_t x, uint32_t y, uint32_t which);	/* art.py's TITLES, two rows high */
/* Two rows of cells of a title's letters that isn't one of the titles, in white or, with `colours` 1, amber. They go over the
 * titles' cells, from the one `at` on: for a scene that has none (rain.c). */
void put_large(uint32_t x, uint32_t y, uint32_t colours, const uint8_t *dots, uint32_t width, uint32_t at);
void put_glow(uint32_t frame);		/* what is lit breathes: once a frame */
/* A large controller over the background, `which` in pads.py's KINDS's order, or none with -1; its buttons that are down, a bit
 * each in pads.py's BUTTONS's order; and one of its parts that move, each way from -128 to 127 (one that turns: x). */
#define PICTURE_PARTS	4
void picture_put(int which);
void picture_light(uint32_t buttons);
void picture_move(uint32_t part, int32_t x, int32_t y);
void scene_floor(const uint16_t colours[16], const uint8_t *dots);	/* scene_start's, but the picture is the sky and under it a floor of
				 * 320 by 224 dots of 4 bits, */
void scene_look(uint32_t down);		/* and how far down it we look, 0 to 224 */
/* A panel over that back colour, to write on (letters.c), and a dot of it. The inks: the first of each one's three colours. */
enum board_ink { INK_NONE = 0, INK_TITLE = 2, INK_TEXT = 5, INK_DIM = 8 };
void scene_board(uint16_t back, uint32_t x, uint32_t y, uint32_t width, uint32_t height);
void board_dot(uint32_t x, uint32_t y, uint32_t colour);
void scene_dim(int dim);		/* the background darker, for what is over it */
void put_bytes(uint32_t x, uint32_t y, enum text_style style, const uint8_t *s, uint32_t n);
void put_hex(uint32_t x, uint32_t y, enum text_style style, uint32_t value, uint32_t digits);
void put_dec(uint32_t x, uint32_t y, enum text_style style, uint32_t value, uint32_t digits, char fill);
void put_time(uint32_t x, uint32_t y, enum text_style style, uint32_t frames);	/* minutes, seconds and frames of 1/75 */
void put_bar(uint32_t x, uint32_t y, enum text_style style, uint32_t value, uint32_t cells);	/* value of 256 */

/* ---- letters.c -------------------------------------------------------------------------------------------------- */

enum letters_size { LETTERS_SMALL, LETTERS_LARGE };
/* In dots, on scene_board's. With INK_NONE nothing is drawn: to know where it would end. */
uint32_t letters_put(enum letters_size size, uint32_t x, uint32_t y, uint32_t ink, const char *s, uint32_t n);	/* the x behind it */
uint32_t letters_lines(enum letters_size size, uint32_t x, uint32_t y, uint32_t width, uint32_t ink, const char *s);	/* in lines that end
				 * between words: the y behind it */

/* ---- cubes.c ---------------------------------------------------------------------------------------------------- */

extern const uint8_t art[];		/* art.py's art.bin */

#define CUBES		6		/* art.py's OPTIONS */
enum { TITLE_START, TITLE_DISC, TITLE_CONTROLLERS, TITLE_SAVES, TITLE_MUSIC, TITLE_SETTINGS };
#define FALL_FRAMES	200		/* fall.py's: from the first one falling to all in the menu's row */
#define TOSS_FRAMES	176		/* a toss's, from the row and back to it; two, behind the fall */
#define CUBES_MOST	24		/* rain.c's: with a disc in, four of each option */
#define LETTERS		13		/* rain.py's */
#define FACE_SIZE	64
#define FACE_BYTES	(FACE_SIZE * FACE_SIZE / 2)

/* art.bin's parts behind the background, one after the other. */
#define ART_FACES	(art + 128 * 2 + 320 * 224)
#define ART_SINE	((const int16_t *)(ART_FACES + CUBES * FACE_BYTES))
#define ART_FALL	(ART_SINE + 256)
/* The titles of each language: their widths in cells and where their cells begin in those behind them all. */
struct titles { uint16_t width[CUBES], from, nothing; };
#define ART_TITLES	((const struct titles *)(ART_FALL + (FALL_FRAMES + 2 * TOSS_FRAMES) * CUBES * 7))

/* A cube, its side 4096: where its middle is (x to the right, y up from the water, z away) and its three sides' directions,
 * 1 being 16384, a column each. `glow` 0 to 256: from the grey they all have to its own colour. */
struct cube
{
	int32_t x, y, z;
	int32_t side[3][3];
	int32_t glow;
	uint32_t letter;	/* 0, or 1 + the one of rain.py's that its upper face shows */
};

int32_t sine(uint32_t turn);			/* 256 a turn; 1 is 16384 */
int32_t sine_fine(uint32_t turn);		/* 65536 a turn */
void cubes_start(void);				/* over scene_start's picture */
void cubes_hide(void);				/* no cube, and the water still */
void cube_fall(struct cube *cube, uint32_t i, uint32_t frame);		/* where cube i is in that frame of the fall */
void cube_turn(struct cube *cube, uint32_t yaw, uint32_t pitch);
/* `count` of them, for the next cubes_show, with what the water gives back; or, with `shadows`, over a floor: each one's four corners
 * as the cubes' places are, or none where the first one's distance is 0. */
void cubes_draw(const struct cube *cubes, uint32_t count, const int32_t (*shadows)[4][3]);
void letters_start(const uint8_t *faces);	/* the letters' faces, where the VDP1 has them */
#define EYE		4915		/* the eye's height over the water, 1.2: a cube at the height of the eye has this y */
/* A flat picture of 128 by 128 dots, its colours a table of 16 for each side of it, turned as `disc` says (its half sides are
 * its first two directions, `size` for 4096) and `spin` in its own plane, 65536 a turn; and what the water gives back. */
void disc_start(const uint8_t *dots, const uint16_t front[16], const uint16_t back[16], const uint16_t mirror[16]);
void disc_draw(const struct cube *disc, uint32_t spin, int32_t size);	/* for the next cubes_show */
void cubes_show(uint32_t frame);		/* in V-blank: what was drawn on the screen, and the water's waves */
void scene_light(int32_t light);		/* the whole picture lighter or darker, -255 to 255; 0: as it is */

/* ---- cdblock.c -------------------------------------------------------------------------------------------------- */

#define SECTOR_BYTES	2048
#define FAD_FIRST	150		/* sector 0 of the data track */
#define TOC_LONGS	102

enum drive { DRIVE_WAIT, DRIVE_READY, DRIVE_EMPTY };
/* The drive now: reading what is in it, ready for cd_start, or open or with nothing; and in `where`, if it isn't 0, its status
 * (CD_AT_*) above the frame address it is at. */
enum drive cd_drive(uint32_t *where);
#define CD_AT_PAUSE	1
#define CD_AT_PLAY	3
void cd_start(void);
void cd_toc(uint32_t *toc);
void cd_read(uint32_t fad, uint32_t *to, uint32_t sectors);
void cd_play(uint32_t fad, uint32_t frames);	/* the disc's sound */
void cd_pause(void);
void cd_finish(void);			/* the buffer emptied, and nothing raised left for the program */
uint32_t disc_long(const uint8_t *at);	/* a volume's or a folder's number, from its big-endian half */

/* ---- boot.c ----------------------------------------------------------------------------------------------------- */

#define IP_SECTORS	16
#define IP_SIZE		0xE0		/* the header's IP size (ip.sx) */
#define IP_FIRST_READ	0xF0		/* the header's 1st read address (ip.sx) */
#define VOLUME_ROOT	156		/* the root's record in the volume descriptor (ECMA-119 8.4.18) */
#define RECORD_EXTENT	6		/* a directory record's first sector and bytes, big-endian (9.1) */
#define RECORD_SIZE	14
#define RECORD_FLAGS	25
#define RECORD_NAME	32
#define RECORD_FOLDER	0x02

int cart_there(void);			/* the cartridge has a program of its own */
const char *fail_line(uint32_t why);
void fail(uint32_t why) __attribute__((noreturn, used));

/* ---- services.c ------------------------------------------------------------------------------------------------- */

/* Every source masked, and what a program reads in the mask's copy at its start on the console's BIOS. */
#define SCU_IMS_ALL	0xFFFFFFFFu
void work_ram_services(void);

/* ---- start.S ---------------------------------------------------------------------------------------------------- */

extern void __attribute__((noreturn)) restart(uint32_t with_menu);	/* boot() again, on a stack of its own */

/* ---- menu.c ----------------------------------------------------------------------------------------------------- */

int menu_asked(void);		/* START is down on any controller */
/* What a screen of the menu's is made with. A frame: what was put is shown and the controllers are read; the buttons that went
 * down in it, a direction held again and again. */
uint16_t screen_frame(void);
void screen_title(uint32_t which);	/* its start: the cubes' name for it, and the strip at HINT_AT for what its buttons do */
int start_held(uint16_t button);	/* that one is down, in the last frame */
int only_music(void);		/* the disc that drive_now found has nothing but its tracks */
uint32_t screen_count(void);		/* the frames shown since the menu came up */
int disc_try(void (*read)(void));	/* 0 if a failure stopped it */
/* The drive, with the disc's track list read when it comes to be ready: DRIVE_EMPTY too for one without a track. */
enum drive drive_now(uint32_t *where);
const uint32_t *disc_toc(void);		/* cd_toc's, once drive_now said DRIVE_READY */
#define HINT_AT		25
/* The start: the cubes fall, and the disc starts once the drive has it, unless START was pressed or there is none. Then, or with
 * `stay`, they are the menu; with MENU_MUSIC it opens on the music. It comes back with what is to be started. */
#define MENU_MUSIC	2
enum go { GO_MENU, GO_MUSIC, GO_DISC, GO_CART };
/* 1 in the ROM for automated tests (build.py): the disc starts with no animation and no menu, whatever SETTINGS says, and a
 * failure is the back screen's colour alone, with its words on the serial port. */
#ifndef HEADLESS
#define HEADLESS	0
#endif
enum go menu(uint32_t stay);

/* ---- rain.c ----------------------------------------------------------------------------------------------------- */

/* The start with a disc in: cubes fall past us until the drive has it, and then we look down and they are on the floor, and say
 * CHEVIMAN PORTS. GO_MENU if START was pressed or there was no disc after all, and `asked` says which. */
enum go rain(int *asked);

/* ---- disc.c and controllers.c ----------------------------------------------------------------------------------- */

void disc_screen(void);
void controllers_screen(void);

/* ---- music.c ---------------------------------------------------------------------------------------------------- */

extern const uint8_t cd_dots[];		/* cd.py's cd.bin */
void music_screen(void);

/* ---- saves.c ---------------------------------------------------------------------------------------------------- */

void saves_screen(void);

/* ---- settings.c ------------------------------------------------------------------------------------------------- */

#define LANGUAGES	6		/* in the console's order: English, German, French, Spanish, Italian, Japanese */
enum start_way { START_CART_FIRST, START_DISC, START_MENU, START_WAYS };
#define YEAR_FIRST	1994
#define YEAR_LAST	2093
#define YEAR_START	2027
struct state { uint32_t language, start; };	/* what the battery keeps, as settings_load found it */
void settings_load(void);
void settings_screen(void);

#endif
