/*
 * Name:        ip_state.S
 * Description: The end of the state disc's IP.BIN (state.py): it keeps every register the SH-2 has when the ROM's work is
 *              over, before anything else of the disc's runs, and goes to the program.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 */
	.text
	.align	2
	mov.l	r0, @-r15
	mov.l	1f, r0
	.irp	n, 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15
	mov.l	r\n, @(4*\n,r0)
	.endr
	mov.l	@r15+, r1
	mov.l	r1, @r0
	add	#64, r0
	stc	sr, r1
	mov.l	r1, @r0
	stc	gbr, r1
	mov.l	r1, @(4,r0)
	stc	vbr, r1
	mov.l	r1, @(8,r0)
	sts	mach, r1
	mov.l	r1, @(12,r0)
	sts	macl, r1
	mov.l	r1, @(16,r0)
	sts	pr, r1
	mov.l	r1, @(20,r0)
	mov.w	3f, r1
	ldc	r1, sr
	mov.l	2f, r0
	mov.l	@r0, r0
	jmp	@r0
	nop
3:	.word	0x00F0
	.align	2
1:	.long	0x260F0100	/* state_program.c's MASTER_KEPT */
2:	.long	0x060020F0
