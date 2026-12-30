/*
 * Name:        boot.c
 * Description: The start: it sets both SH-2s up, shows the menu, reads the IP.BIN and the root's first file off the disc and
 *              starts the IP.BIN's program, which starts the file. The services a program calls are in services.c, the
 *              drive in cdblock.c and the backup library in backup.c. What is missing is in docs/plan.md.
 * Version:     0.7.0
 * Created:     26-12-2026 (saturn-chevoz's firmware/bootrom, cheviman/saturn-chevoz#335)
 * Modified:    30-12-2026 (0.7.0: the failures' screen says what to do; 0.6.0: the services and the CD block in files of their own;
 *              0.5.0: the menu, with START held at power on or after a disc that doesn't start; the reason on the screen too;
 *              0.4.0: the state a program finds is the console's, or docs/first-state.md says why not;
 *              0.3.0: the start through the IP.BIN's program; the IP.BIN's size and the volume checked; ICR's VECMD set)
 * Author:      Sebastian Toyos
 *
 * Sources: the SH7604 hardware manual and the SH C ABI; the SCU (ST-097) and VDP2 (ST-058-R2) manuals; saturn-fullset's
 * docs/decisions.md for the state the console's BIOS leaves (measured by a program that reads it). No BIOS image was read.
 *
 * A failure is shown, never silent (bios.h's FAIL_*): the back screen's colour, a line on the SCI (--sci-out)
 * and BIOS_FAILED | number at 06000B00H.
 */

#include "sh2.h"

/* The A-bus's timing and refresh, and the size of the work RAM's chips (ST-097, ASR0, ASR1, AREF and RSEL): a
 * cartridge is read with what is left here. */
#define SCU_ASR0	REG32(0x25FE00B0)
#define SCU_ASR1	REG32(0x25FE00B4)
#define SCU_AREF	REG32(0x25FE00B8)
#define SCU_RSEL	REG32(0x25FE00C4)

#define IP_ADDRESS	0x06002000	/* where the console loads IP.BIN (saturn-fullset's ip.x) */
#define IP_BYTES	0x8000		/* its 16 sectors, the most the console takes (#440) */
/* Where the IP.BIN is entered: past the header and the security code, at the first area code. The area codes, 20H
 * bytes each, run through to the disc's own program behind them, which goes to the 1st read address. */
#define IP_PROGRAM	0x06002E00
#define VOLUME_ADDRESS	(IP_ADDRESS + IP_BYTES)	/* sector 16, read behind the IP.BIN */
#define ROOT_ADDRESS	(VOLUME_ADDRESS + SECTOR_BYTES)
#define LWRAM		0x00200000
#define HWRAM		0x06000000
#define RAM_BYTES	0x00100000
/* The lowest address the program may take in high work RAM: right behind the area codes, over the rest of IP.BIN. Daytona USA's
 * first file goes to 06003000H, and its IP.BIN has 8000H bytes, so the console loads over it before it goes in.
 * //? Whether it takes one lower still isn't known: here it would be over what is about to run. */
#define PROGRAM_LOWEST	0x06002F00
/* The A-bus's CS0 (SCU User's Manual, figure 1.3). A test puts it where an emulator's RAM cartridge can be written. */
#ifndef CART_AT
#define CART_AT		0x02000000
#endif

extern void __attribute__((noreturn)) enter(uint32_t pc, uint32_t stack, uint32_t sr, uint32_t vbr);
void boot(uint32_t with_menu) __attribute__((noreturn, used));
void service_missing(uint32_t slot) __attribute__((noreturn, used));

/* ---- the failure screen ---------------------------------------------------------------------------------------- */

static void sci_puts(const char *s)
{
	for(; *s; s++)
	{
		while(!(SSR & 0x80)) { }	/* TDRE */
		TDR = (uint8_t)*s;
		SSR &= (uint8_t)~0x80;
	}
}

