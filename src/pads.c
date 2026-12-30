/*
 * Name:        pads.c
 * Description: The controllers: what is plugged in each port, by the ID it gives, and its data, through the SMPC's
 *              INTBACK; a Stunner's buttons, which INTBACK doesn't have, on the port's own lines.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 *
 * Sources: the SMPC User's Manual (ST-169-R1) and the peripherals' bulletins, by the tables libjanus's
 * smpc/peripheral.h and smpc_peripheral.c name.
 */

#include "rom.h"

#define SMPC_IREG(n)	REG8(0x20100001 + (n) * 2)
#define SMPC_IREG0	REG8(0x20100001)
#define SMPC_IREG1	REG8(0x20100003)
#define SMPC_IREG2	REG8(0x20100005)
#define SMPC_COMREG	REG8(0x2010001F)
#define SMPC_OREG(n)	REG8(0x20100021 + (n) * 2)
#define SMPC_SR		REG8(0x20100061)
#define SMPC_SF		REG8(0x20100063)
#define SMPC_PDR(port)	REG8(0x20100075 + (port) * 2)
#define SMPC_DDR(port)	REG8(0x20100079 + (port) * 2)
#define SMPC_IOSEL	REG8(0x2010007D)
#define SMPC_EXLE	REG8(0x2010007F)
#define OREGS		32
#define INTBACK		0x10
/* The peripherals alone, both ports in 15-byte mode, the acquisition time not optimized (figures 3.8 and 3.9). */
#define IREG1_PORTS	0x0A
#define IREG2_INTBACK	0xF0
#define CONTINUE	0x80		/* IREG0's bit 7, turned over for each next batch (p.50) */
#define SR_MORE		0x20		/* NPE: data still to come (figure 3.13) */
#define IST_SMPC	0x80		/* the System Manager's request (SCU User's Manual, IST) */

/* Two ports of a status, and six connectors of an ID and its bytes. */
#define STREAM_BYTES	(PORTS * (1 + CONNECTORS * (1 + PAD_DATA)))

#define TICKS_US(us)	((us) * 2 / 9)
/* The SMPC takes no command for 300 us from V-blank-in (ST-169-R1 p.17). */
#define VBLANK_HOLD	(TICKS_US(300) + 1)
/* The data comes just after V-blank-out; past the next V-blank-in none comes any more (p.50). */
#define ANSWER_LIMIT	TICKS_US(45000)

static uint16_t ticks(void)
{
	const uint8_t high = FRC_H;	/* it holds the low half for the next read (section 11.3) */
	return (uint16_t)(high << 8 | FRC_L);
}

void vblank_wait(void)
{
	while(TVSTAT & TVSTAT_VBLANK) { }
	while(!(TVSTAT & TVSTAT_VBLANK)) { }
}

static int answer_wait(void)
{
	const uint16_t from = ticks();

	while(!(SCU_IST & IST_SMPC))
		if((uint16_t)(ticks() - from) > ANSWER_LIMIT) return 0;
	return 1;
}

/* The Stunner's buttons, on the port's lines with the SH-2 in charge of them (its bulletin, "Reading Buttons"): bit 5
 * START and bit 4 the trigger. The port goes back to the SMPC, so that unplugging it is seen. Where it aims isn't read.
 * //? The bulletin doesn't give the level of a button that is down: 0 is taken, as on every pad's lines. */
static uint8_t gun_lines(uint32_t port)
{
	SMPC_DDR(port) = 0;
	SMPC_IOSEL = (uint8_t)(1u << port);
	(void)SMPC_PDR(port);
	const uint8_t lines = SMPC_PDR(port);
	SMPC_IOSEL = 0;
	return lines;
}

