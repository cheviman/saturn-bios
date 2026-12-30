/*
 * Name:        bios.h
 * Description: The places saturn-bios and its test programs share: the work RAM's vector tables and services, and the
 *              failures the ROM shows. From saturn-chevoz's firmware/bootrom (cheviman/saturn-chevoz#335).
 * Version:     0.5.1
 * Created:     26-12-2026
 * Modified:    30-12-2026
 * Author:      Sebastian Toyos
 */
#ifndef SATURN_BIOS_H
#define SATURN_BIOS_H

#define BIOS_SIGNATURE		"SATURN-BIOS 0.2.1"	/* at ROM offset 10H: this is not the console's BIOS; the release's version */

/* SR with I3-I0 at 1111 and every other bit 0 (SH7604 hardware manual, figure 2.2). */
#define SR_MASKED		0x000000F0

/* The stacks the console's BIOS leaves (saturn-fullset docs/decisions.md: the master's R15 at 06002000H, the
 * slave's at 06001000H), and the vector tables' places (cpu/registers.h: VBR 06000000H and 06000400H). */
#define MASTER_STACK		0x06002000
#define SLAVE_STACK		0x06001000
#define MASTER_VECTORS		0x06000000
#define SLAVE_VECTORS		0x06000400

/* The services, as libjanus calls them (bios.h, cpu/intc.h, scu/ic.h). */
#define SVC_PERSISTENT		0x06000210
#define SVC_CD_PLAYER		0x0600026C
#define SVC_SCU_PRIORITY_SET	0x06000280
#define SVC_SCU_SET		0x06000300
#define SVC_SCU_GET		0x06000304
#define SVC_CPU_SET		0x06000310
#define SVC_CPU_GET		0x06000314
#define SVC_CLOCK_CHANGE	0x06000320
#define SVC_CLOCK_MODE		0x06000324
#define SVC_SCU_MASK_SET	0x06000340
#define SVC_SCU_MASK_CHANGE	0x06000344
#define SVC_SCU_MASK		0x06000348
/* The longs from SERVICES that the table of the services takes. */
#define SERVICES		0x06000200
#define SERVICE_SLOTS		0x62
/* The backup library (backup.c): where its init leaves its table of functions, and the init itself (libjanus's
 * bup.c; saturn-fullset docs/decisions.md: Jo calls through it). */
#define SVC_BACKUP_TABLE	0x06000354
#define SVC_BACKUP_INIT		0x06000358
/* libjanus's __BIOS_DEFAULT_HANDLER (bios-internal.h): the SCU handler nothing has set, a function. */
#define DEFAULT_HANDLER		0x0600083C
/* The SCU interrupts' priority table (scu/ic.h: 06000A80H, 128 bytes) and, at a place of this ROM's own, the
 * handlers by vector from 40H. */
#define SCU_PRIORITIES		0x06000A80
#define SCU_HANDLERS		0x06000B80
/* The IMS bits the handlers running now add to the program's mask, at a place of this ROM's own. */
#define SCU_BLOCKED		0x06000B04

/* Why the ROM stopped: its number is written here, with BIOS_FAILED over it, the back screen takes a colour and
 * the SCI says it in words. */
#define FAIL_WORD		0x06000B00
/* What the failure is about, where there is more to say: a service's address. */
#define FAIL_DETAIL		0x06000B08
/* While the menu reads a disc, RECOVER holds RECOVER_ON and a failure goes back to it, at what __builtin_setjmp left in
 * RECOVER_TO, with its number in RECOVER. */
#define RECOVER			0x06000B0C
#define RECOVER_ON		0x5245434F
#define RECOVER_TO		0x06000B10
#define BIOS_FAILED		0xB0070000
#define FAIL_DRIVE		1	/* no disc in the drive, or the CD block did not answer: red */
#define FAIL_CD_COMMAND		2	/* the CD block rejected a command: magenta */
#define FAIL_NO_IP		3	/* sector 0 is not an IP.BIN header: yellow */
#define FAIL_NO_FILE		4	/* no first file to load in the root directory: cyan */
#define FAIL_ADDRESS		5	/* the IP.BIN's 1st read address can't take the file: white */
#define FAIL_EXCEPTION		6	/* a CPU exception with nothing to handle it: blue */
#define FAIL_SERVICE		7	/* a service of the console's BIOS this ROM doesn't have: green */
#define FAIL_IP_SIZE		8	/* the IP.BIN says it is longer than its 16 sectors: orange */
#define FAIL_NO_VOLUME		9	/* sector 16 is not an ISO 9660 volume descriptor: grey */

#define SCU_IMS			0x25FE00A0
/* The SCU's vectors, 40H-5FH, and IMS's bit for all the external ones (SCU User's Manual, table 2.1 and IMS). */
#define SCU_FIRST_VECTOR	0x40
#define SCU_VECTORS		32
#define SCU_IMS_EXTERNAL	0x8000

#endif