const char *fail_line(uint32_t why)
{
	static const char * const lines[] =
	{
		"",
		"no disc, or the CD block does not answer",
		"the CD block rejected a command",
		"the disc has no IP.BIN header",
		"no first file in the disc's root directory",
		"the IP.BIN's 1st read address can't take the first file",
		"a CPU exception with no handler",
		"a BIOS service this ROM does not have",
		"the IP.BIN is longer than its 16 sectors",
		"sector 16 is not an ISO 9660 volume",
	};

	return why < sizeof lines / sizeof lines[0] ? lines[why] : "";
}

#define MADE_WRONG	"CLEAN IT AND TRY AGAIN. IF YOU BURNED IT, BURN IT AGAIN."

/* What happened and what to do, for who plays; fail_line's words, for who made the disc, go under them. */
static const struct
{
	const char *what, *then;
} told[] =
{
	{ "", "" },
	{ "THE DISC CAN'T BE READ", "SEE THAT IT IS IN WITH ITS LABEL UP, AND THE LID CLOSED. IF IT IS DIRTY, CLEAN IT." },
	{ "THE DRIVE STOPPED READING THE DISC", "TURN THE CONSOLE OFF AND ON. IF IT HAPPENS AGAIN, THE DISC IS INCOMPLETE OR DAMAGED." },
	{ "THIS IS NOT A SATURN DISC", "PUT A SATURN GAME IN. IF YOU BURNED THIS ONE, IT CAME OUT WRONG: BURN IT AGAIN." },
	{ "THERE IS NO GAME TO START ON THE DISC", MADE_WRONG },
	{ "THE GAME DOESN'T FIT WHERE THE DISC SAYS IT GOES", MADE_WRONG },
	{ "THE GAME STOPPED WITH AN ERROR", "TURN THE CONSOLE OFF AND ON. IF IT HAPPENS AGAIN, SEND US A PHOTO OF THIS SCREEN:" },
	{ "THE GAME ASKED FOR SOMETHING THIS BIOS DOESN'T HAVE YET", "SEND US A PHOTO OF THIS SCREEN AND THE GAME'S NAME:" },
	{ "THE START OF THE DISC IS DAMAGED", MADE_WRONG },
	{ "THE DISC'S FILES CAN'T BE FOUND", MADE_WRONG },
};

static const uint16_t fail_colours[] = { 0, 0x801F, 0xFC1F, 0x83FF, 0xFFE0, 0xFFFF, 0xFC00, 0x83E0, 0x81FF, 0xC210 };	/* red, magenta, yellow, cyan, white, blue, green, orange, grey */

/* In dots. */
#define FAIL_WIDTH	272
#define FAIL_EDGE	12
#define FAIL_LINES	224
#define FAIL_LINE	14		/* letters.py's line() of each size */
#define FAIL_LARGE_LINE	22

/* What the screen says, from that place on: the row behind it. The number is the same in every language, for a report from who
 * writes another. */
static uint32_t fail_write(uint32_t why, int with_menu, uint32_t x, uint32_t y, int drawn)
{
	const uint32_t title = drawn ? INK_TITLE : INK_NONE, ink = drawn ? INK_TEXT : INK_NONE, dim = drawn ? INK_DIM : INK_NONE;
	char number[9];

	y = letters_lines(LETTERS_LARGE, x, y, FAIL_WIDTH, title, text_of(told[why].what)) + 6;
	y = letters_lines(LETTERS_SMALL, x, y, FAIL_WIDTH, ink, text_of(told[why].then));
	if(!with_menu) y = letters_lines(LETTERS_SMALL, x, y, FAIL_WIDTH, title, "GITHUB.COM/CHEVIMAN/SATURN-BIOS");
	y += 9;
	number[0] = (char)('0' + why);
	number[1] = 0;
	letters_put(LETTERS_SMALL, letters_put(LETTERS_SMALL, x, y, dim, BIOS_SIGNATURE " - ", ~0u), y, dim, number, ~0u);
	y = letters_lines(LETTERS_SMALL, x, y + FAIL_LINE, FAIL_WIDTH, dim, text_of(fail_line(why)));
	if(why == FAIL_SERVICE)
	{
		for(uint32_t i = 0; i < 8; i++) number[i] = "0123456789ABCDEF"[REG32(FAIL_DETAIL) >> (28 - i * 4) & 15];
		number[8] = 0;
		y = letters_lines(LETTERS_SMALL, x, y, FAIL_WIDTH, dim, number);
	}
	if(with_menu)
	{
		/* The button in the titles' amber and what it does in white, as at the start (rain.c). */
		const char *s = text_of("START: MENU");
		uint32_t n = 0;
		while(s[n] && s[n] != ':') n++;
		y += 9;
		letters_put(LETTERS_LARGE, letters_put(LETTERS_LARGE, x, y, title, s, n), y, ink, s[n] ? s + n + 1 : "", ~0u);
		y += FAIL_LARGE_LINE;
	}
	return y;
}

