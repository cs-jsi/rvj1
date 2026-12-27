OUTPUT_ARCH( "riscv" )
ENTRY(_start)

PHDRS
{
  rom PT_LOAD FLAGS(5);
  text PT_LOAD FLAGS(5);
  data PT_LOAD FLAGS(6);
}

SECTIONS
{
  . = 0x000;
  .debug_rom : { KEEP(*(.debug_rom)) } :rom

  . = 0x80000000;
  .text.init : { *(.text.init) } :text
  .text : { *(.text) } :text

  . = 0x80200000;
  .data : { *(.data) } :data
  /* assign remaining data sections to :data */
}

