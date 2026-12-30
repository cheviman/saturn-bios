/*
 * Name:        start.S
 * Description: saturn-bios: the reset vectors of both SH-2s, the entries the work
 *              RAM's vector tables point to and the SCU interrupts' dispatcher. Not the console's BIOS.
 * Version:     0.5.0
 * Created:     26-12-2026
 * Modified:    30-12-2026
 * Author:      Sebastian Toyos
 *
 * Written from the SH7604 hardware manual, the SCU User's Manual, the SH C ABI and bios.h's addresses of the
 * boot ROM's services.
 */

#include "bios.h"

/* SH7604 hardware manual, table 4.3: power-on reset PC and SP, manual reset PC and SP. */
	.section .vectors, "ax"
	.long	reset
	.long	MASTER_STACK
	.long	reset
	.long	MASTER_STACK
/* So that a dump of this ROM says what it is. */
	.ascii	BIOS_SIGNATURE
	.byte	0

/* 420H: bios_execute() jumps here. What the console's ROM does there is not in libjanus's description: this one
 * starts again from the reset. //? */
	.section .reboot, "ax"
	.global	reboot_entry
reboot_entry:
	mov.l	1f, r15
	mov.l	2f, r0
	jmp	@r0
	nop
	.align	2
1:	.long	MASTER_STACK
2:	.long	reset

	.text
	.align	1
/* Both SH-2s come here: the master at power on, the slave when the SMPC's SSHON releases it. */
	.global	reset
	.global	_reset_entry
reset:
_reset_entry:
	mov.l	1f, r0
	ldc	r0, sr			/* every interrupt masked, I3-I0 1111 (figure 2.2) */
	mov	#0, r0
	ldc	r0, vbr
	/* Both read the same reset vectors, and the master's stack with them. A program may start the slave with its own stack
	 * still there, and reset_c's first long went over the program's: the slave, BCR1's bit 15 (7.2.1), takes its own. */
	mov	#-32, r1		/* BCR1, FFFFFFE0H */
	mov.l	@r1, r1
	swap.b	r1, r0
	tst	#0x80, r0
	bt	0f
	mov.l	3f, r15
0:	mov.l	2f, r0
	jsr	@r0			/* reset_c does not return */
	nop
	.align	2
1:	.long	SR_MASKED
2:	.long	_reset_c
3:	.long	SLAVE_STACK

/* void restart(uint32_t with_menu): boot() again, on a stack with nothing of the failure it comes from. */
	.global	_restart
_restart:
	mov.l	1f, r15
	mov.l	2f, r0
	jmp	@r0
	nop
	.align	2
1:	.long	MASTER_STACK
2:	.long	_boot

/* void enter(uint32_t pc, uint32_t stack, uint32_t sr, uint32_t vbr): the start of a program or of the slave. */
	.global	_enter
_enter:
	ldc	r7, vbr
	mov	r5, r15
	mov.l	r6, @-r15
	mov.l	r4, @-r15
	/* Every other register at 0, as the console's BIOS has them (docs/first-state.md). */
	mov	#0, r0
	.irp	n, 1,2,3,4,5,6,7,8,9,10,11,12,13,14
	mov	r0, r\n
	.endr
	lds	r0, mach
	lds	r0, macl
	lds	r0, pr
	ldc	r0, gbr
	rte				/* PC and SR from the stack, which ends where it was given */
	nop

/* The vectors nothing has taken, and the NMI's: the clock change sleeps until it (bios.h). */
	.global	_rte_entry
_rte_entry:
	rte
	nop

/* The CPU's exceptions that can't be returned from (vectors 4, 6, 9 and 10): the state is shown and it stops. */
	.global	_exception_entry
_exception_entry:
	mov.l	1f, r15
	mov.l	2f, r0
	mov.l	3f, r4
	jmp	@r0
	nop
	.align	2
1:	.long	MASTER_STACK
2:	.long	_fail
3:	.long	FAIL_EXCEPTION

/* The services the console's BIOS has and this ROM doesn't: a stub of 4 bytes for each long from 06000200H (services.c's
 * work_ram_services counts on it), so that a program that calls one is told which. */
	.align	2
	.global	_service_stubs
_service_stubs:
	.set	slot, 0
	.rept	SERVICE_SLOTS
	bra	missing_service
	.word	0xE000 + slot		/* mov #slot, r0 */
	.set	slot, slot + 1
	.endr
missing_service:
	mov.l	1f, r1
	jmp	@r1			/* service_missing(slot) does not return */
	mov	r0, r4
	.align	2
1:	.long	_service_missing

/* The menu's pictures (art.py), and its controllers (pads.py). */
	.section .rodata
	.align	2
	.global	_art
_art:
	.incbin	"art.bin"
	.align	2
	.global	_pictures
_pictures:
	.incbin	"pads.bin"
/* The music player's disc (cd.py). */
	.align	2
	.global	_cd_dots
_cd_dots:
	.incbin	"cd.bin"
/* The start with a disc in (rain.py). */
	.align	2
	.global	_rain_art
_rain_art:
	.incbin	"rain.bin"
/* What the screens say in the other languages (texts.py). */
	.align	2
	.global	_texts
_texts:
	.incbin	"texts.bin"
/* The letters of the failures' screen (letters.py). */
	.align	2
	.global	_letters_art
_letters_art:
	.incbin	"letters.bin"
	.text

/* The SCU's interrupts, vectors 40H-5FH. Written from the SH7604 hardware manual (exception handling: SR and PC are
 * stacked, SR's I3-I0 take the accepted level and RTE puts both back), the SCU User's Manual's table 2.1 and the SH C
 * ABI: a C function may change R0-R7, PR, MACH, MACL and T (which is in SR); GBR is kept too, for a handler that is
 * not the compiler's.
 *
 * One stub of 6 bytes a vector (services.c's vector_default counts on it): R0 is saved and takes the source's number. */
	.macro	scu_stub source
	mov.l	r0, @-r15
	bra	scu_interrupt
	mov	#\source, r0
	.endm

	.align	2
	.global	_scu_stubs
_scu_stubs:
	.irp	source, 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
	scu_stub	\source
	.endr

scu_interrupt:
	mov.l	r1, @-r15
	mov.l	r2, @-r15
	mov.l	r3, @-r15
	mov.l	r4, @-r15
	mov.l	r5, @-r15
	mov.l	r6, @-r15
	mov.l	r7, @-r15
	sts.l	pr, @-r15
	sts.l	mach, @-r15
	sts.l	macl, @-r15
	stc.l	gbr, @-r15
	mov.l	1f, r1
	jsr	@r1			/* scu_dispatch(source) */
	mov	r0, r4
	ldc.l	@r15+, gbr
	lds.l	@r15+, macl
	lds.l	@r15+, mach
	lds.l	@r15+, pr
	mov.l	@r15+, r7
	mov.l	@r15+, r6
	mov.l	@r15+, r5
	mov.l	@r15+, r4
	mov.l	@r15+, r3
	mov.l	@r15+, r2
	mov.l	@r15+, r1
	mov.l	@r15+, r0
	rte
	nop
	.align	2
1:	.long	_scu_dispatch
