/*
 * Name:        music_program.c
 * Description: The program of the music-discs case (music.py): it goes to the console's CD player from a clock that isn't the
 *              menu's.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 */

#include <stdint.h>

#include "bios.h"

int main(void)
{
	(*(void (* volatile *)(uint32_t))SVC_CLOCK_CHANGE)(1);
	(*(void (* volatile *)(void))SVC_CD_PLAYER)();
	for(;;) { }
}
