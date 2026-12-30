/*
 * Name:        screen_program.c
 * Description: The program of a disc that says with a colour alone that saturn-bios started it, for an emulator or a
 *              console with nobody on the SCI: the back screen is green, or red if the work RAM isn't as a program
 *              finds it. The failures of the ROM's own have other colours (bios.h's FAIL_*).
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 */

#include <stdint.h>

#include "bios.h"

#define REG16(a)	(*(volatile uint16_t *)(a))
#define REG32(a)	(*(volatile uint32_t *)(a))

/* What the tests' IP.BIN leaves before it goes to the program (ip_program.S). */
#define IP_RAN		0x260F0000
#define IP_RAN_WORD	0x49502121

static volatile uint32_t vblanks;

static void vblank_handler(void)
{
	vblanks++;
}

int main(void)
{
	/* A V-blank-in through the ROM's dispatcher, asked for as a program does. */
	((void (*)(uint32_t, uint32_t))REG32(SVC_SCU_SET))(0x40, (uint32_t)vblank_handler);
	((void (*)(uint32_t, uint32_t))REG32(SVC_SCU_MASK_CHANGE))(~1u, 0);
	REG16(0x25E00000) = 0xFC1F;		/* magenta until the interrupts come */
	REG16(0x25F800AC) = 0;
	REG16(0x25F800AE) = 0;
	REG16(0x25F80000) = 0x8000;
	while(vblanks < 60) { }
	REG16(0x25E00000) = REG32(IP_RAN) == IP_RAN_WORD ? 0x83E0 : 0x801F;
	for(;;) { }
}
