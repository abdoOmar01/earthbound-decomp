/* the game itself, put in unchanged, and room behind it */
    .data                               /* runtime/testing.c puts something into the empty part */
    .globl rom
    .balign 16
rom:
    .incbin ROM_FILE
rom_end:
    .ifgt 0x400000 - (rom_end - rom)
    /* the console sees the third megabyte again there */
    .incbin ROM_FILE, 0x200000, 0x400000 - 0x300000
    .endif
