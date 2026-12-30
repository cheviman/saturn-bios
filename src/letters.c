/*
 * Name:        letters.c
 * Description: Writes with the titles' letters, each as wide as it is (letters.py), on the picture instead of the cells: what the
 *              failures' screen says (boot.c).
 * Version:     0.1.0
 * Created:     30-12-2026
 * Modified:    30-12-2026
 * Author:      Sebastian Toyos
 */

#include "sh2.h"

#define FIRST		0x20

/* letters.bin (letters.py). */
struct letters
{
	uint8_t line, rows;		/* how far apart its lines are, and a letter's rows */
	uint16_t next;			/* where the next size begins */
	struct { uint16_t at; uint8_t wide, bytes; } letter[0x100 - FIRST];
};
extern const uint8_t letters_art[];

static const struct letters *letters_of(enum letters_size size)
{
	const struct letters *l = (const struct letters *)letters_art;

	return size == LETTERS_LARGE ? (const struct letters *)(letters_art + l->next) : l;
}

/* The place of a character's in the list: a small letter is written as its capital. */
static uint32_t place(char c)
{
	const uint32_t code = (uint8_t)c;

	return (code >= 'a' && code <= 'z' ? code - 0x20 : code < FIRST ? FIRST : code) - FIRST;
}

/* How far the letter behind that one goes. The two strokes of a voiced kana, a character of their own, are closer to it. */
static uint32_t step(const struct letters *l, const char *s)
{
	const uint32_t next = (uint8_t)s[1];

	return l->letter[place(*s)].wide - (next == 0xDE || next == 0xDF ? l->line / 8u : 0);
}

uint32_t letters_put(enum letters_size size, uint32_t x, uint32_t y, uint32_t ink, const char *s, uint32_t n)
{
	const struct letters *l = letters_of(size);

	for(; n && *s; n--, s++)
	{
		const uint32_t which = place(*s), bytes = l->letter[which].bytes;
		const uint8_t *dots = (const uint8_t *)l + l->letter[which].at;
		for(uint32_t row = 0; ink && bytes && row < l->rows; row++)
			for(uint32_t i = 0; i < bytes * 4; i++)
			{
				const uint32_t part = dots[row * bytes + i / 4] >> (6 - i % 4 * 2) & 3;
				if(part) board_dot(x + i, y + row, ink + part - 1);
			}
		x += step(l, s);
	}
	return x;
}

uint32_t letters_lines(enum letters_size size, uint32_t x, uint32_t y, uint32_t width, uint32_t ink, const char *s)
{
	const struct letters *l = letters_of(size);

	while(*s)
	{
		uint32_t n = 0, end = 0, wide = 0;
		while(s[n])
		{
			wide += step(l, s + n);
			n++;
			if(wide > width && end) break;		/* a word wider than a line, which letters.py's texts have none of, isn't cut */
			if(!s[n] || s[n] == ' ') end = n;
		}
		letters_put(size, x, y, ink, s, end);
		y += l->line;
		s += end;
		while(*s == ' ') s++;
	}
	return y;
}
