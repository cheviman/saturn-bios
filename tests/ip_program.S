/*
 * Name:        ip_program.S
 * Description: The end of the tests' IP.BIN: it says it ran, for boot_program.c, and goes to the header's 1st read
 *              address, as a disc's own does.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 *
 * No address of its own is in it, so it runs wherever the IP.BIN has it, 4-byte aligned.
 */
	.text
	.align	2
	mov.l	1f, r0
	mov.l	2f, r1
	mov.l	r1, @r0
	mov.l	3f, r0
	mov.l	@r0, r0
	jmp	@r0
	nop
	.align	2
1:	.long	0x260F0000	/* IP_RAN */
2:	.long	0x49502121	/* IP_RAN_WORD */
3:	.long	0x060020F0
