/*
 * Name:        services.c
 * Description: What a program finds in work RAM: both SH-2s' vector tables, the services it calls through their pointers, and
 *              the SCU interrupts' dispatcher. The backup library's functions are in backup.c.
 * Version:     0.1.0
 * Created:     29-12-2026
 * Modified:    29-12-2026
 * Author:      Sebastian Toyos
 *
 * Sources: the SH7604 hardware manual and the SH C ABI; the SCU (ST-097) and SMPC (ST-169-R1) manuals; saturn-fullset's
 * docs/decisions.md and libjanus's headers for the services. No BIOS image was read.
 */

#include "sh2.h"

#define SMPC_SSHOFF	0x03
#define SMPC_SNDOFF	0x07
#define SMPC_COMREG	REG8(0x2010001F)
#define SMPC_SF		REG8(0x20100063)
#define SMPC_CKCHG352	0x0E
#define SMPC_CKCHG320	0x0F

#define SCU_IMS_REG	REG32(SCU_IMS)

/* start.S's, and backup.c's. */
extern void reset_entry(void);
extern void rte_entry(void);
extern void exception_entry(void);
extern const char scu_stubs[];
extern const char service_stubs[];
extern void backup_init(void *library, void *work, uint8_t *devices);
void scu_dispatch(uint32_t source) __attribute__((used));

/* ---- the services ---------------------------------------------------------------------------------------------- */

static void default_handler_set(uint32_t at)
{
	REG16(at) = 0x000B;		/* rts */
	REG16(at + 2) = 0x0009;		/* nop */
}

static uint32_t vector_default(uint32_t vector)
{
	const uint32_t v = vector & 0xFF;

	/* The resets' PC and stack (table 4.3), as the ROM's own table has them. An SH-2 takes them from there, VBR being 0 after
	 * a reset. But chevoz takes them from the table VBR has, and lets a slave that SSHOFF stopped run on to its turn's end,
	 * when it can have this one already (seen with a port, which stops it and starts it again).
	 * //? What the SMPC's SSHON does to a slave that is running isn't in its manual. */
	if(v < 4) return !(v & 1) ? (uint32_t)reset_entry : vector < 0x100 ? MASTER_STACK : SLAVE_STACK;
	/* The CPU's exceptions that don't return: illegal instructions and address errors (table 4.3). */
	if(v == 4 || v == 6 || v == 9 || v == 10) return (uint32_t)exception_entry;
	if(vector < 0x100 && v >= 0x40 && v < 0x60) return (uint32_t)scu_stubs + (v - SCU_FIRST_VECTOR) * 6;
	return (uint32_t)rte_entry;
}

/* cpu_intc_ihr_set and _get: a vector's place in the work RAM's table, the slave's 100H above (cpu/intc.h). */
static void cpu_set(uint32_t vector, uint32_t handler)
{
	REG32(MASTER_VECTORS + vector * 4) = handler ? handler : vector_default(vector);
}

static uint32_t cpu_get(uint32_t vector)
{
	return REG32(MASTER_VECTORS + vector * 4);
}

/* ---- the SCU's interrupts -------------------------------------------------------------------------------------- */

/* Written from the SCU User's Manual (ST-097, table 2.1 for the vectors 40H-5FH and their levels, and the IMS
 * register), the SH7604 hardware manual's exception handling and the SH C ABI. A program knows only the services'
 * addresses (bios.h); how they work here is this ROM's own design.
 *
 * The priority table has a long for each vector from 40H: the SR its handler runs with (I3-I0) in the upper half,
 * the IMS bits set while it runs in the lower one: the console's table reads so (docs/first-state.md).
 *
 * IMS can't be read back. SVC_SCU_MASK is the program's copy of what it wants masked, and SCU_BLOCKED holds what the
 * handlers running now add to it: the register is always the OR of the two, so a handler's own mask changes stay
 * after it returns. */
static void ims_write(void)
{
	SCU_IMS_REG = REG32(SVC_SCU_MASK) | REG32(SCU_BLOCKED);
}

/* Called by start.S's scu_interrupt with every register the handler may change already on the stack. */
void scu_dispatch(uint32_t source)
{
	sr_set(SR_MASKED);
	const uint32_t entry = REG32(SCU_PRIORITIES + source * 4);
	void (* const handler)(void) = (void (*)(void))REG32(SCU_HANDLERS + source * 4);
	const uint32_t outer = REG32(SCU_BLOCKED);

	REG32(SCU_BLOCKED) = outer | (entry & 0xFFFF);
	ims_write();
	sr_set(entry >> 16 & SR_MASKED);
	handler();
	sr_set(SR_MASKED);		/* nothing comes in between this and the RTE, which puts SR back */
	REG32(SCU_BLOCKED) = outer;
	ims_write();
}

static void scu_set(uint32_t vector, uint32_t handler)
{
	if(vector - SCU_FIRST_VECTOR < SCU_VECTORS)
		REG32(SCU_HANDLERS + (vector - SCU_FIRST_VECTOR) * 4) = handler ? handler : DEFAULT_HANDLER;
}

static uint32_t scu_get(uint32_t vector)
{
	return vector - SCU_FIRST_VECTOR < SCU_VECTORS ? REG32(SCU_HANDLERS + (vector - SCU_FIRST_VECTOR) * 4)
		: DEFAULT_HANDLER;
}

