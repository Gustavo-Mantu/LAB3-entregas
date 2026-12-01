"""Regression tests for the optional measured console routines."""

from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
import unittest

from assembler import assemble
from benchmark import ROOT, scheduled_cases
from console_os import CONSOLE_ORIGIN, DDR, KBDR, MCR
from simulator import Machine, MachineError, TARGETS, run


class ConsoleOsTests(unittest.TestCase):
    def image(self, source, target):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "main.asm"
            path.write_text(dedent(source), encoding="utf-8")
            return assemble(path, target=target).image

    def test_all_console_services_match_the_original_model(self):
        for target in TARGETS:
            with self.subTest(target=target):
                legacy = target == "lc3"
                packed_bytes = "" if legacy else "LEA R0, prefix\nADD R0, R0, #1\nPUTSB"
                byte_data = "" if legacy else 'prefix .BYTE x04\nBLOB .ASCIZ "BE"'
                image = self.image(f"""
                    .ORIG x3000
                    LD R4, flag_seed
                    ADD R5, R4, R4
                    LEA R0, text
                    PUTS
                    LEA R0, packed
                    PUTSP
                    LEA R0, empty
                    PUTS
                    GETC
                    OUT
                    IN
                    {packed_bytes}
                    HALT
                flag_seed .FILL x8001
                text .STRINGZ "TXT"
                packed .FILL x4241
                    .FILL x0043
                    .FILL x4400
                empty .FILL #0
                    {byte_data}
                    .END
                """, target)
                traces = []
                for count_os in (False, True):
                    trace = []

                    def observe(machine, pc):
                        if pc >= 0x3000:
                            trace.append((pc, tuple(machine.registers), machine.cc, machine.carry))

                    machine = run(image, target=target, input_data="é🌍", count_os=count_os, on_step=observe)
                    traces.append(trace)
                    suffix = "" if legacy else "BE"
                    self.assertEqual(machine.output, "TXTABC\x00DéEnter a character: 🌍" + suffix)
                    if count_os:
                        metrics = machine.metrics()
                        expected = {
                            "x20": 2, "x21": 2, "x22": 31, "x23": 106,
                            "x24": 193 if legacy else 34, "x25": 2,
                        }
                        if not legacy:
                            expected["x26"] = 19
                        self.assertEqual(metrics["os_instructions_by_trap"], expected)
                        self.assertEqual(metrics["os_instructions"], sum(expected.values()))
                        self.assertEqual(metrics["program_instructions"], len(trace))
                        self.assertEqual(metrics["instructions"], len(trace) + sum(expected.values()))
                self.assertEqual(traces[0], traces[1])

    def test_default_mode_retains_existing_metrics(self):
        image = self.image("""
            .ORIG x3000
            LD R0, letter
            OUT
            HALT
        letter .FILL x0041
            .END
        """, "lab3c")
        expected = {
            "instructions": 3,
            "image_bytes": 8,
            "fetched_unique_bytes": 6,
            "read_unique_bytes": 2,
            "written_unique_bytes": 0,
            "data_unique_bytes": 2,
            "accessed_unique_bytes": 8,
            "data_bytes_read": 2,
            "data_bytes_written": 0,
            "extension_counts": {},
            "traps": {"x21": 1, "x25": 1},
        }
        self.assertEqual(run(image).metrics(), expected)
        self.assertEqual(run(image, count_os=False).metrics(), expected)

    def test_custom_trap_handler_instructions_are_program_instructions(self):
        for target in TARGETS:
            stride = 1 if target == "lc3" else 2
            for vector in (0x21, 0x40):
                with self.subTest(target=target, vector=vector):
                    image = self.image(f"""
                        .ORIG x3000
                        LEA R0, handler
                        STI R0, vector_address
                        TRAP x{vector:02X}
                        HALT
                    handler ADD R1, R1, #1
                        RET
                    vector_address .FILL x{vector * stride:04X}
                        .END
                    """, target)
                    machine = run(image, target=target, count_os=True)
                    self.assertEqual(machine.registers[1], 1)
                    metrics = machine.metrics()
                    self.assertEqual(metrics["traps"], {f"x{vector:02X}": 1, "x25": 1})
                    self.assertEqual(metrics["os_instructions_by_trap"], {"x25": 2})
                    self.assertEqual(metrics["program_instructions"], 6)
                    self.assertEqual(metrics["instructions"], 8)

    def test_os_reservations_reject_overlap_only_in_counting_mode(self):
        for target in TARGETS:
            stride = 1 if target == "lc3" else 2
            adjacent = (CONSOLE_ORIGIN - stride).to_bytes(2, "big") + b"\x00\x00"
            self.assertEqual(Machine(adjacent, target=target, count_os=True).image_bytes, 2)
            for origin in (CONSOLE_ORIGIN, 0x21 * stride, KBDR, DDR, MCR):
                with self.subTest(target=target, origin=origin):
                    image = origin.to_bytes(2, "big") + b"\x00\x00"
                    self.assertEqual(Machine(image, target=target).origin, origin)
                    with self.assertRaisesRegex(MachineError, "se superpone"):
                        Machine(image, target=target, count_os=True)

    def test_complete_workload_counts_and_results(self):
        configurations = (
            ("lc3", "original", ("original",), 357505, 8923),
            ("lab3c-v2", "ported", ("optimized_v2", "optimized", "ported"), 11567, 9000),
        )
        for target, entry_dir, module_dirs, program_steps, console_steps in configurations:
            with self.subTest(target=target):
                assembly = assemble(
                    ROOT / entry_dir / "main_grupo27.asm",
                    target=target,
                    module_dirs=tuple(ROOT / directory for directory in module_dirs),
                )
                reference = run(assembly.image, target=target)
                measured = Machine(
                    assembly.image, target=target, count_os=True, track_instruction_families=True,
                ).execute()
                self.assertEqual(measured.output, reference.output)
                self.assertEqual(measured.registers, reference.registers)
                self.assertEqual(reference.steps, program_steps)
                metrics = measured.metrics()
                self.assertEqual(metrics["program_instructions"], program_steps)
                self.assertEqual(metrics["os_instructions"], console_steps)
                self.assertEqual(metrics["instructions"], program_steps + console_steps)
                families = measured.instruction_family_counts()
                self.assertEqual(sum(families.values()), metrics["instructions"])
                self.assertEqual(families["Llamadas TRAP"], 210)
                self.assertEqual(sum(measured.os_instruction_counts_by_trap().values()), console_steps)
                self.assertEqual(metrics["image_bytes"], reference.image_bytes)
                self.assertEqual(metrics["extension_counts"], dict(reference.extension_counts))
                for case in scheduled_cases(assembly, measured.stride, short=False):
                    address = case["result_address"]
                    for word_address in (address, address + measured.stride):
                        self.assertEqual(measured.read_word(word_address), reference.read_word(word_address))


if __name__ == "__main__":
    unittest.main()
