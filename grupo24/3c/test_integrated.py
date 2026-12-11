import unittest

import integrated_benchmark


class IntegratedBenchmarkTests(unittest.TestCase):
    def test_automated_menu_output_is_stable(self):
        result = integrated_benchmark.run_integrated(max_instructions=2000000)
        self.assertTrue(result["halted"])
        self.assertGreater(result["total"], 0)
        self.assertEqual(result["total"], result["user"] + result["system"])
        self.assertIn("REDUCCION DE ARGUMENTO", result["output"])
        self.assertIn("MULTIPLICACION", result["output"])
        self.assertNotIn("ERROR", result["output"].upper())
        self.assertGreater(len(result["output"].splitlines()), 20)
        self.assertIn("(Q3.12)", result["output"])
        self.assertIn("(Q7.8)", result["output"])
        self.assertIn("(Q0.15)", result["output"])
        self.assertIn("(Q15.16)", result["output"])
        self.assertIn("(Q8.7)", result["output"])
        self.assertNotIn("(Q8)", result["output"])
        self.assertNotIn("(Q12)", result["output"])
        self.assertIn("LOGARITMO (BORCHARDT)", result["output"])
        self.assertIn("(Q8.7) 0.6953125", result["output"])


if __name__ == "__main__":
    unittest.main()
