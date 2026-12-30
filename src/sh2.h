/*
 * Name:        sh2.h
 * Description: The SH7604's on-chip registers and its status register, for the files that set them up (rom.h has the
 *              timer's, that more of them use).
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 */

#ifndef SATURN_BIOS_SH2_H
#define SATURN_BIOS_SH2_H

#include "rom.h"

/* The SH7604's on-chip registers (hardware manual, appendix A). */
#define SMR		REG8(0xFFFFFE00)
#define BRR		REG8(0xFFFFFE01)
#define SCR		REG8(0xFFFFFE02)
#define TDR		REG8(0xFFFFFE03)
#define SSR		REG8(0xFFFFFE04)
#define FTCSR		REG8(0xFFFFFE11)
#define TIER		REG8(0xFFFFFE10)
#define TIER_ICIE	0x81		/* bit 0 always reads 1 (SH7604 hardware manual, TIER) */
#define IPRB		REG16(0xFFFFFE60)
#define VCRA		REG16(0xFFFFFE62)
#define VCRB		REG16(0xFFFFFE64)
#define VCRC		REG16(0xFFFFFE66)
#define VCRD		REG16(0xFFFFFE68)
#define CCR		REG8(0xFFFFFE92)
#define ICR		REG16(0xFFFFFEE0)
#define ICR_VECMD	0x0001
#define IPRA		REG16(0xFFFFFEE2)
#define VCRWDT		REG16(0xFFFFFEE4)
#define DVCR		REG32(0xFFFFFF08)
#define DVCR_OVFIE	1
#define VCRDIV		REG32(0xFFFFFF0C)
#define VCRDMA0		REG32(0xFFFFFFA0)
#define VCRDMA1		REG32(0xFFFFFFA8)
#define BCR1		REG32(0xFFFFFFE0)
#define BCR2		REG32(0xFFFFFFE4)
#define WCR		REG32(0xFFFFFFE8)
#define MCR		REG32(0xFFFFFFEC)
#define RTCSR		REG32(0xFFFFFFF0)
#define RTCOR		REG32(0xFFFFFFF8)
/* A BSC write carries A55AH above the value (7.2); BCR1's bit 15 reads 1 on the slave (7.2.1). */
#define BSC_KEY		0xA55A0000u
#define BCR1_SLAVE	0x8000u

static inline uint32_t sr_get(void)
{
	uint32_t sr;
	__asm__ volatile ("stc sr, %0" : "=r" (sr));
	return sr;
}

static inline void sr_set(uint32_t sr)
{
	__asm__ volatile ("ldc %0, sr" :: "r" (sr) : "memory", "t");
}

#endif