static void scu_priority_set(const uint32_t *table)
{
	const uint32_t sr = sr_get();

	sr_set(SR_MASKED);
	for(uint32_t i = 0; i < SCU_VECTORS; i++) REG32(SCU_PRIORITIES + i * 4) = table[i];
	sr_set(sr);
}

/* The table at the start, by the rule the console's answers follow (docs/first-state.md): each of the sources 0 to 8 at
 * its level of table 2.1, holding back the sources from its level down; every other one, the external ones too, at
 * level 7, whatever its own is, holding back all those together. */
static void scu_priorities_default(void)
{
	static const uint8_t level[] = { 15, 14, 13, 12, 11, 10, 9, 8, 8 };

	for(uint32_t i = 0; i < SCU_VECTORS; i++)
	{
		const uint32_t own = i < sizeof level;
		const uint32_t from = !own ? sizeof level : i == 8 ? 7 : i;	/* 7 and 8 share a level */

		REG32(SCU_PRIORITIES + i * 4) = (own ? level[i] : 7u) << 20 | (0xFFFFu << from & 0xFFFF);
	}
}

static void scu_mask_change(uint32_t and_mask, uint32_t or_mask)
{
	const uint32_t sr = sr_get();

	sr_set(SR_MASKED);
	const uint32_t mask = (REG32(SVC_SCU_MASK) & and_mask) | or_mask;
	REG32(SVC_SCU_MASK) = mask;
	ims_write();
	sr_set(sr);
}

static void scu_mask_set(uint32_t mask)
{
	scu_mask_change(0, mask);
}

/* The clock change (bios.h): CKCHG, then asleep until the NMI the SMPC gives when it is done (ST-169-R1 p.13, p.30
 * and p.31), which stops the slave and leaves VDP1, VDP2, SCU and SCSP at their power-on values. The console's
 * BIOS comes back with the SCU's mask as its copy has it (libjanus sets it no more, and a program's V-blank-in goes
 * on) and TVMD's HRESO on the new clock's width, the display off: both read by a program of ours on it. */
static void clock_change(uint32_t mode)
{
	const uint32_t sr = sr_get();

	sr_set(SR_MASKED);
	while(SMPC_SF & 1) { }
	SMPC_SF = 1;
	SMPC_COMREG = mode ? SMPC_CKCHG352 : SMPC_CKCHG320;
	__asm__ volatile ("sleep" ::: "memory");
	REG32(SVC_CLOCK_MODE) = mode ? 1 : 0;
	ims_write();
	TVMD = mode ? 1 : 0;
	sr_set(sr);
}

/* ---- the work RAM ------------------------------------------------------------------------------------------------ */

/* bios_cd_player_execute(): the program is over, its slave and its sound, and the menu opens on its music player. The clock
 * goes back to the menu's 320 dots first, as at power on. */
static void cd_player(void)
{
	sr_set(SR_MASKED);
	smpc_call(SMPC_SSHOFF, 0, 0);
	smpc_call(SMPC_SNDOFF, 0, 0);
	if(REG32(SVC_CLOCK_MODE) & 1) clock_change(0);
	restart(MENU_MUSIC);
}

/* The work RAM a program finds: both vector tables, the services' pointers and words (bios.h) and the SCU's
 * handlers, priorities and mask with nothing registered and every source masked. */
void work_ram_services(void)
{
	/* 80H vectors a table: past the master's are the services (06000200H on). The slave's table answers to the
	 * numbers from 100H (cpu_set). */
	for(uint32_t i = 0; i < 0x80; i++)
	{
		REG32(MASTER_VECTORS + i * 4) = vector_default(i);
		REG32(SLAVE_VECTORS + i * 4) = vector_default(0x100 + i);
	}

	default_handler_set(DEFAULT_HANDLER);
	for(uint32_t i = 0; i < SCU_VECTORS; i++) REG32(SCU_HANDLERS + i * 4) = DEFAULT_HANDLER;
	scu_priorities_default();
	REG32(SCU_BLOCKED) = 0;

	/* Where the console's BIOS has a pointer (docs/first-state.md), a bit for each long: a program may call any of them. */
	static const uint32_t slots[] = { 0x3DF4E000, 0x00FE11CF, 0xFFCBFDFF, 0x00000003 };
	for(uint32_t i = 0; i < SERVICE_SLOTS; i++)
		REG32(SERVICES + i * 4) = slots[i / 32] >> (i & 31) & 1 ? (uint32_t)service_stubs + i * 4 : 0;

	REG32(SVC_SCU_PRIORITY_SET) = (uint32_t)scu_priority_set;
	REG32(SVC_SCU_SET) = (uint32_t)scu_set;
	REG32(SVC_SCU_GET) = (uint32_t)scu_get;
	REG32(SVC_CPU_SET) = (uint32_t)cpu_set;
	REG32(SVC_CPU_GET) = (uint32_t)cpu_get;
	REG32(SVC_CLOCK_CHANGE) = (uint32_t)clock_change;
	REG32(SVC_SCU_MASK_SET) = (uint32_t)scu_mask_set;
	REG32(SVC_SCU_MASK_CHANGE) = (uint32_t)scu_mask_change;
	REG32(SVC_BACKUP_INIT) = (uint32_t)backup_init;
	REG32(SVC_CD_PLAYER) = (uint32_t)cd_player;
	REG32(SVC_CLOCK_MODE) = 0;
	REG32(SVC_SCU_MASK) = SCU_IMS_ALL;
	ims_write();
	SCU_IST = 0;		/* nothing left pending from the start */
}
