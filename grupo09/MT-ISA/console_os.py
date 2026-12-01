"""Assembly routines for the simulated always-ready console."""

from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from assembler import assemble


CONSOLE_ORIGIN = 0x0800
KBDR = 0xFE02
DDR = 0xFE06
MCR = 0xFFFE

# OUT and HALT use two instructions each. The string loops use five
# instructions per emitted byte and preserve the caller's scratch registers.
# The machine preserves the caller's flags at the service boundary.
_CONSOLE_TEXT = """
OS_OUT
    STI R0, DDR_PTR
    RET
OS_HALT
    LD R0, MCR_CLEAR
    STI R0, MCR_PTR
OS_PUTS
    ST R1, SAVED_R1
    ST R2, SAVED_R2
    ADD R1, R0, #0
PUTS_LOOP
    LDR R2, R1, #0
    BRz PUTS_DONE
    STI R2, DDR_PTR
    ADD R1, R1, #{stride}
    BRnzp PUTS_LOOP
"""

_BYTE_STRING = """
OS_PUTSB
    ST R1, SAVED_R1
    ST R2, SAVED_R2
    ADD R1, R0, #0
    AND R2, R2, #0
PUTSB_LOOP
    LDBL R2, R1, #0
    BRz PUTS_DONE
    STI R2, DDR_PTR
    ADD R1, R1, #1
    BRnzp PUTSB_LOOP
"""

_INPUT = """
PUTS_DONE
    LD R2, SAVED_R2
    LD R1, SAVED_R1
    RET
OS_GETC
    LDI R0, KBDR_PTR
    RET
OS_IN
    ST R1, SAVED_R1
    ST R2, SAVED_R2
    LEA R1, IN_PROMPT
IN_LOOP
    LDR R2, R1, #0
    BRz IN_ECHO
    STI R2, DDR_PTR
    ADD R1, R1, #{stride}
    BRnzp IN_LOOP
IN_ECHO
    LDI R0, KBDR_PTR
    STI R0, DDR_PTR
    BRnzp PUTS_DONE
"""

_PACKED_START = """
OS_PUTSP
    ST R1, SAVED_R1
    ST R2, SAVED_R2
    ST R3, SAVED_R3
{save_extra}    ADD R1, R0, #0
PUTSP_LOOP
    LDR R2, R1, #0
    BRz PUTSP_DONE
    STI R2, DDR_PTR
"""

# In LC-3 original, extract the high byte from the most significant bit
# downward. R3 holds the byte built so far, and R4 counts the remaining bits.
_PACKED_HIGH_LC3 = """
    AND R3, R3, #0
    AND R4, R4, #0
    ADD R4, R4, #8
PUTSP_HIGH_BIT
    ADD R3, R3, R3
    ADD R2, R2, #0
    BRzp PUTSP_SHIFT
    ADD R3, R3, #1
PUTSP_SHIFT
    ADD R2, R2, R2
    ADD R4, R4, #-1
    BRp PUTSP_HIGH_BIT
    ADD R3, R3, #0
"""

_PACKED_HIGH_LAB = """
    LSR R3, R2, #8
"""

_PACKED_END = """
    BRz PUTSP_NEXT
    STI R3, DDR_PTR
PUTSP_NEXT
    ADD R1, R1, #{stride}
    BRnzp PUTSP_LOOP
PUTSP_DONE
{restore_extra}    LD R3, SAVED_R3
    BRnzp PUTS_DONE
"""

_DATA = """
KBDR_PTR .FILL x{kbdr:04X}
DDR_PTR .FILL x{ddr:04X}
MCR_PTR .FILL x{mcr:04X}
MCR_CLEAR .FILL #0
SAVED_R1 .BLKW #1
SAVED_R2 .BLKW #1
SAVED_R3 .BLKW #1
{extra_storage}IN_PROMPT .STRINGZ "Enter a character: "
.END
"""


@lru_cache(maxsize=None)
def console_rom(target):
    """Return the assembled ROM payload and its trap vector entry points."""
    legacy = target == "lc3"
    stride = 1 if legacy else 2
    source = (
        f".ORIG x{CONSOLE_ORIGIN:04X}\n"
        + _CONSOLE_TEXT.format(stride=stride)
        + ("" if legacy else _BYTE_STRING)
        + _INPUT.format(stride=stride)
        + _PACKED_START.format(save_extra="    ST R4, SAVED_R4\n" if legacy else "")
        + (_PACKED_HIGH_LC3 if legacy else _PACKED_HIGH_LAB)
        + _PACKED_END.format(
            stride=stride,
            restore_extra="    LD R4, SAVED_R4\n" if legacy else "",
        )
        + _DATA.format(
            kbdr=KBDR, ddr=DDR, mcr=MCR,
            extra_storage="SAVED_R4 .BLKW #1\n" if legacy else "",
        )
    )
    with TemporaryDirectory() as directory:
        path = Path(directory) / "console.asm"
        path.write_text(source, encoding="utf-8")
        assembly = assemble(path, target=target)
    names = ("GETC", "OUT", "PUTS", "IN", "PUTSP", "HALT")
    if not legacy:
        names += ("PUTSB",)
    entries = {
        vector: assembly.symbols[f"CONSOLE-OS_{name}"]
        for vector, name in enumerate(names, start=0x20)
    }
    return assembly.image[2:], entries
