/*
 * Name:        slave_program.c
 * Description: How long after SSHON the slave is in the program's own code, and until when a call sent to it (its input
 *              capture, a word to 21000000H) is kept for it (slave.py). The times are the master's timer's, in cycles.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 *
 * The slave's start is the one libjanus had until its #1089: it masks its interrupts, clears its timer's flags and opens
 * them again, so a call that comes in between is lost, and one from before is taken at once, with SR at 0.
 */

#include <stdint.h>

#include "bios.h"

#define REG8(a)		(*(volatile uint8_t *)(a))
#define REG16(a)	(*(volatile uint16_t *)(a))
#define REG32(a)	(*(volatile uint32_t *)(a))
#define TIER		REG8(0xFFFFFE10)
#define FTCSR		REG8(0xFFFFFE11)
#define FRC_H		REG8(0xFFFFFE12)
#define FRC_L		REG8(0xFFFFFE13)
#define SMR		REG8(0xFFFFFE00)
#define BRR		REG8(0xFFFFFE01)
#define SCR		REG8(0xFFFFFE02)
#define TDR		REG8(0xFFFFFE03)
#define SSR		REG8(0xFFFFFE04)
#define SMPC_COMREG	REG8(0x2010001F)
#define SMPC_SF		REG8(0x20100063)
#define SSHON		0x02
#define SSHOFF		0x03
#define SLAVE_CALL	REG16(0x21000000)
/* Past the cache. */
#define THERE		REG32(0x26080000)
#define TAKEN		REG32(0x26080004)
#define SVC_CPU_SET	0x06000310
#define STEPS		80
#define STEP_COUNTS	8	/* of phi/8: 64 cycles */

static void say(const char *s)
{
	for(; *s; s++)
	{
		while(!(SSR & 0x80)) { }
		TDR = (uint8_t)*s;
		SSR &= (uint8_t)~0x80;
	}
}

static void number(uint32_t v)
{
	char digits[11], *p = digits + 10;

	*p = 0;
	do *--p = (char)('0' + v % 10); while(v /= 10);
	say(p);
}

static void sr_set(uint32_t sr)
{
	__asm__ volatile ("ldc %0, sr" : : "r" (sr) : "memory");
}

static uint32_t count(void)
{
	const uint32_t high = FRC_H;	/* the high byte's read holds the low one (SH7604, 11.3) */

	return high << 8 | FRC_L;
}

static void count_start(void)
{
	FRC_H = 0;
	FRC_L = 0;
}

static void __attribute__((interrupt_handler)) called(void)
{
	(void)FTCSR;
	FTCSR = 0;
	(void)FTCSR;
	TAKEN = 1;
}

static void __attribute__((noreturn)) slave_main(void)
{
	THERE = 1;
	sr_set(0xF0);
	for(volatile uint32_t i = 0; i < 250; i++) { }	/* some 1,500 cycles, as the library's init up to there */
	(void)FTCSR;
	FTCSR = 0;
	sr_set(0xE0);
	for(;;) { }
}

static void command(uint8_t which)
{
	while(SMPC_SF & 1) { }
	SMPC_SF = 1;
	SMPC_COMREG = which;
}

static void slave_off(void)
{
	command(SSHOFF);
	while(SMPC_SF & 1) { }
	count_start();
	while(count() < 2000) { }
	THERE = 0;
	TAKEN = 0;
}

int main(void)
{
	void (* const cpu_set)(uint32_t, uint32_t) = (void (*)(uint32_t, uint32_t))REG32(SVC_CPU_SET);

	SCR = 0;
	SMR = 0;
	BRR = 1;
	SCR = 0x20;
	sr_set(0xF0);
	cpu_set(0x94, (uint32_t)slave_main);
	cpu_set(0x164, (uint32_t)called);
	slave_off();
	command(SSHON);
	count_start();
	uint32_t at = 0;
	while(!THERE && at < 60000) at = count();
	say("there ");
	number(at * 8);
	say("\nkept ");
	for(uint32_t i = 0; i < STEPS; i++)
	{
		slave_off();
		command(SSHON);
		count_start();
		while(count() < i * STEP_COUNTS) { }
		SLAVE_CALL = 0xFFFF;
		while(count() < 12000) { }
		say(TAKEN ? "1" : "0");
	}
	say("\nDONE\n");
	for(;;) { }
}
