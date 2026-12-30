/*
 * Name:        state_program.c
 * Description: The program of state.py's disc: what a ROM leaves for the first program, one "name value" line on the SCI
 *              for each thing. It runs on this ROM and on the console's BIOS alike, so it uses only what both have: the
 *              hardware, and the services' addresses in bios.h.
 *
 *              THE CLEAN ROOM (docs/cleanroom.md): the console's BIOS leaves code of its own in work RAM. No byte of
 *              it is said here. Of a pointer, only where it points (ROM, work RAM) is said; of a memory, how many of its
 *              longs aren't 0.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 */

#include <stdint.h>

#include "bios.h"

#define REG8(a)		(*(volatile uint8_t *)(a))
#define REG16(a)	(*(volatile uint16_t *)(a))
#define REG32(a)	(*(volatile uint32_t *)(a))

/* Past the cache: the registers ip_state.S and slave_entry keep, and the slave's readings. */
#define MASTER_KEPT	0x260F0100
#define SLAVE_KEPT	0x260F0200
#define SLAVE_DONE	REG32(0x260F0300)
#define KEPT		22

struct reg { const char *name; uint32_t at; uint32_t size; };

/* The SH7604's on-chip registers (hardware manual, appendix A). Not read: DVSR to DVDNTL (a division) and RDR. */
static const struct reg onchip[] =
{
	{ "SMR", 0xFFFFFE00, 1 }, { "BRR", 0xFFFFFE01, 1 }, { "SCR", 0xFFFFFE02, 1 }, { "SSR", 0xFFFFFE04, 1 },
	{ "TIER", 0xFFFFFE10, 1 }, { "FTCSR", 0xFFFFFE11, 1 }, { "FRC", 0xFFFFFE12, 2 }, { "OCR", 0xFFFFFE14, 2 },
	{ "TCR", 0xFFFFFE16, 1 }, { "TOCR", 0xFFFFFE17, 1 }, { "IPRB", 0xFFFFFE60, 2 }, { "VCRA", 0xFFFFFE62, 2 },
	{ "VCRB", 0xFFFFFE64, 2 }, { "VCRC", 0xFFFFFE66, 2 }, { "VCRD", 0xFFFFFE68, 2 }, { "DRCR0", 0xFFFFFE71, 1 },
	{ "DRCR1", 0xFFFFFE72, 1 }, { "WTCSR", 0xFFFFFE80, 1 }, { "WTCNT", 0xFFFFFE81, 1 }, { "RSTCSR", 0xFFFFFE83, 1 },
	{ "SBYCR", 0xFFFFFE91, 1 }, { "CCR", 0xFFFFFE92, 1 }, { "ICR", 0xFFFFFEE0, 2 }, { "IPRA", 0xFFFFFEE2, 2 },
	{ "VCRWDT", 0xFFFFFEE4, 2 }, { "DVCR", 0xFFFFFF08, 4 }, { "VCRDIV", 0xFFFFFF0C, 4 },
	{ "BBRA", 0xFFFFFF48, 2 }, { "BBRB", 0xFFFFFF68, 2 }, { "BRCR", 0xFFFFFF78, 2 },
	{ "SAR0", 0xFFFFFF80, 4 }, { "DAR0", 0xFFFFFF84, 4 }, { "TCR0", 0xFFFFFF88, 4 }, { "CHCR0", 0xFFFFFF8C, 4 },
	{ "SAR1", 0xFFFFFF90, 4 }, { "DAR1", 0xFFFFFF94, 4 }, { "TCR1", 0xFFFFFF98, 4 }, { "CHCR1", 0xFFFFFF9C, 4 },
	{ "VCRDMA0", 0xFFFFFFA0, 4 }, { "VCRDMA1", 0xFFFFFFA8, 4 }, { "DMAOR", 0xFFFFFFB0, 4 },
	{ "BCR1", 0xFFFFFFE0, 4 }, { "BCR2", 0xFFFFFFE4, 4 }, { "WCR", 0xFFFFFFE8, 4 }, { "MCR", 0xFFFFFFEC, 4 },
	{ "RTCSR", 0xFFFFFFF0, 4 }, { "RTCNT", 0xFFFFFFF4, 4 }, { "RTCOR", 0xFFFFFFF8, 4 },
};
#define ONCHIP		(sizeof onchip / sizeof onchip[0])
#define SLAVE_REGS	0x260F0400