/* A panel as high as what it says, over the back screen's colour, which tells the reason from afar. */
static void fail_show(uint32_t why, int with_menu)
{
	/* A program may have changed the clock, and the display's width goes with it (ST-169-R1 p.13). */
	const uint32_t wide = REG32(SVC_CLOCK_MODE) & 1;
	const uint32_t high = fail_write(why, with_menu, 0, 0, 0) + 26, x = ((wide ? 352 : 320) - FAIL_WIDTH) / 2, y = (FAIL_LINES - high) / 2;

	if(HEADLESS)
	{
		picture_start();
		REG16(VDP2_VRAM) = fail_colours[why];
		TVMD = (uint16_t)(TVMD_DISP | wide);
		return;
	}
	scene_board(fail_colours[why], x - FAIL_EDGE, y, FAIL_WIDTH + 2 * FAIL_EDGE, high);
	fail_write(why, with_menu, x, y + 12, 1);
	TVMD = (uint16_t)(TVMD_DISP | wide);
}

void fail(uint32_t why)
{
	/* The program hasn't started: this is the ROM's own reading of a disc. */
	const int of_disc = why != FAIL_EXCEPTION && why != FAIL_SERVICE;

	sr_set(SR_MASKED);
	if(of_disc && REG32(RECOVER) == RECOVER_ON)	/* the menu's screen says it */
	{
		REG32(RECOVER) = why;
		__builtin_longjmp((void **)RECOVER_TO, 1);
	}
	REG32(FAIL_WORD) = BIOS_FAILED | why;
	settings_load();
	fail_show(why, of_disc);
	/* The SCI as a sender: asynchronous, 8N1, P-phi/4 (SH7604 hardware manual, section 13). */
	SCR = 0;
	SMR = 0;
	BRR = 1;
	SCR = 0x20;
	sci_puts("saturn-bios: ");
	sci_puts(fail_line(why));
	if(why == FAIL_SERVICE)
	{
		char digit[2];
		digit[1] = 0;
		sci_puts(": ");
		for(uint32_t i = 0; i < 8; i++)
		{
			digit[0] = "0123456789ABCDEF"[REG32(FAIL_DETAIL) >> (28 - i * 4) & 15];
			sci_puts(digit);
		}
	}
	sci_puts("\n");
	while(HEADLESS || !of_disc || !menu_asked()) { }
	restart(1);
}

/* start.S's service_stubs come here: a program called a service that isn't here. */
void service_missing(uint32_t slot)
{
	REG32(FAIL_DETAIL) = SERVICES + slot * 4;
	fail(FAIL_SERVICE);
}

/* ---- the start of both SH-2s ----------------------------------------------------------------------------------- */

