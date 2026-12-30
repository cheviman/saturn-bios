/*
 * Name:        missing_program.c
 * Description: The program of the missing-service case (boot.py): it calls the service at 06000238H, which the console's
 *              BIOS has and this ROM doesn't.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 */

#include <stdint.h>

#include "bios.h"

int main(void)
{
	(*(void (* volatile *)(void))0x06000238)();
	for(;;) { }
}