/* The chips' registers that can be read (ST-097, ST-169-R1, ST-013-R3, ST-058-R2; spec/cdblock/interface.md). */
static const struct reg chips[] =
{
	{ "scu.DSTA", 0x25FE007C, 4 }, { "scu.IST", 0x25FE00A4, 4 }, { "scu.ASR0", 0x25FE00B0, 4 },
	{ "scu.ASR1", 0x25FE00B4, 4 }, { "scu.AREF", 0x25FE00B8, 4 }, { "scu.RSEL", 0x25FE00C4, 4 },
	{ "smpc.SR", 0x20100061, 1 }, { "smpc.SF", 0x20100063, 1 }, { "smpc.OREG31", 0x2010005F, 1 },
	{ "vdp1.EDSR", 0x25D00010, 2 }, { "vdp1.LOPR", 0x25D00012, 2 }, { "vdp1.COPR", 0x25D00014, 2 },
	{ "vdp1.MODR", 0x25D00016, 2 }, { "vdp2.TVMD", 0x25F80000, 2 }, { "vdp2.EXTEN", 0x25F80002, 2 },
	{ "vdp2.VRSIZE", 0x25F80006, 2 }, { "cd.HIRQ", 0x25890008, 2 }, { "cd.HIRQMASK", 0x2589000C, 2 },
};
#define CHIPS		(sizeof chips / sizeof chips[0])

/* The CD block's own state, asked with commands that change nothing. */
static const struct { const char *name; uint16_t c1, c2, c3, c4; } questions[] =
{
	{ "cd.status", 0x0000, 0, 0, 0 }, { "cd.connection", 0x3100, 0, 0, 0 }, { "cd.filter0mode", 0x4500, 0, 0, 0 },
	{ "cd.filter0to", 0x4700, 0, 0, 0 }, { "cd.buffer", 0x5000, 0, 0, 0 }, { "cd.sectors0", 0x5100, 0, 0, 0 },
	{ "cd.scope", 0x7200, 0, 0, 0 }, { "cd.auth", 0xE100, 0, 0, 0 },
};
#define QUESTIONS	(sizeof questions / sizeof questions[0])

static uint32_t first[ONCHIP], again[ONCHIP], chip_first[CHIPS], chip_again[CHIPS];

static uint32_t reg_read(const struct reg *r)
{
	return r->size == 1 ? REG8(r->at) : r->size == 2 ? REG16(r->at) : REG32(r->at);
}

static void delay(uint32_t turns)
{
	while(turns--) __asm__ volatile ("nop");
}

static void put(char c)
{
	while(!(REG8(0xFFFFFE04) & 0x80)) { }
	REG8(0xFFFFFE03) = (uint8_t)c;
	REG8(0xFFFFFE04) &= (uint8_t)~0x80;
}

static void say(const char *s)
{
	while(*s) put(*s++);
}

static void hex(uint32_t v, uint32_t bytes)
{
	for(uint32_t i = bytes * 2; i--; ) put("0123456789ABCDEF"[v >> (i * 4) & 15]);
}

static void decimal2(uint32_t v)
{
	put((char)('0' + v / 10 % 10));
	put((char)('0' + v % 10));
}

static void line(const char *group, const char *name, uint32_t v, uint32_t bytes)
{
	say(group);
	say(name);
	put(' ');
	hex(v, bytes);
	put('\n');
}

/* A register read twice: one that moves by itself says "moves". */
static void line_twice(const char *group, const struct reg *r, uint32_t a, uint32_t b)
{
	if(a == b) line(group, r->name, a, r->size);
	else
	{
		say(group);
		say(r->name);
		say(" moves\n");
	}
}