/* The bus and the on-chip registers as the console's BIOS leaves them, on each SH-2 (docs/first-state.md). */
static void cpu_state(int slave)
{
	if(!slave)
	{
		BCR1 = BSC_KEY | 0x03F1;
		BCR2 = BSC_KEY | 0x00FC;
		WCR = BSC_KEY | 0x5555;
		MCR = BSC_KEY | 0x0078;
		RTCOR = BSC_KEY | 0x0036;
		RTCSR = BSC_KEY | 0x0008;	/* phi/4; CMF sets as it runs */
		/* The vector comes from outside, from the SCU (SH7604 hardware manual, ICR's VECMD). At 0, its value after
		 * a reset, the SH-2 takes the auto-vector of the level instead: V-blank-in's level 15 went to 47H, the
		 * SMPC's stub, which let it in again until the stack was over the tables (seen in Mednafen).
		 * The console's BIOS leaves it so on the master, and at 0 on the slave. */
		ICR = ICR_VECMD;
		DVCR = DVCR_OVFIE;	/* a division's overflow interrupts, at IPRA's level 0: masked until a program gives it one */
	}
	else
	{
		BCR1 = BSC_KEY | 0x03F1;
		BCR2 = BSC_KEY | 0x00FC;
		WCR = BSC_KEY | 0x5555;
		MCR = BSC_KEY | 0x0070;
	}
	VCRA = 0x6061;
	VCRB = 0x6263;
	VCRC = 0x6465;
	VCRD = 0x6600;
	VCRWDT = 0x6869;
	VCRDIV = 0x6E;
	VCRDMA0 = 0x6D;
	VCRDMA1 = 0x6C;
	IPRA = 0x0000;
	IPRB = 0x0F00;
	TIER = TIER_ICIE;	/* the other SH-2's call, by the input capture */
	CCR = 0x10;		/* purge */
	CCR = 0x01;		/* the cache on */
}

/* ---- the disc's program ----------------------------------------------------------------------------------------- */

/* What the console's BIOS refuses a disc for (saturn-fullset's docs/decisions.md, #440, measured by changing one thing
 * of a disc at a time), as far as it can be told with no byte of Sega's: the hardware ID, the IP.BIN's size and the
 * volume. The security code and the area codes, which it compares with its own, are not looked at.
 * //? The area symbols (IP.BIN 40H) aren't either: whether this ROM keeps the regions apart is not decided. */
static void disc_check(void)
{
	static const char id[16] = "SEGA SEGASATURN ";
	static const char volume[5] = "CD001";
	const uint8_t *ip = (const uint8_t *)IP_ADDRESS;

	for(uint32_t i = 0; i < sizeof id; i++)
		if(ip[i] != (uint8_t)id[i]) fail(FAIL_NO_IP);
	if(REG32(IP_ADDRESS + IP_SIZE) > IP_BYTES) fail(FAIL_IP_SIZE);
	for(uint32_t i = 0; i < sizeof volume; i++)
		if(REG8(VOLUME_ADDRESS + 1 + i) != (uint8_t)volume[i]) fail(FAIL_NO_VOLUME);
}

/* The root directory's first file: its frame address and its bytes, from the disc's sectors (ECMA-119 8.4.18 and 9.1).
 * The CD block's own file commands aren't used: the console leaves no directory held in it (docs/first-state.md).
 * The console takes the first entry whatever it is, and doesn't start a disc with a folder there: this ROM goes on to
 * the first that isn't one. Only the directory's first sector is looked at. */
static uint32_t first_file(uint32_t *bytes)
{
	const uint8_t *root = (const uint8_t *)VOLUME_ADDRESS + VOLUME_ROOT;
	const uint8_t *entry = (const uint8_t *)ROOT_ADDRESS;

	cd_read(disc_long(root + RECORD_EXTENT) + FAD_FIRST, (uint32_t *)ROOT_ADDRESS, 1);
	for(uint32_t at = 0, n = 0; at + 33 < SECTOR_BYTES && entry[at]; at += entry[at], n++)
	{
		if(n < 2 || (entry[at + RECORD_FLAGS] & RECORD_FOLDER)) continue;		/* itself, its parent, a folder */
		*bytes = disc_long(entry + at + RECORD_SIZE);
		return disc_long(entry + at + RECORD_EXTENT) + FAD_FIRST;
	}
	fail(FAIL_NO_FILE);
}

/* A cartridge with a program has an IP.BIN's header, the security code and the area codes at its start, and its code behind them,
 * which runs where it is: so the SAROO's firmware is laid out (tpunix/SAROO, Firm_Saturn's sysid.S, crt0.S and ldscript). It is
 * entered as a disc's IP.BIN is, at the area codes. The security code isn't looked at, as a disc's isn't.
 * //? Whether the console reads it into work RAM first, and with what registers it goes there, is in no source here. */
