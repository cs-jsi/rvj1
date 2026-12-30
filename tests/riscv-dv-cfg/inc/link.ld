OUTPUT_ARCH( "riscv" )
ENTRY(_start)

PHDRS
{
  debug_rom PT_LOAD FLAGS(5);
  debug_exception PT_LOAD FLAGS(5);
  text  PT_LOAD FLAGS(5);
  data  PT_LOAD FLAGS(6);
}

SECTIONS
{
  . = 0x10c;
  .debug_exception : { KEEP(*(.debug_exception)) } :debug_exception
  
  . = 0x800;
  .debug_rom : { KEEP(*(.debug_rom)) } :debug_rom
  

  . = 0x80000000;
  .text.init : { *(.text.init) } :text
  .text : { *(.text) } :text

  . = 0x80200000;
  .data : { *(.data) } :data
  /* assign remaining data sections to :data */
}