static void kept_lines(const char *group, uint32_t at, uint32_t pushed)
{
	static const char * const names[] = { "SR", "GBR", "VBR", "MACH", "MACL", "PR" };

	for(uint32_t i = 0; i < 16; i++)
	{
		say(group);
		put('R');
		decimal2(i);
		put(' ');
		hex(REG32(at + i * 4) + (i == 15 ? pushed : 0), 4);
		put('\n');
	}
	for(uint32_t i = 0; i < 6; i++) line(group, names[i], REG32(at + 64 + i * 4), 4);
}

/* Where a long points, never what it is: 0, R (ROM), W (work RAM), or # for any other. */
static char kind(uint32_t v)
{
	if(!v) return '0';
	if(v >= 0x100 && v < 0x80000) return 'R';
	if((v & 0xDFF00000) == 0x06000000) return 'W';
	return '#';
}

static void kinds(const char *name, uint32_t at, uint32_t longs)
{
	for(uint32_t i = 0; i < longs; i++)
	{
		if(!(i & 15))
		{
			say(name);
			hex(i, 1);
			put(' ');
		}
		put(kind(REG32(at + i * 4)));
		if((i & 15) == 15) put('\n');
	}
}

static uint32_t not_zero(uint32_t at, uint32_t bytes)
{
	uint32_t n = 0;

	for(uint32_t i = 0; i < bytes; i += 4) n += REG32(at + i) != 0;
	return n;
}

static void cd_question(uint32_t i)
{
	uint16_t r[4];

	say(questions[i].name);
	for(uint32_t tries = 0; tries < 20; tries++)
	{
		REG16(0x25890008) = (uint16_t)~1;
		REG16(0x25890018) = questions[i].c1;
		REG16(0x2589001C) = questions[i].c2;
		REG16(0x25890020) = questions[i].c3;
		REG16(0x25890024) = questions[i].c4;
		for(uint32_t turns = 0; turns < 1000000 && !(REG16(0x25890008) & 1); turns++) { }
		for(uint32_t k = 0; k < 4; k++) r[k] = REG16(0x25890018 + k * 4);
		if((r[0] >> 8) == 0xFF || !(r[0] & 0x8000)) break;
		delay(100000);
	}
	for(uint32_t k = 0; k < 4; k++)
	{
		put(' ');
		hex(r[k], 2);
	}
	put('\n');
}

static int smpc(uint32_t command)
{
	uint32_t turns = 0;

	while((REG8(0x20100063) & 1) && ++turns < 5000000) { }
	REG8(0x20100063) = 1;
	REG8(0x2010001F) = (uint8_t)command;
	for(turns = 0; (REG8(0x20100063) & 1) && turns < 5000000; turns++) { }
	return !(REG8(0x20100063) & 1);
}

void slave_entry(void);
__asm__(
	"	.text\n"
	"	.align 2\n"
	"_slave_entry:\n"
	"	mov.l	r0, @-r15\n"
	"	mov.l	1f, r0\n"
	"	.irp	n, 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15\n"
	"	mov.l	r\\n, @(4*\\n,r0)\n"
	"	.endr\n"
	"	mov.l	@r15+, r1\n"
	"	mov.l	r1, @r0\n"
	"	add	#64, r0\n"
	"	stc	sr, r1\n	mov.l	r1, @r0\n"
	"	stc	gbr, r1\n	mov.l	r1, @(4,r0)\n"
	"	stc	vbr, r1\n	mov.l	r1, @(8,r0)\n"
	"	sts	mach, r1\n	mov.l	r1, @(12,r0)\n"
	"	sts	macl, r1\n	mov.l	r1, @(16,r0)\n"
	"	sts	pr, r1\n	mov.l	r1, @(20,r0)\n"
	"	mov.l	2f, r0\n"
	"	jmp	@r0\n"
	"	nop\n"
	"	.align 2\n"
	"1:	.long	0x260F0200\n"
	"2:	.long	_slave_main\n");

