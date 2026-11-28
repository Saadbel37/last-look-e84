/*
 * Keep rom_start 8-byte aligned so .m33scode_text_reloc (align 8) starts on an
 * 8-byte LMA boundary for PSE84 post-build objcopy --change-section-lma.
 */
. = ALIGN(8);
