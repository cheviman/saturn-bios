/*
 * Name:        game_program.c
 * Description: The program of games.py --self-test's discs, standing in for games: the back screen changes colour every 20
 *              frames. The long at 06010000H says which one it is: 0 goes on, 1 stops changing on this ROM alone (it
 *              looks for its signature), 2 calls a service this ROM doesn't have.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 */

#include <stdint.h>

#include "bios.h"

#define REG16(a)	(*(volatile uint16_t *)(a))
#define REG32(a)	(*(volatile uint32_t *)(a))
#define VBLANK		(REG16(0x25F80004) & 8)

static void frames(uint32_t n)
{
	while(n--)
	{
		while(VBLANK) { }
		while(!VBLANK) { }
	}
}

int main(void)
{
	const uint32_t which = REG32(0x06010000);

	/* Every screen off, the back screen's colour in VRAM's first word. */
	for(uint32_t i = 0; i < 0x120; i += 2) REG16(0x25F80000 + i) = 0;
	REG16(0x25F80000) = 0x8000;
	for(uint32_t i = 1; ; i++)
	{
		REG16(0x25E00000) = (uint16_t)(0x8000 | (i * 0x0C63 & 0x7FFF));
		frames(20);
		if(i == 5 && which == 1 && REG32(0x20000010) == 0x53415455) for(;;) { }
		if(i == 5 && which == 2) (*(void (* volatile *)(void))SVC_CD_PLAYER)();
	}
}
