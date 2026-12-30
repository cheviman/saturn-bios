/*
 * Name:        cart_program.S
 * Description: A cartridge's program for the tests: it says it ran, as ip_program.S, and stays.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 */
	.text
	.align	2
	mov.l	1f, r0
	mov.l	2f, r1
	mov.l	r1, @r0
3:	bra	3b
	nop
	.align	2
1:	.long	0x260F0000
2:	.long	0x49502121