int cart_there(void)
{
	static const char id[16] = "SEGA SEGASATURN ";

	for(uint32_t i = 0; i < sizeof id; i++) if(REG8((CART_AT | 0x20000000) + i) != (uint8_t)id[i]) return 0;
	return 1;
}

static void program_load(void)
{
	uint32_t bytes;

	cd_start();
	cd_read(FAD_FIRST, (uint32_t *)IP_ADDRESS, IP_SECTORS + 1);
	disc_check();
	const uint32_t to = *(const uint32_t *)(IP_ADDRESS + IP_FIRST_READ);
	const uint32_t file = first_file(&bytes);
	const uint32_t sectors = (bytes + SECTOR_BYTES - 1) / SECTOR_BYTES;
	if(!bytes) fail(FAIL_NO_FILE);
	//? The header's 1st read size (F4H) is not looked at: the whole file is loaded.
	const int high = to >= PROGRAM_LOWEST && to < HWRAM + RAM_BYTES && sectors * SECTOR_BYTES <= HWRAM + RAM_BYTES - to;
	const int low = to >= LWRAM && to < LWRAM + RAM_BYTES && sectors * SECTOR_BYTES <= LWRAM + RAM_BYTES - to;
	if((to & 3) || !(high || low)) fail(FAIL_ADDRESS);
	cd_read(file, (uint32_t *)to, sectors);
	cd_finish();
}

/* The start of a disc, or the menu first: with START down at power on, and from a failure's screen. */
void boot(uint32_t with_menu)
{
	REG32(RECOVER) = 0;
	picture_start();
	work_ram_services();
	settings_load();
	uint32_t from = IP_PROGRAM;
	if(menu(with_menu) == GO_CART) from = CART_AT + (IP_PROGRAM - IP_ADDRESS);
	else program_load();
	TCR = 0;
	FRC_H = 0;
	FRC_L = 0;
	(void)FTCSR;
	FTCSR = 0;
	CCR = 0x11;	/* purge, on: the program was written as data */
	/* SR at 0, every interrupt open, with the SCU's sources all masked: the console's too. */
	//? The header's stacks (E8H, ECH) are not looked at: the console starts a disc with either at 0 (#440).
	enter(from, MASTER_STACK, 0, MASTER_VECTORS);
}

/* The turns the slave waits in reset_c, for it to be in the program when the console's is. //? Measured in one emulator. */
#define SLAVE_WAIT	355

void __attribute__((noreturn)) reset_c(void)
{
	const int slave = (BCR1 & BCR1_SLAVE) != 0;

	cpu_state(slave);
	if(slave)
	{
		/* cpu_intc_ihr_set(CPU_INTC_INTERRUPT_SLAVE_ENTRY, ...) says where the slave starts (cpu_dual.c). */
		const uint32_t entry = REG32(MASTER_VECTORS + 0x94 * 4);
		while(!entry) __asm__ volatile ("sleep");
		/* The console's BIOS has the slave in the program 2,808 cycles after SSHON, and this ROM had it there at 968
		 * (docs/first-state.md). A call sent to it before that waits in ICF and is taken at its entry; the library's own
		 * start clears it, so one that comes after is lost: a port's, some 1,100 to 1,400 after SSHON, was, and the
		 * game waited for good for what its slave does. */
		for(uint32_t turns = SLAVE_WAIT; turns; turns--) __asm__ volatile ("nop");
		enter(entry, SLAVE_STACK, 0, SLAVE_VECTORS);	/* SR as the console's (docs/first-state.md) */
	}
	REG32(SCU_IMS) = SCU_IMS_ALL;
	SCU_IST = 0;
	SCU_ASR0 = 0x1FF01FF0;
	SCU_ASR1 = 0x1FF01FF0;
	SCU_AREF = 0x1F;
	SCU_RSEL = 1;
	boot(0);
}