void __attribute__((noreturn, used)) slave_main(void)
{
	for(uint32_t i = 0; i < ONCHIP; i++) REG32(SLAVE_REGS + i * 8) = reg_read(&onchip[i]);
	delay(300000);
	for(uint32_t i = 0; i < ONCHIP; i++) REG32(SLAVE_REGS + i * 8 + 4) = reg_read(&onchip[i]);
	SLAVE_DONE = 0x51A7E;
	for(;;) { }
}

static void memory(const char *name, uint32_t at, uint32_t bytes, uint32_t step)
{
	for(uint32_t i = 0; i < bytes; i += step)
	{
		say(name);
		hex(i, 3);
		put(' ');
		hex(not_zero(at + i, step), 4);
		put('\n');
	}
}

int main(void)
{
	/* Everything first: the lines below use the SCI. */
	for(uint32_t i = 0; i < ONCHIP; i++) first[i] = reg_read(&onchip[i]);
	for(uint32_t i = 0; i < CHIPS; i++) chip_first[i] = reg_read(&chips[i]);
	delay(300000);
	for(uint32_t i = 0; i < ONCHIP; i++) again[i] = reg_read(&onchip[i]);
	for(uint32_t i = 0; i < CHIPS; i++) chip_again[i] = reg_read(&chips[i]);

	REG8(0xFFFFFE02) = 0;
	REG8(0xFFFFFE00) = 0;
	REG8(0xFFFFFE01) = 1;
	REG8(0xFFFFFE02) = 0x20;
	say("STATE\n");
	kept_lines("master.", MASTER_KEPT, 4);
	for(uint32_t i = 0; i < ONCHIP; i++) line_twice("master.", &onchip[i], first[i], again[i]);
	for(uint32_t i = 0; i < CHIPS; i++) line_twice("", &chips[i], chip_first[i], chip_again[i]);

	kinds("vectors.master.", MASTER_VECTORS, 0x80);
	kinds("vectors.slave.", SLAVE_VECTORS, 0x80);
	kinds("services.", 0x06000200, 0x80);
	line("", "clock.mode", REG32(SVC_CLOCK_MODE), 4);
	line("", "scu.mask", REG32(SVC_SCU_MASK), 4);
	/* What a handler of each SCU source runs with: SR's level above, IMS's bits below. */
	for(uint32_t i = 0; i < 32; i++)
	{
		say("scu.priority.");
		decimal2(i);
		put(' ');
		hex(REG32(SCU_PRIORITIES + i * 4), 4);
		put('\n');
	}
	for(uint32_t i = 0; i < QUESTIONS; i++) cd_question(i);

	memory("memory.wram-h.", 0x26000000, 0x2000, 0x400);
	memory("memory.wram-h-high.", 0x26010000, 0xE0000, 0x20000);
	memory("memory.wram-l.", 0x20200000, 0x100000, 0x40000);
	memory("memory.vdp1.", 0x25C00000, 0x80000, 0x20000);
	memory("memory.vdp2.", 0x25E00000, 0x80000, 0x20000);
	memory("memory.cram.", 0x25F00000, 0x1000, 0x800);
	memory("memory.sound.", 0x25A00000, 0x80000, 0x10000);

	/* The slave, started as a program does (libjanus's cpu_dual.c). */
	SLAVE_DONE = 0;
	const int off = smpc(0x03);
	((void (*)(uint32_t, uint32_t))REG32(SVC_CPU_SET))(0x94, (uint32_t)slave_entry);
	const int on = smpc(0x02);
	for(uint32_t turns = 0; turns < 5000000 && !SLAVE_DONE; turns++) { }
	if(!off || !on || !SLAVE_DONE) say("slave no\n");
	else
	{
		kept_lines("slave.", SLAVE_KEPT, 4);
		for(uint32_t i = 0; i < ONCHIP; i++)
			line_twice("slave.", &onchip[i], REG32(SLAVE_REGS + i * 8), REG32(SLAVE_REGS + i * 8 + 4));
	}
	say("DONE\n");
	for(;;) { }
}