int pads_read(struct pads *pads)
{
	uint8_t stream[STREAM_BYTES + OREGS];
	uint32_t got = 0, at = 0;

	pads->count = 0;
	pads->status[0] = pads->status[1] = 0xF0;
	TCR = TCR_128;
	const uint16_t from = ticks();
	while((uint16_t)(ticks() - from) < VBLANK_HOLD) { }
	while(SMPC_SF & 1)
		if((uint16_t)(ticks() - from) > ANSWER_LIMIT) return 0;

	SMPC_IOSEL = 0;		/* both ports the SMPC's, every line an input */
	SMPC_EXLE = 0;
	SMPC_DDR(0) = 0;
	SMPC_DDR(1) = 0;
	SCU_IST = ~(uint32_t)IST_SMPC;
	SMPC_IREG0 = 0;
	SMPC_IREG1 = IREG1_PORTS;
	SMPC_IREG2 = IREG2_INTBACK;
	SMPC_SF = 1;
	SMPC_COMREG = INTBACK;
	for(uint8_t next = CONTINUE; ; next ^= CONTINUE)
	{
		if(!answer_wait()) return 0;
		SCU_IST = ~(uint32_t)IST_SMPC;
		const uint8_t sr = SMPC_SR;
		for(uint32_t i = 0; i < OREGS; i++) stream[got++] = SMPC_OREG(i);
		if(!(sr & SR_MORE) || got >= STREAM_BYTES) break;
		SMPC_IREG0 = next;
	}

	for(uint32_t port = 0; port < PORTS && at < got; port++)
	{
		const uint8_t status = stream[at++];
		uint32_t connectors = status & 0x0F;

		pads->status[port] = status;
		if(!connectors && status != 0xF0)
		{
			/* A device the SMPC doesn't know: its Mega Drive ID is in the status and it gives no data (p.68). */
			struct pad *pad = &pads->pad[pads->count++];
			pad->port = (uint8_t)port;
			pad->connector = 0;
			pad->id = status;
			pad->bytes = status == ID_GUN;
			pad->data[0] = status == ID_GUN ? gun_lines(port) : 0;
		}
		if(connectors > CONNECTORS) connectors = CONNECTORS;
		for(uint32_t c = 0; c < connectors && at < got; c++)
		{
			struct pad *pad = &pads->pad[pads->count++];
			pad->port = (uint8_t)port;
			pad->connector = (uint8_t)c;
			pad->id = stream[at++];
			pad->bytes = pad->id == ID_EMPTY ? 0 : pad->id & 0x0F;
			for(uint32_t i = 0; i < PAD_DATA; i++) pad->data[i] = i < pad->bytes && at + i < got ? stream[at + i] : 0;
			at += pad->bytes;
		}
	}
	return 1;
}

/* The status alone: IREG0's bit 0, and no port in IREG1 (ST-169-R1, figure 3.8). */
int status_read(uint8_t status[STATUS_BYTES])
{
	TCR = TCR_128;
	const uint16_t from = ticks();
	if(TVSTAT & TVSTAT_VBLANK) while((uint16_t)(ticks() - from) < VBLANK_HOLD) { }
	while(SMPC_SF & 1) if((uint16_t)(ticks() - from) > ANSWER_LIMIT) return 0;
	SCU_IST = ~(uint32_t)IST_SMPC;
	SMPC_SF = 1;
	SMPC_IREG0 = 1;
	SMPC_IREG1 = 0;
	SMPC_IREG2 = IREG2_INTBACK;
	SMPC_COMREG = INTBACK;
	if(!answer_wait()) return 0;
	SCU_IST = ~(uint32_t)IST_SMPC;
	for(uint32_t i = 0; i < STATUS_BYTES; i++) status[i] = SMPC_OREG(i);
	return 1;
}

/* SF first, then the parameters and then the command (ST-169-R1 p. 13). */
void smpc_call(uint32_t command, const uint8_t *parameters, uint32_t n)
{
	TCR = TCR_128;
	const uint16_t from = ticks();
	if(TVSTAT & TVSTAT_VBLANK) while((uint16_t)(ticks() - from) < VBLANK_HOLD) { }
	while(SMPC_SF & 1) if((uint16_t)(ticks() - from) > ANSWER_LIMIT) return;
	SMPC_SF = 1;
	for(uint32_t i = 0; i < n; i++) SMPC_IREG(i) = parameters[i];
	SMPC_COMREG = (uint8_t)command;
	while(SMPC_SF & 1) if((uint16_t)(ticks() - from) > ANSWER_LIMIT) return;
}

uint16_t pad_mask(uint32_t id)
{
	switch(id)
	{
		case ID_PAD: case ID_PAD3D: case ID_MISSION: case ID_MISSION6: case ID_KEYBOARD: return 0xFFF8;
		case ID_WHEEL: return 0xFF70;		/* no L and no R */
		case ID_MD3: return 0xFF00;
		case ID_MD6: return 0xFFF0;		/* MODE where the pad has R */
		case ID_MOUSE: case ID_POINTER: return PAD_START | PAD_A | PAD_B | PAD_C;
		case ID_GUN: return PAD_START | PAD_A;
		default: return 0;
	}
}

/* The mouse's buttons as a pad's: the left one A, the right one B and the middle one C; the Stunner's trigger is A. */
uint16_t pad_buttons(const struct pad *pad)
{
	const uint8_t first = pad->data[0];

	if(pad->id == ID_MOUSE || pad->id == ID_POINTER)	/* 1 when down: Start, middle, right, left (table 3.16) */
		return (uint16_t)((first & 8 ? PAD_START : 0) | (first & 4 ? PAD_C : 0) | (first & 2 ? PAD_B : 0) |
			(first & 1 ? PAD_A : 0));
	if(pad->id == ID_GUN) return (uint16_t)((first & 0x20 ? 0 : PAD_START) | (first & 0x10 ? 0 : PAD_A));
	return (uint16_t)(~(first << 8 | pad->data[1]) & pad_mask(pad->id));
}

uint16_t pads_buttons(const struct pads *pads)
{
	uint16_t down = 0;

	for(uint32_t i = 0; i < pads->count; i++) down |= pad_buttons(&pads->pad[i]);
	return down;
}
